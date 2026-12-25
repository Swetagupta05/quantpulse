"""Explainable pricing recommendation engine."""

from dataclasses import dataclass
from typing import Any, Dict, Optional

from marketpulse.analytics.benchmarking import BenchmarkResult


@dataclass
class RecommendationOutput:
    action: str
    confidence_level: str
    calculation_method: str
    relevant_period: str
    supporting_observations: Dict[str, Any]
    assumptions: str
    limitations: str
    rationale: str


def generate_pricing_recommendation(
    product_code: str,
    benchmark: BenchmarkResult,
    observation_count: int,
    relevant_period: str,
    elasticity: Optional[float] = None,
    volatility_cv_pct: Optional[float] = None,
) -> RecommendationOutput:
    """
    Generate an evidence-backed pricing recommendation with explicit assumptions and limitations.
    Actions:
      - MAINTAIN_PRICE
      - REVIEW_ABOVE_MARKET_PRICING
      - INVESTIGATE_UNDERPRICING
      - CONSIDER_PROMOTIONAL_PRICING
      - COLLECT_ADDITIONAL_DATA
      - INSUFFICIENT_EVIDENCE
    """
    evidence: Dict[str, Any] = {
        "product_code": product_code,
        "observation_count": observation_count,
        "own_price": benchmark.own_price,
        "comp_mean": benchmark.comp_mean,
        "comp_min": benchmark.comp_min,
        "comp_max": benchmark.comp_max,
        "pct_price_gap": benchmark.pct_price_gap,
        "competitor_count": benchmark.competitor_count,
        "elasticity": elasticity,
        "volatility_cv_pct": volatility_cv_pct,
    }

    if benchmark.own_price is None or benchmark.competitor_count == 0 or observation_count < 2:
        return RecommendationOutput(
            action="INSUFFICIENT_EVIDENCE",
            confidence_level="LOW",
            calculation_method="Benchmark coverage & sample-size threshold check",
            relevant_period=relevant_period,
            supporting_observations=evidence,
            assumptions="Requires at least 1 own price, 1 competitor price, and >= 2 observations.",
            limitations="Missing competitor coverage or own-store price prevents benchmark comparison.",
            rationale=f"Cannot benchmark {product_code}: competitor_count={benchmark.competitor_count}, obs={observation_count}.",
        )

    if observation_count < 5 or benchmark.competitor_count < 2:
        return RecommendationOutput(
            action="COLLECT_ADDITIONAL_DATA",
            confidence_level="LOW",
            calculation_method="Coverage & observation sufficiency rule",
            relevant_period=relevant_period,
            supporting_observations=evidence,
            assumptions="Reliable pricing decisions require >= 5 observations and >= 2 competitors.",
            limitations="Small sample size increases sensitivity to transient promotional noise.",
            rationale=f"Preliminary gap is {benchmark.pct_price_gap}%, but only {observation_count} observations across {benchmark.competitor_count} competitors.",
        )

    pct_gap = benchmark.pct_price_gap or 0.0
    conf = "HIGH" if observation_count >= 12 and benchmark.competitor_count >= 3 else "MEDIUM"

    if pct_gap > 10.0:
        if elasticity is not None and elasticity < -1.0:
            action = "CONSIDER_PROMOTIONAL_PRICING"
            rationale = (
                f"Own price is {pct_gap:.1f}% above competitor mean ({benchmark.comp_mean}) "
                f"with elastic demand estimate ({elasticity:.2f}); targeted promotion may improve volume."
            )
        else:
            action = "REVIEW_ABOVE_MARKET_PRICING"
            rationale = (
                f"Own price ({benchmark.own_price}) is {pct_gap:.1f}% above competitor mean "
                f"({benchmark.comp_mean}); review brand/shipping differentiation or margin trade-offs."
            )
    elif pct_gap < -10.0:
        action = "INVESTIGATE_UNDERPRICING"
        rationale = (
            f"Own price ({benchmark.own_price}) is {abs(pct_gap):.1f}% below competitor mean "
            f"({benchmark.comp_mean}); verify unit cost, margin, and whether price can be raised."
        )
    else:
        action = "MAINTAIN_PRICE"
        rationale = (
            f"Own price ({benchmark.own_price}) is within ±10% of competitor mean "
            f"({benchmark.comp_mean}, gap {pct_gap:+.1f}%)."
        )

    return RecommendationOutput(
        action=action,
        confidence_level=conf,
        calculation_method="Competitive price-gap threshold (±10%) + demand elasticity check",
        relevant_period=relevant_period,
        supporting_observations=evidence,
        assumptions="Assumes matched products are specification-equivalent and competitor prices reflect active offers.",
        limitations="Does not account for unobserved supplier rebates, inventory holding costs, or non-price conversion factors.",
        rationale=rationale,
    )
