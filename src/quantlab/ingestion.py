"""Financial market data ingestion (yfinance provider & CSV) with provenance tracking."""

import hashlib
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from marketpulse.db.models import DataSource, IngestionRun, ValidationIssue
from quantlab.db_models import Exchange, Instrument, OHLCVObservation
from shared.db_models import DatasetRegistry


def validate_ohlcv_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, List[Dict[str, Any]]]:
    """Validate OHLCV records without fabricating missing bars."""
    required = ["date", "open", "high", "low", "close", "volume"]
    work = df.copy()
    work.columns = [str(c).strip().lower() for c in work.columns]
    missing = [c for c in required if c not in work.columns]
    if missing:
        raise ValueError(f"Missing required OHLCV columns: {missing}")

    work["obs_date"] = pd.to_datetime(work["date"], utc=True, errors="coerce").dt.date
    for col in ["open", "high", "low", "close", "volume"]:
        work[col] = pd.to_numeric(work[col], errors="coerce")
    if "adj_close" in work.columns:
        work["adj_close"] = pd.to_numeric(work["adj_close"], errors="coerce")
    else:
        work["adj_close"] = work["close"]

    issues: List[Dict[str, Any]] = []
    rejected_idx: set[int] = set()
    seen_dates: set[date] = set()

    for idx, row in work.iterrows():
        d = row["obs_date"]
        if pd.isna(d):
            rejected_idx.add(idx)
            issues.append({"row_index": int(idx), "issue_type": "INVALID_DATE", "severity": "ERROR", "message": "Invalid date"})
            continue
        if d in seen_dates:
            rejected_idx.add(idx)
            issues.append({"row_index": int(idx), "issue_type": "DUPLICATE_DATE", "severity": "ERROR", "message": f"Duplicate date {d}"})
            continue
        seen_dates.add(d)

        if any(pd.isna(row[c]) for c in ["open", "high", "low", "close"]) or row["close"] <= 0 or row["open"] <= 0:
            rejected_idx.add(idx)
            issues.append({"row_index": int(idx), "issue_type": "INVALID_PRICE", "severity": "ERROR", "message": f"Non-positive or missing price on {d}"})
            continue
        if row["high"] < row["low"]:
            rejected_idx.add(idx)
            issues.append({"row_index": int(idx), "issue_type": "HIGH_BELOW_LOW", "severity": "ERROR", "message": f"High < Low on {d}"})
            continue
        if row["high"] < max(row["open"], row["close"]) or row["low"] > min(row["open"], row["close"]):
            rejected_idx.add(idx)
            issues.append({"row_index": int(idx), "issue_type": "OHLC_ENVELOPE_VIOLATION", "severity": "ERROR", "message": f"OHLC envelope violated on {d}"})
            continue
        if pd.isna(row["volume"]) or row["volume"] < 0:
            issues.append({"row_index": int(idx), "issue_type": "NEGATIVE_OR_MISSING_VOLUME", "severity": "WARNING", "message": f"Volume issue on {d}"})

    accepted = work.loc[~work.index.isin(rejected_idx)].sort_values("obs_date").copy()
    rejected = work.loc[work.index.isin(rejected_idx)].copy()
    return accepted, rejected, issues


def fetch_and_save_yfinance_csv(
    symbol: str,
    out_dir: Path,
    period: str = "2y",
    interval: str = "1d",
) -> Path:
    """Fetch real OHLCV history via yfinance and save an immutable raw CSV."""
    import yfinance as yf

    out_dir.mkdir(parents=True, exist_ok=True)
    ticker = yf.Ticker(symbol)
    hist = ticker.history(period=period, interval=interval, auto_adjust=False)
    if hist.empty:
        raise RuntimeError(f"yfinance returned no data for symbol '{symbol}'")

    hist = hist.reset_index()
    rename_map = {
        "Date": "date",
        "Datetime": "date",
        "Open": "open",
        "High": "high",
        "Low": "low",
        "Close": "close",
        "Adj Close": "adj_close",
        "Volume": "volume",
    }
    hist = hist.rename(columns=rename_map)
    cols = [c for c in ["date", "open", "high", "low", "close", "adj_close", "volume"] if c in hist.columns]
    hist = hist[cols]
    out_path = out_dir / f"{symbol.upper()}_{interval}.csv"
    hist.to_csv(out_path, index=False)
    return out_path


