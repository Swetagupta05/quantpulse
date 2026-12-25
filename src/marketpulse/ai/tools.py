"""Allowlisted analytical tools for the AI Market Research Assistant (no raw SQL)."""

from typing import Any, Callable, Dict, List

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from marketpulse.analytics.benchmarking import compute_product_benchmark
from marketpulse.analytics.forecasting import evaluate_demand_forecasts
from marketpulse.analytics.simulator import simulate_pricing_scenarios
from marketpulse.analytics.trends import compute_price_trends, compute_volatility_metrics
from marketpulse.db.models import (
    Category,
    IngestionRun,
    PriceObservation,
    Product,
    Retailer,
    SalesObservation,
    ValidationIssue,
)
from marketpulse.db.queries import competitor_coverage, lowest_priced_retailer_by_product


def get_product_benchmark(db: Session, product_code: str) -> Dict[str, Any]:
    """Retrieve latest competitive price benchmark for a product."""
    prod = db.scalar(select(Product).where(Product.product_code == product_code))
    if prod is None:
        return {"found": False, "error": f"Product '{product_code}' not found in database."}

    rows = db.execute(
        select(Retailer.retailer_code, Retailer.is_own_store, PriceObservation.selling_price, PriceObservation.observation_timestamp)
        .join(Retailer, Retailer.id == PriceObservation.retailer_id)
        .where(
            PriceObservation.product_id == prod.id,
            PriceObservation.verification_status != "REJECTED",
        )
        .order_by(PriceObservation.observation_timestamp.desc())
    ).all()

    latest_by_retailer: Dict[str, float] = {}
    own_price = None
    latest_ts = None
    for ret_code, is_own, price, ts in rows:
        if latest_ts is None:
            latest_ts = ts.isoformat()
        if ret_code not in latest_by_retailer:
            if is_own:
                own_price = float(price)
            else:
                latest_by_retailer[ret_code] = float(price)

    bm = compute_product_benchmark(own_price, latest_by_retailer)
    return {
        "found": True,
        "product_code": product_code,
        "latest_observation_timestamp": latest_ts,
        "own_price": bm.own_price,
        "competitor_count": bm.competitor_count,
        "comp_mean": bm.comp_mean,
        "comp_median": bm.comp_median,
        "comp_min": bm.comp_min,
        "comp_max": bm.comp_max,
        "price_spread": bm.price_spread,
        "own_price_gap": bm.own_price_gap,
        "pct_price_gap": bm.pct_price_gap,
        "lowest_retailer": bm.lowest_retailer,
        "highest_retailer": bm.highest_retailer,
        "source": "PostgreSQL price_observations (verified/unrejected)",
    }


def get_category_trends(db: Session, category_slug: str) -> Dict[str, Any]:
    """Retrieve historical monthly price trends for a category."""
    cat = db.scalar(select(Category).where(Category.slug == category_slug))
    if cat is None:
        return {"found": False, "error": f"Category '{category_slug}' not found."}

    rows = db.execute(
        select(PriceObservation.observation_timestamp, PriceObservation.selling_price)
        .join(Product, Product.id == PriceObservation.product_id)
        .where(Product.category_id == cat.id, PriceObservation.verification_status != "REJECTED")
    ).all()
    if not rows:
        return {"found": False, "error": f"No price observations for category '{category_slug}'."}

    df = pd.DataFrame(
        [{"observation_date": r[0].date(), "price": float(r[1])} for r in rows]
    )
    trends = compute_price_trends(df)
    return {
        "found": True,
        "category": category_slug,
        "months_covered": len(trends),
        "first_month": str(trends.iloc[0]["observation_date"])[:10],
        "last_month": str(trends.iloc[-1]["observation_date"])[:10],
        "latest_avg_price": float(trends.iloc[-1]["avg_price"]),
        "overall_min_avg": float(trends["avg_price"].min()),
        "overall_max_avg": float(trends["avg_price"].max()),
        "source": "PostgreSQL price_observations",
    }


def get_price_volatility(db: Session, product_code: str) -> Dict[str, Any]:
    """Retrieve price volatility metrics for a product."""
    prod = db.scalar(select(Product).where(Product.product_code == product_code))
    if prod is None:
        return {"found": False, "error": f"Product '{product_code}' not found."}

    prices = [
        float(p[0])
        for p in db.execute(
            select(PriceObservation.selling_price)
            .join(Retailer, Retailer.id == PriceObservation.retailer_id)
            .where(
                PriceObservation.product_id == prod.id,
                Retailer.is_own_store.is_(True),
                PriceObservation.verification_status != "REJECTED",
            )
            .order_by(PriceObservation.observation_timestamp.asc())
        ).all()
    ]
    vol = compute_volatility_metrics(prices)
    return {
        "found": True,
        "product_code": product_code,
        "observation_count": vol.observation_count,
        "sufficient_data": vol.sufficient_data,
        "mean_price": vol.mean_price,
        "std_dev": vol.std_dev,
        "coeff_variation_pct": vol.coeff_variation_pct,
        "max_rolling_change_pct": vol.max_rolling_change_pct,
        "source": "PostgreSQL price_observations (own_store)",
    }


def get_competitor_comparison(db: Session) -> Dict[str, Any]:
    """Retrieve overall competitor coverage and lowest-price retailer distribution."""
    cov = competitor_coverage(db)
    low = lowest_priced_retailer_by_product(db)
    return {
        "found": True,
        "retailer_coverage": cov,
        "lowest_price_product_sample": low[:10],
        "total_products_ranked": len(low),
        "source": "PostgreSQL analytical SQL queries",
    }


