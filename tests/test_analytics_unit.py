"""Unit tests for data engineering, product matching, and quantitative analytics."""

import pandas as pd

from marketpulse.analytics.benchmarking import (
    compute_discount_percentage,
    compute_product_benchmark,
)
from marketpulse.analytics.elasticity import estimate_price_elasticity
from marketpulse.analytics.forecasting import evaluate_demand_forecasts
from marketpulse.analytics.recommendations import generate_pricing_recommendation
from marketpulse.analytics.simulator import simulate_pricing_scenarios
from marketpulse.analytics.trends import compute_price_trends, compute_volatility_metrics
from marketpulse.pipeline.matching import CatalogProduct, match_product, normalize_brand
from marketpulse.pipeline.validator import validate_historical_dataframe


def test_benchmark_and_missing_competitors():
    bm = compute_product_benchmark(
        own_price=100.0,
        competitor_prices={"comp_1": 90.0, "comp_2": None, "comp_3": 110.0},
    )
    assert bm.competitor_count == 2
    assert bm.comp_mean == 100.0
    assert bm.comp_min == 90.0
    assert bm.comp_max == 110.0
    assert bm.price_spread == 20.0
    assert bm.own_price_gap == 0.0
    assert bm.pct_price_gap == 0.0
    assert bm.lowest_retailer == "comp_1"


def test_discount_calculation():
    assert compute_discount_percentage(100.0, 80.0) == 20.0
    assert compute_discount_percentage(None, 80.0) is None
    assert compute_discount_percentage(0.0, 80.0) is None
    assert compute_discount_percentage(80.0, 100.0) is None


def test_volatility_and_trends():
    insufficient = compute_volatility_metrics([10.0, 12.0], min_observations=3)
    assert insufficient.sufficient_data is False
    assert insufficient.std_dev is None

    vol = compute_volatility_metrics([100.0, 110.0, 90.0, 100.0])
    assert vol.sufficient_data is True
    assert vol.mean_price == 100.0
    assert vol.coeff_variation_pct is not None and vol.coeff_variation_pct > 0

    df = pd.DataFrame(
        [
            {"observation_date": "2024-01-01", "price": 100.0},
            {"observation_date": "2024-02-01", "price": 110.0},
            {"observation_date": "2024-03-01", "price": 120.0},
        ]
    )
    t_df = compute_price_trends(df, window=2)
    assert len(t_df) == 3
    assert t_df.iloc[1]["pct_change"] == 10.0


def test_elasticity_and_forecasting():
    df = pd.DataFrame(
        {
            "observation_date": pd.date_range("2023-01-01", periods=12, freq="MS"),
            "unit_price": [100, 95, 90, 85, 80, 105, 110, 92, 88, 82, 98, 94],
            "qty": [10, 12, 15, 18, 22, 9, 8, 14, 16, 20, 11, 13],
        }
    )
    el = estimate_price_elasticity(df)
    assert el.sufficient_data is True
    assert el.elasticity is not None and el.elasticity < 0

    fc = evaluate_demand_forecasts(df)
    assert fc["sufficient_data"] is True
    assert len(fc["models"]) >= 3


def test_pricing_simulator_and_recommendations():
    sim = simulate_pricing_scenarios(
        current_price=100.0,
        proposed_price=90.0,
        unit_cost=60.0,
        baseline_quantity=10.0,
        elasticity=-1.5,
    )
    central = next(s for s in sim["scenarios"] if s.scenario_name == "proposed_central")
    assert central.proposed_price == 90.0
    assert central.estimated_quantity > 10.0
    assert central.is_model_estimate is True

    bm = compute_product_benchmark(120.0, {"comp_1": 100.0, "comp_2": 100.0, "comp_3": 100.0})
    rec = generate_pricing_recommendation("p1", bm, observation_count=15, relevant_period="2024", elasticity=-1.5)
    assert rec.action == "CONSIDER_PROMOTIONAL_PRICING"


def test_product_matching_spec_guard():
    catalog = [
        CatalogProduct("iphone_15_128", "Apple iPhone 15 128GB Black", brand="Apple", model_number="A3090"),
        CatalogProduct("iphone_15_256", "Apple iPhone 15 256GB Black", brand="Apple", model_number="A3091"),
    ]
    assert normalize_brand("hewlett packard") == "HP"
    # Different spec (512GB) must NOT match 128GB or 256GB
    res = match_product("Apple iPhone 15 512GB Black", "Apple", None, None, catalog)
    assert res.matched_product_id is None
    assert res.needs_manual_review is True


def test_historical_csv_validation_audit():
    df = pd.read_csv("data/raw/retail_price.csv")
    accepted, rejected, issues, summary = validate_historical_dataframe(df)
    assert summary.total_rows == 676
    assert summary.accepted_rows == 676
    assert summary.rejected_rows == 0
    # 75 rows have qty * unit_price != total_price and must be flagged, not silently altered
    mismatch_issues = [i for i in issues if i.issue_type == "PRICE_TOTAL_MISMATCH"]
    assert len(mismatch_issues) == 75