def ingest_ohlcv_csv(
    db: Session,
    csv_path: Path,
    symbol: str,
    name: Optional[str] = None,
    exchange_code: str = "NASDAQ",
    currency: str = "USD",
    interval: str = "1d",
    is_benchmark: bool = False,
    source_name: str = "yfinance",
) -> Dict[str, Any]:
    """Idempotently validate and ingest an OHLCV CSV into QuantLab tables."""
    h = hashlib.sha256(csv_path.read_bytes()).hexdigest()

    ds = db.scalar(select(DataSource).where(DataSource.source_code == f"quant_{source_name}"))
    if ds is None:
        ds = DataSource(
            source_code=f"quant_{source_name}",
            name=f"QuantLab Market Data ({source_name})",
            source_type="PERMITTED_API",
            attribution_url="https://finance.yahoo.com/",
            description="Historical OHLCV market data.",
        )
        db.add(ds)
        db.flush()

    exch = db.scalar(select(Exchange).where(Exchange.exchange_code == exchange_code))
    if exch is None:
        exch = Exchange(exchange_code=exchange_code, name=exchange_code, currency=currency)
        db.add(exch)
        db.flush()

    inst = db.scalar(select(Instrument).where(Instrument.symbol == symbol.upper()))
    if inst is None:
        inst = Instrument(
            symbol=symbol.upper(),
            name=name or symbol.upper(),
            exchange_id=exch.id,
            currency=currency,
            is_benchmark=is_benchmark,
        )
        db.add(inst)
        db.flush()

    dataset_code = f"quant_{symbol.upper()}_{interval}_{h[:10]}"
    existing_ds = db.scalar(select(DatasetRegistry).where(DatasetRegistry.dataset_code == dataset_code))
    if existing_ds is not None:
        return {"status": "SKIPPED_ALREADY_INGESTED", "symbol": symbol.upper(), "dataset_code": dataset_code}

    raw_df = pd.read_csv(csv_path)
    accepted, rejected, issues = validate_ohlcv_dataframe(raw_df)

    run = IngestionRun(
        data_source_id=ds.id,
        file_hash=h,
        status="RUNNING",
        total_rows=len(raw_df),
        accepted_rows=len(accepted),
        rejected_rows=len(rejected),
        duplicate_rows=sum(1 for i in issues if i["issue_type"] == "DUPLICATE_DATE"),
        notes=f"OHLCV ingestion for {symbol.upper()} ({interval})",
    )
    db.add(run)
    db.flush()

    for iss in issues:
        db.add(
            ValidationIssue(
                ingestion_run_id=run.id,
                row_index=iss["row_index"],
                issue_type=iss["issue_type"],
                severity=iss["severity"],
                message=iss["message"],
            )
        )

    rows_to_insert = []
    for _, r in accepted.iterrows():
        rows_to_insert.append(
            {
                "instrument_id": inst.id,
                "ingestion_run_id": run.id,
                "observation_date": r["obs_date"],
                "interval": interval,
                "open_price": Decimal(str(round(float(r["open"]), 4))),
                "high_price": Decimal(str(round(float(r["high"]), 4))),
                "low_price": Decimal(str(round(float(r["low"]), 4))),
                "close_price": Decimal(str(round(float(r["close"]), 4))),
                "adj_close_price": Decimal(str(round(float(r["adj_close"]), 4)))
                if pd.notna(r["adj_close"])
                else None,
                "volume": int(r["volume"]) if pd.notna(r["volume"]) and r["volume"] >= 0 else 0,
                "is_adjusted": False,
                "source_name": source_name,
            }
        )

    is_pg = db.bind is not None and db.bind.dialect.name == "postgresql"
    if rows_to_insert:
        if is_pg:
            stmt = pg_insert(OHLCVObservation).values(rows_to_insert).on_conflict_do_nothing(
                constraint="uq_ohlcv_inst_date_int"
            )
            db.execute(stmt)
        else:
            existing_dates = set(
                db.scalars(
                    select(OHLCVObservation.observation_date).where(
                        OHLCVObservation.instrument_id == inst.id,
                        OHLCVObservation.interval == interval,
                    )
                ).all()
            )
            for row_dict in rows_to_insert:
                if row_dict["observation_date"] not in existing_dates:
                    db.add(OHLCVObservation(**row_dict))

    cov_start = str(accepted["obs_date"].min()) if not accepted.empty else None
    cov_end = str(accepted["obs_date"].max()) if not accepted.empty else None
    db.add(
        DatasetRegistry(
            dataset_code=dataset_code,
            domain="quant",
            data_source_id=ds.id,
            collection_method=source_name,
            coverage_start=cov_start,
            coverage_end=cov_end,
            original_record_count=len(raw_df),
            accepted_record_count=len(accepted),
            rejected_record_count=len(rejected),
            validation_summary_json={"issues_count": len(issues)},
        )
    )

    run.status = "COMPLETED"
    run.completed_at = datetime.now(timezone.utc)
    db.commit()

    return {
        "status": "COMPLETED",
        "symbol": symbol.upper(),
        "dataset_code": dataset_code,
        "accepted_rows": len(accepted),
        "rejected_rows": len(rejected),
        "coverage": f"{cov_start} to {cov_end}",
    }
