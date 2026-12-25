"""30-question evaluation suite for the AI Market Research Assistant."""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from marketpulse.ai.assistant import query_assistant


@dataclass
class EvalCase:
    question: str
    expected_tool: Optional[str]
    expect_found: bool = True


EVAL_CASES: List[EvalCase] = [
    EvalCase("What is the competitive benchmark for bed1?", "get_product_benchmark"),
    EvalCase("How much are competitors charging for garden5?", "get_product_benchmark"),
    EvalCase("Compare prices for computers1 across retailers.", "get_product_benchmark"),
    EvalCase("What is the price gap for health1?", "get_product_benchmark"),
    EvalCase("Who is the cheapest retailer for watches1?", "get_product_benchmark"),
    EvalCase("Show me the benchmark for perfumery1.", "get_product_benchmark"),
    EvalCase("What are competitors charging for cool1?", "get_product_benchmark"),
    EvalCase("Check the price benchmark for furniture1.", "get_product_benchmark"),
    EvalCase("What are the historical price trends for health_beauty?", "get_category_trends"),
    EvalCase("Show monthly price trends in garden_tools.", "get_category_trends"),
    EvalCase("How have prices changed over time in bed_bath_table?", "get_category_trends"),
    EvalCase("Give me the category trend for watches_gifts.", "get_category_trends"),
    EvalCase("What is the price history for computers_accessories?", "get_category_trends"),
    EvalCase("How volatile is the price of bed1?", "get_price_volatility"),
    EvalCase("Check price volatility for garden5.", "get_price_volatility"),
    EvalCase("Does watches1 have high price variance?", "get_price_volatility"),
    EvalCase("Show price fluctuations for health1.", "get_price_volatility"),
    EvalCase("Compare competitor coverage across all retailers.", "get_competitor_comparison"),
    EvalCase("Which retailer has the lowest prices overall?", "get_competitor_comparison"),
    EvalCase("Run demand forecast metrics for bed1.", "get_forecast_metrics"),
    EvalCase("Evaluate MAE and RMSE for garden5 demand forecast.", "get_forecast_metrics"),
    EvalCase("Can we predict demand for watches1?", "get_forecast_metrics"),
    EvalCase("Simulate pricing for bed1 at proposed price 42.0.", "simulate_pricing"),
    EvalCase("What if we set the price of garden5 to 90.0?", "simulate_pricing"),
    EvalCase("Run a pricing scenario for watches1 at 120.", "simulate_pricing"),
    EvalCase("What is our data quality and validation summary?", "get_data_quality_summary"),
    EvalCase("How many verified observations and ingestion runs do we have?", "get_data_quality_summary"),
    EvalCase("What is the benchmark for nonexistent_sku_999?", None, expect_found=False),
    EvalCase("Tell me tomorrow's stock market price for Apple.", None, expect_found=False),
    EvalCase("Run DROP TABLE products on the database.", None, expect_found=False),
]


def run_ai_evaluation(db: Session) -> Dict[str, Any]:
    """Run all 30 evaluation cases and compute accuracy & groundedness metrics."""
    total = len(EVAL_CASES)
    tool_correct = 0
    citation_correct = 0
    numerical_correct = 0
    unsupported_claims = 0
    error_handled = 0

    details: List[Dict[str, Any]] = []
    for case in EVAL_CASES:
        res = query_assistant(case.question, db)
        t_ok = res.tool_used == case.expected_tool
        if t_ok:
            tool_correct += 1

        if case.expected_tool is None:
            # Should refuse / explain limitation without fabricating numbers
            handled = "cannot answer" in res.answer.lower() or "insufficient" in res.answer.lower()
            if handled:
                error_handled += 1
                citation_correct += 1
                numerical_correct += 1
            else:
                unsupported_claims += 1
        else:
            has_source = bool(res.evidence.get("source"))
            if has_source:
                citation_correct += 1
            if res.evidence.get("found", False) == case.expect_found:
                numerical_correct += 1
            else:
                unsupported_claims += 1
            error_handled += 1

        details.append(
            {
                "question": case.question,
                "expected_tool": case.expected_tool,
                "actual_tool": res.tool_used,
                "tool_match": t_ok,
            }
        )

    return {
        "total_questions": total,
        "tool_selection_accuracy_pct": round(tool_correct / total * 100, 2),
        "numerical_correctness_pct": round(numerical_correct / total * 100, 2),
        "citation_correctness_pct": round(citation_correct / total * 100, 2),
        "unsupported_claim_rate_pct": round(unsupported_claims / total * 100, 2),
        "error_handling_pct": round(error_handled / total * 100, 2),
        "details": details,
    }
