"""FastAPI application entrypoint and route registration."""

import logging
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from marketpulse.ai.assistant import query_assistant
from marketpulse.analytics.benchmarking import compute_product_benchmark
from marketpulse.analytics.elasticity import estimate_price_elasticity
from marketpulse.analytics.forecasting import evaluate_demand_forecasts
from marketpulse.analytics.recommendations import generate_pricing_recommendation
from marketpulse.analytics.simulator import simulate_pricing_scenarios
from marketpulse.analytics.trends import compute_price_trends, compute_volatility_metrics
from marketpulse.api.dependencies import require_admin_key
from marketpulse.api.schemas import (
    AIQueryRequest,
    ElasticityRequest,
    ForecastRequest,
    IssueResolutionRequest,
    MatchReviewRequest,
    ProductCreateRequest,
    ProductResponse,
    ReportGenerateRequest,
    RetailerResponse,
    SimulateRequest,
)
from marketpulse.config import get_settings
from marketpulse.db.models import (
    Brand,
    Category,
    DataSource,
    ForecastRun,
    IngestionRun,
    PriceObservation,
    Product,
    ProductMatch,
    ResearchReport,
    Retailer,
    RetailerProductListing,
    SalesObservation,
    ValidationIssue,
)
from marketpulse.db.queries import (
    category_wise_pricing,
    competitor_coverage,
    top_products_by_price_gap,
)
from marketpulse.db.session import get_db
from marketpulse.ingestion.loader import ingest_competitor_observations, ingest_historical_csv
from marketpulse.logging_config import setup_logging
from marketpulse.pipeline.matching import normalize_brand
from marketpulse.pipeline.schemas import CompetitorObservationInput
from quantlab.api_router import data_router, experiments_router, quant_router

settings = get_settings()
setup_logging(level=settings.log_level, json_logs=(settings.app_env == "production"))
logger = logging.getLogger("marketpulse.api")

app = FastAPI(
    title="QuantPulse API",
    version="0.2.0",
    description="Unified Quantitative Research (QuantLab) & Competitive Market Intelligence (MarketPulse) REST API.",
)

app.include_router(quant_router)
app.include_router(experiments_router)
app.include_router(data_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def safe_global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error. Check server logs for details."},
    )


@app.get("/health")
def health_check(db: Session = Depends(get_db)) -> Dict[str, Any]:
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "unreachable",
        "environment": settings.app_env,
    }


@app.get("/overview")
def get_overview(db: Session = Depends(get_db)) -> Dict[str, Any]:
    total_products = db.scalar(select(func.count(Product.id))) or 0
    total_retailers = db.scalar(select(func.count(Retailer.id))) or 0
    verified_obs = (
        db.scalar(
            select(func.count(PriceObservation.id)).where(
                PriceObservation.verification_status == "VERIFIED"
            )
        )
        or 0
    )
    latest_obs = db.scalar(select(func.max(PriceObservation.observation_timestamp)))
    gaps = top_products_by_price_gap(db, limit=100)
    avg_gap_pct = (
        round(sum(float(g["pct_price_gap"]) for g in gaps if g["pct_price_gap"] is not None) / len(gaps), 2)
        if gaps
        else 0.0
    )
    above = sum(1 for g in gaps if g["pct_price_gap"] is not None and float(g["pct_price_gap"]) > 0)
    below = sum(1 for g in gaps if g["pct_price_gap"] is not None and float(g["pct_price_gap"]) < 0)
    return {
        "total_products": int(total_products),
        "total_retailers": int(total_retailers),
        "verified_observations": int(verified_obs),
        "avg_price_gap_pct": avg_gap_pct,
        "products_above_benchmark": above,
        "products_below_benchmark": below,
        "latest_observation_date": latest_obs.isoformat() if latest_obs else None,
    }


