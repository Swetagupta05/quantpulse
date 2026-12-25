"""AI Market Research Assistant with OpenRouter provider abstraction and offline deterministic fallback."""

import json
import re
from dataclasses import dataclass
from typing import Any, Dict, Optional

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from marketpulse.ai.tools import TOOL_REGISTRY, TOOL_SCHEMAS
from marketpulse.config import get_settings
from marketpulse.db.models import Category, Product


@dataclass
class AssistantResponse:
    answer: str
    tool_used: Optional[str]
    tool_arguments: Dict[str, Any]
    evidence: Dict[str, Any]
    provider: str
    limitations: str


def _extract_product_code(question: str, db: Session) -> Optional[str]:
    codes = [r[0] for r in db.execute(select(Product.product_code)).all()]
    q_lower = question.lower()
    for code in sorted(codes, key=len, reverse=True):
        if re.search(rf"\b{re.escape(code.lower())}\b", q_lower):
            return code
    return None


def _extract_category_slug(question: str, db: Session) -> Optional[str]:
    slugs = [r[0] for r in db.execute(select(Category.slug)).all()]
    q_lower = question.lower()
    for slug in sorted(slugs, key=len, reverse=True):
        if slug.lower() in q_lower or slug.replace("_", " ").lower() in q_lower:
            return slug
    return None


def route_intent_offline(question: str, db: Session) -> tuple[Optional[str], Dict[str, Any]]:
    """Deterministic intent router for offline/test mode and fallback."""
    q = question.lower()
    prod = _extract_product_code(question, db)
    cat = _extract_category_slug(question, db)

    if any(k in q for k in ["data quality", "validation", "issues", "freshness", "verified", "ingestion"]):
        return "get_data_quality_summary", {}
    if any(k in q for k in ["simulate", "what if", "what-if", "proposed price", "scenario"]):
        m = re.search(r"(?:price|to|at)\s*\$?(\d+(?:\.\d+)?)", q)
        price = float(m.group(1)) if m else 50.0
        if prod:
            return "simulate_pricing", {"product_code": prod, "proposed_price": price}
        return None, {}
    if any(k in q for k in ["forecast", "predict", "mae", "rmse", "demand model"]):
        if prod:
            return "get_forecast_metrics", {"product_code": prod}
        return None, {}
    if any(k in q for k in ["volatility", "volatile", "std", "variance", "fluctuat"]):
        if prod:
            return "get_price_volatility", {"product_code": prod}
        return None, {}
    if any(k in q for k in ["trend", "history", "over time", "monthly"]) and cat:
        return "get_category_trends", {"category_slug": cat}
    if any(k in q for k in ["competitor", "coverage", "retailer", "lowest-priced", "cheapest"]):
        if prod:
            return "get_product_benchmark", {"product_code": prod}
        return "get_competitor_comparison", {}
    if any(k in q for k in ["benchmark", "price gap", "charging", "compare", "price"]) and prod:
        return "get_product_benchmark", {"product_code": prod}
    if cat and any(k in q for k in ["category", "trend", "average"]):
        return "get_category_trends", {"category_slug": cat}
    return None, {}