def get_forecast_metrics(db: Session, product_code: str) -> Dict[str, Any]:
    """Run chronological demand forecast evaluation for a product."""
    prod = db.scalar(select(Product).where(Product.product_code == product_code))
    if prod is None:
        return {"found": False, "error": f"Product '{product_code}' not found."}

    rows = db.execute(
        select(SalesObservation.observation_date, SalesObservation.qty, SalesObservation.unit_price)
        .where(SalesObservation.product_id == prod.id)
        .order_by(SalesObservation.observation_date.asc())
    ).all()
    df = pd.DataFrame(
        [{"observation_date": r[0], "qty": r[1], "unit_price": float(r[2])} for r in rows]
    )
    res = evaluate_demand_forecasts(df)
    if not res["sufficient_data"]:
        return {"found": True, "product_code": product_code, "sufficient_data": False, "message": res["message"]}

    return {
        "found": True,
        "product_code": product_code,
        "sufficient_data": True,
        "best_model": res["best_model"],
        "models": [
            {
                "model_name": m.model_name,
                "mae": m.mae,
                "rmse": m.rmse,
                "mape": m.mape,
                "baseline_improvement_pct": m.baseline_improvement_pct,
            }
            for m in res["models"]
        ],
        "source": "PostgreSQL sales_observations",
    }


def simulate_pricing(
    db: Session,
    product_code: str,
    proposed_price: float,
    unit_cost: float = 30.0,
    elasticity: float = -1.2,
) -> Dict[str, Any]:
    """Run what-if pricing simulation grounded in product's latest observed price and avg qty."""
    prod = db.scalar(select(Product).where(Product.product_code == product_code))
    if prod is None:
        return {"found": False, "error": f"Product '{product_code}' not found."}

    latest_sale = db.scalar(
        select(SalesObservation)
        .where(SalesObservation.product_id == prod.id)
        .order_by(SalesObservation.observation_date.desc())
    )
    if latest_sale is None:
        return {"found": False, "error": f"No sales observations for '{product_code}'."}

    avg_qty = db.scalar(select(func.avg(SalesObservation.qty)).where(SalesObservation.product_id == prod.id))
    sim = simulate_pricing_scenarios(
        current_price=float(latest_sale.unit_price),
        proposed_price=proposed_price,
        unit_cost=unit_cost,
        baseline_quantity=float(avg_qty or latest_sale.qty),
        elasticity=elasticity,
    )
    return {
        "found": True,
        "product_code": product_code,
        "assumptions": sim["assumptions"],
        "scenarios": [s.__dict__ for s in sim["scenarios"]],
        "disclaimer": sim["disclaimer"],
        "source": "PostgreSQL sales_observations + constant-elasticity model",
    }


def get_data_quality_summary(db: Session) -> Dict[str, Any]:
    """Summarize ingestion runs, observation counts, and validation issues."""
    total_obs = db.scalar(select(func.count(PriceObservation.id))) or 0
    verified_obs = (
        db.scalar(
            select(func.count(PriceObservation.id)).where(
                PriceObservation.verification_status == "VERIFIED"
            )
        )
        or 0
    )
    total_runs = db.scalar(select(func.count(IngestionRun.id))) or 0
    total_issues = db.scalar(select(func.count(ValidationIssue.id))) or 0
    open_issues = (
        db.scalar(
            select(func.count(ValidationIssue.id)).where(
                ValidationIssue.resolution_status == "OPEN"
            )
        )
        or 0
    )
    return {
        "found": True,
        "total_price_observations": int(total_obs),
        "verified_observations": int(verified_obs),
        "total_ingestion_runs": int(total_runs),
        "total_validation_issues": int(total_issues),
        "open_validation_issues": int(open_issues),
        "source": "PostgreSQL ingestion_runs & validation_issues",
    }


TOOL_REGISTRY: Dict[str, Callable[..., Dict[str, Any]]] = {
    "get_product_benchmark": get_product_benchmark,
    "get_category_trends": get_category_trends,
    "get_price_volatility": get_price_volatility,
    "get_competitor_comparison": get_competitor_comparison,
    "get_forecast_metrics": get_forecast_metrics,
    "simulate_pricing": simulate_pricing,
    "get_data_quality_summary": get_data_quality_summary,
}

TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_product_benchmark",
            "description": "Get competitive price benchmark (own price, competitor mean/min/max, gap) for a product code.",
            "parameters": {
                "type": "object",
                "properties": {"product_code": {"type": "string"}},
                "required": ["product_code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_category_trends",
            "description": "Get historical monthly price trends for a category slug.",
            "parameters": {
                "type": "object",
                "properties": {"category_slug": {"type": "string"}},
                "required": ["category_slug"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_price_volatility",
            "description": "Get price volatility metrics (std dev, CV%, rolling change) for a product.",
            "parameters": {
                "type": "object",
                "properties": {"product_code": {"type": "string"}},
                "required": ["product_code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_competitor_comparison",
            "description": "Compare competitor coverage and lowest-price retailer counts across products.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_forecast_metrics",
            "description": "Evaluate demand forecasting models (Naive, MA, SES, Ridge) for a product.",
            "parameters": {
                "type": "object",
                "properties": {"product_code": {"type": "string"}},
                "required": ["product_code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "simulate_pricing",
            "description": "Run a what-if pricing scenario simulation for a product.",
            "parameters": {
                "type": "object",
                "properties": {
                    "product_code": {"type": "string"},
                    "proposed_price": {"type": "number"},
                    "unit_cost": {"type": "number"},
                    "elasticity": {"type": "number"},
                },
                "required": ["product_code", "proposed_price"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_data_quality_summary",
            "description": "Get dataset coverage, verified observation counts, and validation issue summary.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]