@app.get("/products", response_model=List[ProductResponse])
def list_products(
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> List[ProductResponse]:
    stmt = (
        select(Product, Category.slug, Brand.name)
        .join(Category, Category.id == Product.category_id)
        .outerjoin(Brand, Brand.id == Product.brand_id)
    )
    if category:
        stmt = stmt.where(Category.slug == category)
    if search:
        like_pat = f"%{search}%"
        stmt = stmt.where(Product.product_code.ilike(like_pat) | Product.title.ilike(like_pat))
    rows = db.execute(stmt.order_by(Product.product_code).offset(offset).limit(limit)).all()
    return [
        ProductResponse(
            id=p.id,
            product_code=p.product_code,
            title=p.title,
            category=cat_slug,
            brand=brand_name,
            model_number=p.model_number,
            sku=p.sku,
            avg_score=p.avg_score,
        )
        for p, cat_slug, brand_name in rows
    ]


@app.post("/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreateRequest,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin_key),
) -> ProductResponse:
    existing = db.scalar(select(Product).where(Product.product_code == payload.product_code))
    if existing:
        raise HTTPException(status_code=409, detail=f"Product '{payload.product_code}' already exists.")

    cat = db.scalar(select(Category).where(Category.slug == payload.category_slug))
    if cat is None:
        cat = Category(slug=payload.category_slug, display_name=payload.category_slug.replace("_", " ").title())
        db.add(cat)
        db.flush()

    brand_id = None
    brand_name = None
    if payload.brand_name:
        canonical = normalize_brand(payload.brand_name)
        brand = db.scalar(select(Brand).where(Brand.name == canonical))
        if brand is None:
            brand = Brand(name=canonical, canonical_name=canonical)
            db.add(brand)
            db.flush()
        brand_id = brand.id
        brand_name = brand.name

    prod = Product(
        product_code=payload.product_code,
        title=payload.title,
        category_id=cat.id,
        brand_id=brand_id,
        model_number=payload.model_number,
        sku=payload.sku,
        unit_cost=payload.unit_cost,
    )
    db.add(prod)
    db.commit()
    db.refresh(prod)

    return ProductResponse(
        id=prod.id,
        product_code=prod.product_code,
        title=prod.title,
        category=cat.slug,
        brand=brand_name,
        model_number=prod.model_number,
        sku=prod.sku,
        avg_score=prod.avg_score,
    )


@app.get("/retailers", response_model=List[RetailerResponse])
def list_retailers(db: Session = Depends(get_db)) -> List[RetailerResponse]:
    rows = db.scalars(select(Retailer).order_by(Retailer.retailer_code)).all()
    return [
        RetailerResponse(
            id=r.id,
            retailer_code=r.retailer_code,
            name=r.name,
            domain=r.domain,
            is_own_store=r.is_own_store,
        )
        for r in rows
    ]


@app.get("/categories")
def list_categories(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    return category_wise_pricing(db)


@app.post("/observations", status_code=status.HTTP_201_CREATED)
def submit_observation(
    payload: CompetitorObservationInput,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin_key),
) -> Dict[str, Any]:
    res = ingest_competitor_observations(db, [payload.model_dump()])
    return res


@app.post("/ingestion/csv")
async def upload_csv_ingestion(
    file: UploadFile = File(...),
    dataset_kind: str = Query(default="competitor", pattern="^(historical|competitor)$"),
    db: Session = Depends(get_db),
    _: str = Depends(require_admin_key),
) -> Dict[str, Any]:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted.")

    content = await file.read()
    if len(content) > 25 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds 25 MB limit.")

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        if dataset_kind == "historical":
            return ingest_historical_csv(db, tmp_path)
        df = pd.read_csv(tmp_path)
        records = df.where(pd.notna(df), None).to_dict(orient="records")
        return ingest_competitor_observations(db, records, source_code="csv_upload", source_name=file.filename)
    finally:
        tmp_path.unlink(missing_ok=True)


@app.get("/analytics/benchmark")
def analytics_benchmark(
    product_code: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if product_code:
        prod = db.scalar(select(Product).where(Product.product_code == product_code))
        if prod is None:
            raise HTTPException(status_code=404, detail=f"Product '{product_code}' not found.")
        rows = db.execute(
            select(Retailer.retailer_code, Retailer.is_own_store, PriceObservation.selling_price, PriceObservation.observation_timestamp)
            .join(Retailer, Retailer.id == PriceObservation.retailer_id)
            .where(PriceObservation.product_id == prod.id, PriceObservation.verification_status != "REJECTED")
            .order_by(PriceObservation.observation_timestamp.desc())
        ).all()
        latest: Dict[str, float] = {}
        own_price = None
        for rc, is_own, price, _ in rows:
            if rc not in latest:
                if is_own:
                    own_price = float(price)
                else:
                    latest[rc] = float(price)
        bm = compute_product_benchmark(own_price, latest)
        return {"product_code": product_code, **bm.__dict__}

    return {
        "top_price_gaps": top_products_by_price_gap(db, limit=limit),
        "competitor_coverage": competitor_coverage(db),
    }


@app.get("/analytics/trends")
def analytics_trends(
    product_code: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    window: int = Query(default=3, ge=2, le=12),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    stmt = (
        select(PriceObservation.observation_timestamp, PriceObservation.selling_price)
        .join(Product, Product.id == PriceObservation.product_id)
        .join(Category, Category.id == Product.category_id)
        .where(PriceObservation.verification_status != "REJECTED")
    )
    if product_code:
        stmt = stmt.where(Product.product_code == product_code)
    if category:
        stmt = stmt.where(Category.slug == category)

    rows = db.execute(stmt).all()
    if not rows:
        return {"series": [], "count": 0}
    df = pd.DataFrame([{"observation_date": r[0].date(), "price": float(r[1])} for r in rows])
    trends_df = compute_price_trends(df, window=window)
    trends_df["observation_date"] = trends_df["observation_date"].dt.strftime("%Y-%m-%d")
    return {"series": trends_df.where(pd.notna(trends_df), None).to_dict(orient="records"), "count": len(trends_df)}


@app.get("/analytics/volatility")
def analytics_volatility(
    product_code: str = Query(...),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    prod = db.scalar(select(Product).where(Product.product_code == product_code))
    if prod is None:
        raise HTTPException(status_code=404, detail=f"Product '{product_code}' not found.")
    prices = [
        float(r[0])
        for r in db.execute(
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
    return {"product_code": product_code, **vol.__dict__}


@app.post("/analytics/elasticity")
def analytics_elasticity(
    payload: ElasticityRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    stmt = (
        select(
            SalesObservation.unit_price,
            SalesObservation.qty,
            SalesObservation.seasonality_index,
            SalesObservation.customers,
        )
        .join(Product, Product.id == SalesObservation.product_id)
        .join(Category, Category.id == Product.category_id)
    )
    if payload.product_code:
        stmt = stmt.where(Product.product_code == payload.product_code)
    if payload.category_slug:
        stmt = stmt.where(Category.slug == payload.category_slug)

    rows = db.execute(stmt).all()
    df = pd.DataFrame(
        [
            {
                "unit_price": float(r[0]),
                "qty": int(r[1]),
                "seasonality_index": r[2],
                "customers": r[3],
            }
            for r in rows
        ]
    )
    controls = ["seasonality_index", "customers"] if payload.include_controls else []
    res = estimate_price_elasticity(df, control_cols=controls)
    return res.__dict__


@app.post("/forecast")
def run_forecast(
    payload: ForecastRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    prod = db.scalar(select(Product).where(Product.product_code == payload.product_code))
    if prod is None:
        raise HTTPException(status_code=404, detail=f"Product '{payload.product_code}' not found.")

    rows = db.execute(
        select(SalesObservation.observation_date, SalesObservation.qty, SalesObservation.unit_price)
        .where(SalesObservation.product_id == prod.id)
        .order_by(SalesObservation.observation_date.asc())
    ).all()
    df = pd.DataFrame([{"observation_date": r[0], "qty": r[1], "unit_price": float(r[2])} for r in rows])
    res = evaluate_demand_forecasts(df, test_ratio=payload.test_ratio)
    if res["sufficient_data"]:
        best_eval = res["models"][0]
        db.add(
            ForecastRun(
                product_id=prod.id,
                model_name=best_eval.model_name,
                train_size=best_eval.train_size,
                test_size=best_eval.test_size,
                mae=best_eval.mae,
                rmse=best_eval.rmse,
                mape=best_eval.mape,
                baseline_improvement=best_eval.baseline_improvement_pct,
                config_json=best_eval.config,
                predictions_json={"dates": best_eval.dates, "actuals": best_eval.actuals, "predictions": best_eval.predictions},
            )
        )
        db.commit()
    return {
        "sufficient_data": res["sufficient_data"],
        "best_model": res.get("best_model"),
        "message": res.get("message") or res.get("note"),
        "models": [m.__dict__ for m in res.get("models", [])],
    }


@app.post("/recommendations/simulate")
def simulate_and_recommend(
    payload: SimulateRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    sim = simulate_pricing_scenarios(
        current_price=payload.current_price,
        proposed_price=payload.proposed_price,
        unit_cost=payload.unit_cost,
        baseline_quantity=payload.baseline_quantity,
        elasticity=payload.elasticity,
        duration_months=payload.duration_months,
    )
    rec_dict = None
    if payload.product_code:
        bm_data = analytics_benchmark(product_code=payload.product_code, db=db)
        from marketpulse.analytics.benchmarking import BenchmarkResult

        bm = BenchmarkResult(
            own_price=bm_data["own_price"],
            competitor_count=bm_data["competitor_count"],
            comp_mean=bm_data["comp_mean"],
            comp_median=bm_data["comp_median"],
            comp_min=bm_data["comp_min"],
            comp_max=bm_data["comp_max"],
            price_spread=bm_data["price_spread"],
            own_price_gap=bm_data["own_price_gap"],
            pct_price_gap=bm_data["pct_price_gap"],
            lowest_retailer=bm_data["lowest_retailer"],
            highest_retailer=bm_data["highest_retailer"],
            retailer_rankings=bm_data["retailer_rankings"],
        )
        obs_cnt = db.scalar(
            select(func.count(PriceObservation.id))
            .join(Product, Product.id == PriceObservation.product_id)
            .where(Product.product_code == payload.product_code)
        ) or 0
        rec = generate_pricing_recommendation(
            product_code=payload.product_code,
            benchmark=bm,
            observation_count=int(obs_cnt),
            relevant_period="Latest available",
            elasticity=payload.elasticity,
        )
        rec_dict = rec.__dict__

    return {
        "assumptions": sim["assumptions"],
        "scenarios": [s.__dict__ for s in sim["scenarios"]],
        "disclaimer": sim["disclaimer"],
        "recommendation": rec_dict,
    }


@app.post("/reports/generate")
def generate_report(
    payload: ReportGenerateRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    overview = get_overview(db)
    title = payload.title or f"MarketPulse {payload.report_type.replace('_', ' ').title()} Report"
    md_lines = [
        f"# {title}",
        "",
        f"- **Total Products**: {overview['total_products']}",
        f"- **Total Retailers**: {overview['total_retailers']}",
        f"- **Verified Observations**: {overview['verified_observations']}",
        f"- **Average Price Gap (%)**: {overview['avg_price_gap_pct']}%",
        f"- **Latest Observation Date**: {overview['latest_observation_date']}",
    ]
    summary_md = "\n".join(md_lines)
    report = ResearchReport(
        report_type=payload.report_type,
        title=title,
        parameters_json=payload.model_dump(),
        summary_markdown=summary_md,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return {
        "id": report.id,
        "report_type": report.report_type,
        "title": report.title,
        "summary_markdown": report.summary_markdown,
        "created_at": report.created_at.isoformat(),
    }


@app.post("/ai/query")
def ai_query(payload: AIQueryRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    res = query_assistant(payload.question, db)
    return res.__dict__


@app.get("/data-sources")
def list_data_sources(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    sources = db.scalars(select(DataSource).order_by(DataSource.id)).all()
    runs = db.scalars(select(IngestionRun).order_by(IngestionRun.started_at.desc()).limit(20)).all()
    return [
        {
            "id": s.id,
            "source_code": s.source_code,
            "name": s.name,
            "source_type": s.source_type,
            "attribution_url": s.attribution_url,
            "recent_runs": [
                {
                    "id": r.id,
                    "status": r.status,
                    "total_rows": r.total_rows,
                    "accepted_rows": r.accepted_rows,
                    "rejected_rows": r.rejected_rows,
                    "started_at": r.started_at.isoformat(),
                }
                for r in runs
                if r.data_source_id == s.id
            ],
        }
        for s in sources
    ]


@app.get("/validation-issues")
def list_validation_issues(
    status_filter: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    stmt = select(ValidationIssue).order_by(ValidationIssue.id.desc()).limit(limit)
    if status_filter:
        stmt = stmt.where(ValidationIssue.resolution_status == status_filter)
    rows = db.scalars(stmt).all()
    return [
        {
            "id": i.id,
            "ingestion_run_id": i.ingestion_run_id,
            "row_index": i.row_index,
            "issue_type": i.issue_type,
            "severity": i.severity,
            "field_name": i.field_name,
            "message": i.message,
            "resolution_status": i.resolution_status,
            "created_at": i.created_at.isoformat(),
        }
        for i in rows
    ]


@app.post("/validation-issues/{issue_id}/resolve")
def resolve_validation_issue(
    issue_id: int,
    payload: IssueResolutionRequest,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin_key),
) -> Dict[str, Any]:
    issue = db.get(ValidationIssue, issue_id)
    if issue is None:
        raise HTTPException(status_code=404, detail="Validation issue not found.")
    issue.resolution_status = payload.resolution_status
    db.commit()
    return {"id": issue.id, "resolution_status": issue.resolution_status}


@app.get("/matches")
def list_product_matches(
    review_status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    stmt = (
        select(ProductMatch, RetailerProductListing.retailer_product_name, Product.product_code)
        .join(RetailerProductListing, RetailerProductListing.id == ProductMatch.listing_id)
        .outerjoin(Product, Product.id == ProductMatch.matched_product_id)
        .order_by(ProductMatch.id.desc())
    )
    if review_status:
        stmt = stmt.where(ProductMatch.review_status == review_status)
    rows = db.execute(stmt).all()
    return [
        {
            "id": m.id,
            "listing_name": listing_name,
            "matched_product_code": prod_code,
            "confidence": m.confidence,
            "match_method": m.match_method,
            "review_status": m.review_status,
            "reason": m.reason,
        }
        for m, listing_name, prod_code in rows
    ]


@app.post("/matches/{match_id}/review")
def review_product_match(
    match_id: int,
    payload: MatchReviewRequest,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin_key),
) -> Dict[str, Any]:
    match = db.get(ProductMatch, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Product match not found.")
    match.review_status = payload.review_status
    match.reviewed_by = payload.reviewed_by
    db.commit()
    return {"id": match.id, "review_status": match.review_status, "reviewed_by": match.reviewed_by}