def _format_evidence_answer(tool_name: Optional[str], args: Dict[str, Any], evidence: Dict[str, Any]) -> str:
    if tool_name is None:
        return (
            "I cannot answer that question from the available MarketPulse AI analytical tools. "
            "Please specify a valid product code (e.g., `bed1`, `garden5`), a category (e.g., `health_beauty`), "
            "or ask about competitor coverage, forecasting, pricing simulation, or data quality."
        )
    if not evidence.get("found", True):
        return f"Insufficient data: {evidence.get('error', 'No matching records found.')}"

    if tool_name == "get_product_benchmark":
        return (
            f"Benchmark for **{evidence['product_code']}** (latest: {evidence['latest_observation_timestamp']}): "
            f"Own price is {evidence['own_price']}, competitor mean is {evidence['comp_mean']} "
            f"(min {evidence['comp_min']}, max {evidence['comp_max']}, spread {evidence['price_spread']}). "
            f"Price gap is {evidence['own_price_gap']} ({evidence['pct_price_gap']}%). "
            f"Lowest-priced retailer: {evidence['lowest_retailer']}."
        )
    if tool_name == "get_category_trends":
        return (
            f"Category **{evidence['category']}** covers {evidence['months_covered']} months "
            f"({evidence['first_month']} to {evidence['last_month']}). "
            f"Latest average price is {evidence['latest_avg_price']} "
            f"(range {evidence['overall_min_avg']} to {evidence['overall_max_avg']})."
        )
    if tool_name == "get_price_volatility":
        if not evidence.get("sufficient_data"):
            return f"Insufficient observations ({evidence['observation_count']}) to compute volatility for {evidence['product_code']}."
        return (
            f"Volatility for **{evidence['product_code']}** ({evidence['observation_count']} observations): "
            f"mean={evidence['mean_price']}, std_dev={evidence['std_dev']}, "
            f"CV={evidence['coeff_variation_pct']}%, max rolling change={evidence['max_rolling_change_pct']}%."
        )
    if tool_name == "get_competitor_comparison":
        return (
            f"Competitor comparison across {evidence['total_products_ranked']} ranked products. "
            f"Coverage details: {json.dumps(evidence['retailer_coverage'])}."
        )
    if tool_name == "get_forecast_metrics":
        if not evidence.get("sufficient_data"):
            return f"Forecasting for {evidence['product_code']}: {evidence.get('message')}"
        best = evidence["models"][0]
        return (
            f"Chronological demand forecast for **{evidence['product_code']}**: "
            f"best model is **{evidence['best_model']}** (MAE={best['mae']}, RMSE={best['rmse']}, "
            f"baseline improvement={best['baseline_improvement_pct']}%)."
        )
    if tool_name == "simulate_pricing":
        central = next(s for s in evidence["scenarios"] if s["scenario_name"] == "proposed_central")
        return (
            f"Model-based pricing simulation for **{evidence['product_code']}** at proposed price {central['proposed_price']}: "
            f"estimated quantity={central['estimated_quantity']}, revenue={central['revenue']}, "
            f"gross profit={central['gross_profit']}, margin={central['margin_percentage']}%. "
            f"({evidence['disclaimer']})"
        )
    if tool_name == "get_data_quality_summary":
        return (
            f"Data quality summary: {evidence['total_price_observations']} total price observations "
            f"({evidence['verified_observations']} verified) across {evidence['total_ingestion_runs']} ingestion runs, "
            f"with {evidence['total_validation_issues']} validation issues ({evidence['open_validation_issues']} open)."
        )
    return json.dumps(evidence, default=str)


def query_assistant(question: str, db: Session) -> AssistantResponse:
    """Execute an evidence-grounded AI query using OpenRouter if configured, else offline deterministic mode."""
    settings = get_settings()

    if settings.ai_provider.lower() == "openrouter" and settings.openrouter_api_key:
        try:
            headers = {
                "Authorization": f"Bearer {settings.openrouter_api_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": settings.openrouter_model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are MarketPulse AI's quantitative research assistant. "
                            "You MUST call an allowlisted analytical tool to answer data questions. "
                            "Never invent numbers or claim causal effects."
                        ),
                    },
                    {"role": "user", "content": question},
                ],
                "tools": TOOL_SCHEMAS,
                "tool_choice": "auto",
            }
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(f"{settings.openrouter_base_url}/chat/completions", headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                msg = data["choices"][0]["message"]
                tool_calls = msg.get("tool_calls") or []
                if tool_calls:
                    tc = tool_calls[0]["function"]
                    t_name = tc["name"]
                    t_args = json.loads(tc.get("arguments") or "{}")
                    if t_name in TOOL_REGISTRY:
                        evidence = TOOL_REGISTRY[t_name](db, **t_args)
                        # Second pass to explain tool output
                        followup = {
                            "model": settings.openrouter_model,
                            "messages": [
                                {"role": "system", "content": "Explain the tool result accurately. Cite exact numbers and state limitations."},
                                {"role": "user", "content": question},
                                msg,
                                {"role": "tool", "tool_call_id": tool_calls[0]["id"], "content": json.dumps(evidence, default=str)},
                            ],
                        }
                        resp2 = client.post(f"{settings.openrouter_base_url}/chat/completions", headers=headers, json=followup)
                        resp2.raise_for_status()
                        answer = resp2.json()["choices"][0]["message"]["content"]
                        return AssistantResponse(
                            answer=answer,
                            tool_used=t_name,
                            tool_arguments=t_args,
                            evidence=evidence,
                            provider=f"openrouter:{settings.openrouter_model}",
                            limitations="Responses are grounded in database observations and model estimates.",
                        )
        except Exception:
            # Safe fallback to offline deterministic orchestrator
            pass

    tool_name, tool_args = route_intent_offline(question, db)
    evidence: Dict[str, Any] = {}
    if tool_name and tool_name in TOOL_REGISTRY:
        evidence = TOOL_REGISTRY[tool_name](db, **tool_args)

    answer = _format_evidence_answer(tool_name, tool_args, evidence)
    return AssistantResponse(
        answer=answer,
        tool_used=tool_name,
        tool_arguments=tool_args,
        evidence=evidence,
        provider="offline_deterministic",
        limitations="Offline deterministic tool orchestrator active; set AI_PROVIDER=openrouter and OPENROUTER_API_KEY for LLM narrative synthesis.",
    )
