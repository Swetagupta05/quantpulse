"""Idempotent CSV and observation ingestion into PostgreSQL."""

import hashlib
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from marketpulse.db.models import (
    Brand,
    Category,
    DataSource,
    IngestionRun,
    PriceObservation,
    Product,
    Retailer,
    SalesObservation,
    ValidationIssue,
)
from marketpulse.pipeline.matching import normalize_brand
from marketpulse.pipeline.validator import (
    validate_competitor_observations,
    validate_historical_dataframe,
)


def compute_file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _get_or_create_data_source(
    db: Session,
    source_code: str,
    name: str,
    source_type: str,
    attribution_url: Optional[str] = None,
    description: Optional[str] = None,
) -> DataSource:
    ds = db.scalar(select(DataSource).where(DataSource.source_code == source_code))
    if ds is None:
        ds = DataSource(
            source_code=source_code,
            name=name,
            source_type=source_type,
            attribution_url=attribution_url,
            description=description,
        )
        db.add(ds)
        db.flush()
    return ds


def _get_or_create_category(db: Session, slug: str) -> Category:
    cat = db.scalar(select(Category).where(Category.slug == slug))
    if cat is None:
        cat = Category(slug=slug, display_name=slug.replace("_", " ").title())
        db.add(cat)
        db.flush()
    return cat


def _get_or_create_retailer(
    db: Session, retailer_code: str, name: str, is_own_store: bool = False
) -> Retailer:
    ret = db.scalar(select(Retailer).where(Retailer.retailer_code == retailer_code))
    if ret is None:
        ret = Retailer(retailer_code=retailer_code, name=name, is_own_store=is_own_store)
        db.add(ret)
        db.flush()
    return ret


def _get_or_create_brand(db: Session, brand_name: Optional[str]) -> Optional[Brand]:
    if not brand_name:
        return None
    canonical = normalize_brand(brand_name)
    brand = db.scalar(select(Brand).where(Brand.name == canonical))
    if brand is None:
        brand = Brand(name=canonical, canonical_name=canonical)
        db.add(brand)
        db.flush()
    return brand


