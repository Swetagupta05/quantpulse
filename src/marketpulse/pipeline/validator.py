"""Reproducible data validation, duplicate detection, and anomaly flagging."""

from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from pydantic import ValidationError

from marketpulse.pipeline.schemas import (
    CompetitorObservationInput,
    IssueSeverity,
    PipelineSummary,
    ValidationIssueRecord,
)

HISTORICAL_REQUIRED_COLUMNS = [
    "product_id",
    "product_category_name",
    "month_year",
    "qty",
    "total_price",
    "freight_price",
    "unit_price",
    "month",
    "year",
    "comp_1",
    "comp_2",
    "comp_3",
]


def validate_historical_dataframe(
    df: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame, List[ValidationIssueRecord], PipelineSummary]:
    """Validate and audit the historical retail_price.csv dataframe without silently altering data."""
    issues: List[ValidationIssueRecord] = []
    missing_cols = [c for c in HISTORICAL_REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        issues.append(
            ValidationIssueRecord(
                issue_type="MISSING_COLUMNS",
                severity=IssueSeverity.ERROR,
                message=f"Missing required columns: {', '.join(missing_cols)}",
            )
        )
        summary = PipelineSummary(
            total_rows=len(df),
            accepted_rows=0,
            rejected_rows=len(df),
            duplicate_rows=0,
            warning_count=0,
            error_count=1,
        )
        return df.iloc[0:0].copy(), df.copy(), issues, summary

    work = df.copy()
    missing_counts = {str(k): int(v) for k, v in work.isna().sum().items() if v > 0}

    rejected_indices: set[int] = set()
    seen_keys: set[Tuple[str, str]] = set()
    duplicate_count = 0

    # Parse dates safely
    parsed_dates = pd.to_datetime(work["month_year"], format="%d-%m-%Y", errors="coerce")
    work["parsed_month_year"] = parsed_dates

    # Precompute product price mean/std for statistical outlier flagging (flagged, not deleted)
    unit_prices = pd.to_numeric(work["unit_price"], errors="coerce")
    prod_stats = (
        work.assign(_up=unit_prices)
        .groupby("product_id")["_up"]
        .agg(["mean", "std"])
        .to_dict(orient="index")
    )

    for idx, row in work.iterrows():
        row_idx = int(idx) if isinstance(idx, (int, np.integer)) else None
        pid = str(row.get("product_id", "")).strip()
        my = str(row.get("month_year", "")).strip()

        if not pid:
            rejected_indices.add(idx)
            issues.append(
                ValidationIssueRecord(
                    row_index=row_idx,
                    issue_type="MISSING_PRODUCT_ID",
                    severity=IssueSeverity.ERROR,
                    field_name="product_id",
                    message="product_id is empty",
                )
            )
            continue

        if pd.isna(row["parsed_month_year"]):
            rejected_indices.add(idx)
            issues.append(
                ValidationIssueRecord(
                    row_index=row_idx,
                    issue_type="INVALID_DATE",
                    severity=IssueSeverity.ERROR,
                    field_name="month_year",
                    message=f"Invalid month_year format: {my}",
                )
            )
            continue

        # Duplicate detection
        key = (pid, my)
        if key in seen_keys:
            duplicate_count += 1
            rejected_indices.add(idx)
            issues.append(
                ValidationIssueRecord(
                    row_index=row_idx,
                    issue_type="DUPLICATE_OBSERVATION",
                    severity=IssueSeverity.ERROR,
                    field_name="product_id,month_year",
                    message=f"Duplicate record for product {pid} in {my}",
                )
            )
            continue
        seen_keys.add(key)

        # Numeric checks: never replace unknown prices with 0
        try:
            qty = float(row["qty"])
            unit_price = float(row["unit_price"])
            total_price = float(row["total_price"])
        except (TypeError, ValueError):
            rejected_indices.add(idx)
            issues.append(
                ValidationIssueRecord(
                    row_index=row_idx,
                    issue_type="INVALID_NUMERIC",
                    severity=IssueSeverity.ERROR,
                    message="Non-numeric qty, unit_price, or total_price",
                )
            )
            continue

        if unit_price <= 0 or total_price <= 0 or qty < 0:
            rejected_indices.add(idx)
            issues.append(
                ValidationIssueRecord(
                    row_index=row_idx,
                    issue_type="NON_POSITIVE_PRICE_OR_NEGATIVE_QTY",
                    severity=IssueSeverity.ERROR,
                    message=f"Invalid values: qty={qty}, unit_price={unit_price}, total_price={total_price}",
                )
            )
            continue

        # Audit qty * unit_price vs total_price (do NOT silently correct)
        if abs(qty * unit_price - total_price) > 0.05:
            issues.append(
                ValidationIssueRecord(
                    row_index=row_idx,
                    issue_type="PRICE_TOTAL_MISMATCH",
                    severity=IssueSeverity.WARNING,
                    field_name="total_price",
                    message=(
                        f"qty ({qty}) * unit_price ({unit_price:.4f}) = {qty * unit_price:.2f} "
                        f"differs from total_price ({total_price:.2f})"
                    ),
                )
            )

        # Flag large price deviations (>50% from lag_price or >3 std dev) without deleting
        lag = row.get("lag_price")
        if pd.notna(lag) and float(lag) > 0:
            pct_diff = abs(unit_price - float(lag)) / float(lag)
            if pct_diff > 0.50:
                issues.append(
                    ValidationIssueRecord(
                        row_index=row_idx,
                        issue_type="LARGE_PRICE_CHANGE",
                        severity=IssueSeverity.WARNING,
                        field_name="unit_price",
                        message=f"MoM price change {pct_diff:.1%} exceeds 50% threshold",
                    )
                )

        stats = prod_stats.get(pid)
        if stats and pd.notna(stats["std"]) and stats["std"] > 0:
            z_score = abs(unit_price - stats["mean"]) / stats["std"]
            if z_score > 3.0:
                issues.append(
                    ValidationIssueRecord(
                        row_index=row_idx,
                        issue_type="STATISTICAL_PRICE_OUTLIER",
                        severity=IssueSeverity.WARNING,
                        field_name="unit_price",
                        message=f"Unit price {unit_price:.2f} has z-score {z_score:.2f} (>3.0)",
                    )
                )

    accepted_mask = ~work.index.isin(rejected_indices)
    accepted_df = work.loc[accepted_mask].copy()
    rejected_df = work.loc[~accepted_mask].copy()

    warning_count = sum(1 for i in issues if i.severity == IssueSeverity.WARNING)
    error_count = sum(1 for i in issues if i.severity == IssueSeverity.ERROR)

    summary = PipelineSummary(
        total_rows=len(work),
        accepted_rows=len(accepted_df),
        rejected_rows=len(rejected_df),
        duplicate_rows=duplicate_count,
        warning_count=warning_count,
        error_count=error_count,
        missing_value_counts=missing_counts,
    )
    return accepted_df, rejected_df, issues, summary


def validate_competitor_observations(
    records: List[Dict[str, Any]],
) -> Tuple[List[CompetitorObservationInput], List[Dict[str, Any]], List[ValidationIssueRecord], PipelineSummary]:
    """Validate standardized competitor observation records."""
    accepted: List[CompetitorObservationInput] = []
    rejected: List[Dict[str, Any]] = []
    issues: List[ValidationIssueRecord] = []
    seen_keys: set[Tuple[str, str, str, str]] = set()
    duplicates = 0

    for idx, raw in enumerate(records):
        try:
            obs = CompetitorObservationInput.model_validate(raw)
        except ValidationError as exc:
            rejected.append(raw)
            issues.append(
                ValidationIssueRecord(
                    row_index=idx,
                    issue_type="SCHEMA_VALIDATION_ERROR",
                    severity=IssueSeverity.ERROR,
                    message=str(exc),
                    raw_payload=raw,
                )
            )
            continue

        dedup_key = (
            obs.product_id,
            obs.retailer_id,
            obs.observation_timestamp.isoformat(),
            str(obs.selling_price),
        )
        if dedup_key in seen_keys:
            duplicates += 1
            rejected.append(raw)
            issues.append(
                ValidationIssueRecord(
                    row_index=idx,
                    issue_type="DUPLICATE_OBSERVATION",
                    severity=IssueSeverity.ERROR,
                    message=f"Duplicate observation for {obs.product_id} at {obs.retailer_id}",
                    raw_payload=raw,
                )
            )
            continue
        seen_keys.add(dedup_key)

        if obs.listed_price is not None and obs.selling_price > obs.listed_price:
            issues.append(
                ValidationIssueRecord(
                    row_index=idx,
                    issue_type="SELLING_ABOVE_LISTED_PRICE",
                    severity=IssueSeverity.WARNING,
                    field_name="selling_price",
                    message=(
                        f"selling_price ({obs.selling_price}) exceeds listed_price ({obs.listed_price})"
                    ),
                )
            )

        accepted.append(obs)

    summary = PipelineSummary(
        total_rows=len(records),
        accepted_rows=len(accepted),
        rejected_rows=len(rejected),
        duplicate_rows=duplicates,
        warning_count=sum(1 for i in issues if i.severity == IssueSeverity.WARNING),
        error_count=sum(1 for i in issues if i.severity == IssueSeverity.ERROR),
    )
    return accepted, rejected, issues, summary
