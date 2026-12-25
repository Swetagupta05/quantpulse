"""Interactive what-if pricing scenario simulator."""

from dataclasses import dataclass
from typing import Dict, List


@dataclass
class ScenarioOutput:
    scenario_name: str
    proposed_price: float
    estimated_quantity: float
    revenue: float
    gross_profit: float
    margin_percentage: float
    is_model_estimate: bool = True


def simulate_pricing_scenarios(
    current_price: float,
    proposed_price: float,
    unit_cost: float,
    baseline_quantity: float,
    elasticity: float = -1.2,
    duration_months: int = 1,
) -> Dict[str, object]:
    """
    Simulate baseline, conservative, and optimistic pricing scenarios.
    Explicitly separates scenario assumptions from observed market data.
    """
    if current_price <= 0 or proposed_price <= 0:
        raise ValueError("current_price and proposed_price must be positive")
    if unit_cost < 0 or baseline_quantity < 0 or duration_months < 1:
        raise ValueError("unit_cost, baseline_quantity must be >= 0 and duration_months >= 1")

    def _calc(name: str, price: float, qty: float) -> ScenarioOutput:
        total_qty = qty * duration_months
        revenue = price * total_qty
        profit = (price - unit_cost) * total_qty
        margin_pct = ((price - unit_cost) / price) * 100.0 if price > 0 else 0.0
        return ScenarioOutput(
            scenario_name=name,
            proposed_price=round(price, 2),
            estimated_quantity=round(total_qty, 2),
            revenue=round(revenue, 2),
            gross_profit=round(profit, 2),
            margin_percentage=round(margin_pct, 2),
            is_model_estimate=(name != "current_baseline"),
        )

    price_ratio = proposed_price / current_price
    # Constant-elasticity demand approximation: Q_new = Q_base * (P_new / P_cur)^elasticity
    central_qty = baseline_quantity * (price_ratio ** elasticity)
    # Conservative (more elastic downside / less elastic upside) vs Optimistic
    cons_elast = elasticity * 1.25 if proposed_price > current_price else elasticity * 0.75
    opt_elast = elasticity * 0.75 if proposed_price > current_price else elasticity * 1.25

    cons_qty = baseline_quantity * (price_ratio ** cons_elast)
    opt_qty = baseline_quantity * (price_ratio ** opt_elast)

    scenarios: List[ScenarioOutput] = [
        _calc("current_baseline", current_price, baseline_quantity),
        _calc("proposed_central", proposed_price, central_qty),
        _calc("proposed_conservative", proposed_price, cons_qty),
        _calc("proposed_optimistic", proposed_price, opt_qty),
    ]

    return {
        "assumptions": {
            "current_price": current_price,
            "proposed_price": proposed_price,
            "unit_cost": unit_cost,
            "baseline_monthly_quantity": baseline_quantity,
            "elasticity_used": elasticity,
            "duration_months": duration_months,
            "demand_model": "Constant-elasticity approximation Q_new = Q_base * (P_new / P_cur)^elasticity",
        },
        "scenarios": scenarios,
        "disclaimer": "All proposed scenario outputs are model-based estimates, not guaranteed market outcomes.",
    }