def ingest_historical_csv(db: Session, csv_path: Path) -> Dict[str, Any]:
    """Idempotently validate and ingest the historical retail_price.csv benchmark dataset."""
    file_hash = compute_file_hash(csv_path)
    ds = _get_or_create_data_source(
        db,
        source_code="ayush714_retail_price_csv",
        name="Retail Price Optimization Benchmark Dataset",
        source_type="HISTORICAL_BENCHMARK",
        attribution_url="https://github.com/ayush714/retail-price-optimization",
        description="676 monthly product-level pricing and sales records (Jan 2017 - Aug 2018).",
    )

    existing_run = db.scalar(
        select(IngestionRun).where(
            IngestionRun.data_source_id == ds.id,
            IngestionRun.file_hash == file_hash,
            IngestionRun.status == "COMPLETED",
        )
    )
    if existing_run is not None:
        return {
            "status": "SKIPPED_ALREADY_INGESTED",
            "ingestion_run_id": existing_run.id,
            "file_hash": file_hash,
            "accepted_rows": existing_run.accepted_rows,
            "rejected_rows": existing_run.rejected_rows,
        }

    df = pd.read_csv(csv_path)
    accepted_df, rejected_df, issues, summary = validate_historical_dataframe(df)

    run = IngestionRun(
        data_source_id=ds.id,
        file_hash=file_hash,
        status="RUNNING",
        total_rows=summary.total_rows,
        accepted_rows=summary.accepted_rows,
        rejected_rows=summary.rejected_rows,
        duplicate_rows=summary.duplicate_rows,
        notes=f"Ingested from {csv_path.name}",
    )
    db.add(run)
    db.flush()

    for issue in issues:
        db.add(
            ValidationIssue(
                ingestion_run_id=run.id,
                row_index=issue.row_index,
                issue_type=issue.issue_type,
                severity=issue.severity.value,
                field_name=issue.field_name,
                message=issue.message,
                resolution_status="OPEN",
            )
        )

    own_retailer = _get_or_create_retailer(db, "own_store", "Benchmark Own Store", is_own_store=True)
    comp_retailers = {
        "comp_1": _get_or_create_retailer(db, "comp_1", "Competitor 1 (Historical)"),
        "comp_2": _get_or_create_retailer(db, "comp_2", "Competitor 2 (Historical)"),
        "comp_3": _get_or_create_retailer(db, "comp_3", "Competitor 3 (Historical)"),
    }

    category_cache: Dict[str, Category] = {}
    product_cache: Dict[str, Product] = {}

    is_pg = db.bind is not None and db.bind.dialect.name == "postgresql"

    price_rows: List[Dict[str, Any]] = []
    sales_rows: List[Dict[str, Any]] = []

    for _, row in accepted_df.iterrows():
        cat_slug = str(row["product_category_name"]).strip()
        if cat_slug not in category_cache:
            category_cache[cat_slug] = _get_or_create_category(db, cat_slug)
        cat = category_cache[cat_slug]

        prod_code = str(row["product_id"]).strip()
        if prod_code not in product_cache:
            prod = db.scalar(select(Product).where(Product.product_code == prod_code))
            if prod is None:
                prod = Product(
                    product_code=prod_code,
                    title=f"{cat.display_name} - {prod_code}",
                    category_id=cat.id,
                    weight_g=int(row["product_weight_g"]) if pd.notna(row.get("product_weight_g")) else None,
                    volume_cm3=int(row["volume"]) if pd.notna(row.get("volume")) else None,
                    avg_score=float(row["product_score"]) if pd.notna(row.get("product_score")) else None,
                )
                db.add(prod)
                db.flush()
            product_cache[prod_code] = prod
        prod = product_cache[prod_code]

        obs_date = row["parsed_month_year"].date()
        obs_ts = datetime(obs_date.year, obs_date.month, obs_date.day, tzinfo=timezone.utc)

        sales_rows.append(
            {
                "product_id": prod.id,
                "ingestion_run_id": run.id,
                "observation_date": obs_date,
                "qty": int(row["qty"]),
                "total_price": Decimal(str(round(float(row["total_price"]), 4))),
                "unit_price": Decimal(str(round(float(row["unit_price"]), 4))),
                "freight_price": Decimal(str(round(float(row["freight_price"]), 4)))
                if pd.notna(row.get("freight_price"))
                else None,
                "customers": int(row["customers"]) if pd.notna(row.get("customers")) else None,
                "weekday": int(row["weekday"]) if pd.notna(row.get("weekday")) else None,
                "weekend": int(row["weekend"]) if pd.notna(row.get("weekend")) else None,
                "holiday": int(row["holiday"]) if pd.notna(row.get("holiday")) else None,
                "seasonality_index": float(row["s"]) if pd.notna(row.get("s")) else None,
                "lag_price": Decimal(str(round(float(row["lag_price"]), 4)))
                if pd.notna(row.get("lag_price"))
                else None,
            }
        )

        # Own store price observation
        price_rows.append(
            {
                "product_id": prod.id,
                "retailer_id": own_retailer.id,
                "ingestion_run_id": run.id,
                "listed_price": None,
                "selling_price": Decimal(str(round(float(row["unit_price"]), 4))),
                "currency": "BRL",
                "shipping_cost": Decimal(str(round(float(row["freight_price"]), 4)))
                if pd.notna(row.get("freight_price"))
                else None,
                "availability": "IN_STOCK",
                "observation_timestamp": obs_ts,
                "source_type": "HISTORICAL_BENCHMARK",
                "verification_status": "VERIFIED",
                "matching_confidence": 1.0,
            }
        )

        # Competitor price observations (only when present and > 0; never fabricate)
        for comp_col, fp_col in [("comp_1", "fp1"), ("comp_2", "fp2"), ("comp_3", "fp3")]:
            val = row.get(comp_col)
            if pd.notna(val) and float(val) > 0:
                fp_val = row.get(fp_col)
                price_rows.append(
                    {
                        "product_id": prod.id,
                        "retailer_id": comp_retailers[comp_col].id,
                        "ingestion_run_id": run.id,
                        "listed_price": None,
                        "selling_price": Decimal(str(round(float(val), 4))),
                        "currency": "BRL",
                        "shipping_cost": Decimal(str(round(float(fp_val), 4)))
                        if pd.notna(fp_val) and float(fp_val) >= 0
                        else None,
                        "availability": "IN_STOCK",
                        "observation_timestamp": obs_ts,
                        "source_type": "HISTORICAL_BENCHMARK",
                        "verification_status": "VERIFIED",
                        "matching_confidence": 1.0,
                    }
                )

    if is_pg:
        if sales_rows:
            stmt = pg_insert(SalesObservation).values(sales_rows).on_conflict_do_nothing(
                constraint="uq_sales_prod_date"
            )
            db.execute(stmt)
        if price_rows:
            stmt = pg_insert(PriceObservation).values(price_rows).on_conflict_do_nothing(
                constraint="uq_price_obs_dedup"
            )
            db.execute(stmt)
    else:
        for sr in sales_rows:
            db.add(SalesObservation(**sr))
        for pr in price_rows:
            db.add(PriceObservation(**pr))

    run.status = "COMPLETED"
    run.completed_at = datetime.now(timezone.utc)
    db.commit()

    return {
        "status": "COMPLETED",
        "ingestion_run_id": run.id,
        "file_hash": file_hash,
        "total_rows": summary.total_rows,
        "accepted_rows": summary.accepted_rows,
        "rejected_rows": summary.rejected_rows,
        "duplicate_rows": summary.duplicate_rows,
        "warning_count": summary.warning_count,
        "error_count": summary.error_count,
    }


def ingest_competitor_observations(
    db: Session,
    records: List[Dict[str, Any]],
    source_code: str = "manual_competitor_entry",
    source_name: str = "Manual / CSV Competitor Observations",
) -> Dict[str, Any]:
    """Validate and ingest standardized competitor observations."""
    ds = _get_or_create_data_source(
        db,
        source_code=source_code,
        name=source_name,
        source_type="MANUAL_VERIFIED",
        description="Standardized competitor pricing observations.",
    )
    accepted, rejected, issues, summary = validate_competitor_observations(records)

    run = IngestionRun(
        data_source_id=ds.id,
        status="RUNNING",
        total_rows=summary.total_rows,
        accepted_rows=summary.accepted_rows,
        rejected_rows=summary.rejected_rows,
        duplicate_rows=summary.duplicate_rows,
    )
    db.add(run)
    db.flush()

    for issue in issues:
        db.add(
            ValidationIssue(
                ingestion_run_id=run.id,
                row_index=issue.row_index,
                issue_type=issue.issue_type,
                severity=issue.severity.value,
                field_name=issue.field_name,
                message=issue.message,
                raw_payload=issue.raw_payload,
            )
        )

    for obs in accepted:
        cat = _get_or_create_category(db, obs.category.strip().lower().replace(" ", "_"))
        brand = _get_or_create_brand(db, obs.brand)
        prod = db.scalar(select(Product).where(Product.product_code == obs.product_id))
        if prod is None:
            prod = Product(
                product_code=obs.product_id,
                title=obs.retailer_product_name,
                category_id=cat.id,
                brand_id=brand.id if brand else None,
                model_number=obs.model_number,
            )
            db.add(prod)
            db.flush()

        ret = _get_or_create_retailer(db, obs.retailer_id, obs.retailer_id.replace("_", " ").title())
        db.add(
            PriceObservation(
                external_observation_id=obs.observation_id,
                product_id=prod.id,
                retailer_id=ret.id,
                ingestion_run_id=run.id,
                listed_price=obs.listed_price,
                selling_price=obs.selling_price,
                currency=obs.currency,
                shipping_cost=obs.shipping_cost,
                availability=obs.availability.value,
                product_url=obs.product_url,
                observation_timestamp=obs.observation_timestamp,
                source_type=obs.source_type.value,
                verification_status=obs.verification_status.value,
                matching_confidence=obs.matching_confidence,
            )
        )

    run.status = "COMPLETED"
    run.completed_at = datetime.now(timezone.utc)
    db.commit()

    return {
        "status": "COMPLETED",
        "ingestion_run_id": run.id,
        "total_rows": summary.total_rows,
        "accepted_rows": summary.accepted_rows,
        "rejected_rows": summary.rejected_rows,
        "warning_count": summary.warning_count,
        "error_count": summary.error_count,
    }
