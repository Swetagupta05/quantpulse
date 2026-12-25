"""MarketPulse AI - Primary 9-Page Analytical Dashboard (Streamlit + Plotly)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import func, select

from marketpulse.ai.assistant import query_assistant
from marketpulse.analytics.benchmarking import compute_product_benchmark
from marketpulse.analytics.elasticity import estimate_price_elasticity
from marketpulse.analytics.forecasting import evaluate_demand_forecasts
from marketpulse.analytics.recommendations import generate_pricing_recommendation
from marketpulse.analytics.simulator import simulate_pricing_scenarios
from marketpulse.analytics.trends import compute_price_trends, compute_volatility_metrics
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
from marketpulse.db.queries import (
    category_wise_pricing,
    competitor_coverage,
    top_products_by_price_gap,
)
from marketpulse.db.session import SessionLocal
from pdf_export import generate_pdf_bytes
from quantlab_workspace import render_quantlab_workspace
from research_lab_workspace import render_research_lab_workspace

st.set_page_config(
    page_title="QuantPulse | Quantitative Research & Market Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    .metric-card { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 0.75rem 1rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

PAGES = [
    "1. Executive Overview",
    "2. Competitive Benchmarking",
    "3. Product Intelligence",
    "4. Category Intelligence",
    "5. Historical Trends",
    "6. Demand Analytics",
    "7. Pricing Simulator",
    "8. Research Reports",
    "9. Data Quality & Sources",
]

st.sidebar.title("QuantPulse Platform")
st.sidebar.caption("Unified Quantitative Research & Market Intelligence")
workspace = st.sidebar.selectbox(
    "Workspace",
    ["Workspace 1 — MarketPulse (Retail)", "Workspace 2 — QuantLab (Finance)", "Workspace 3 — Research Laboratory"],
)

with st.sidebar.expander("AI Research Assistant", expanded=False):
    ai_q = st.text_input("Ask an evidence-backed question", placeholder="e.g. What is the benchmark for bed1? or SPY returns")
    if st.button("Ask AI", key="sidebar_ai_btn") and ai_q.strip():
        with SessionLocal() as db:
            ans = query_assistant(ai_q.strip(), db)
        st.markdown(ans.answer)
        st.caption(f"Tool: `{ans.tool_used}` | Provider: `{ans.provider}`")

if workspace == "Workspace 2 — QuantLab (Finance)":
    render_quantlab_workspace(SessionLocal)
    st.stop()
elif workspace == "Workspace 3 — Research Laboratory":
    render_research_lab_workspace(SessionLocal)
    st.stop()

selected_page = st.sidebar.radio("MarketPulse Navigation", PAGES)


@st.cache_data(ttl=60)
def load_products_df() -> pd.DataFrame:
    with SessionLocal() as db:
        rows = db.execute(
            select(
                Product.id,
                Product.product_code,
                Product.title,
                Category.slug.label("category"),
                Brand.name.label("brand"),
                Product.weight_g,
                Product.volume_cm3,
                Product.avg_score,
            )
            .join(Category, Category.id == Product.category_id)
            .outerjoin(Brand, Brand.id == Product.brand_id)
            .order_by(Product.product_code)
        ).all()
    return pd.DataFrame(rows, columns=["id", "product_code", "title", "category", "brand", "weight_g", "volume_cm3", "avg_score"])


@st.cache_data(ttl=60)
def load_price_obs_df() -> pd.DataFrame:
    with SessionLocal() as db:
        rows = db.execute(
            select(
                PriceObservation.id,
                Product.product_code,
                Category.slug.label("category"),
                Retailer.retailer_code,
                Retailer.name.label("retailer_name"),
                Retailer.is_own_store,
                PriceObservation.listed_price,
                PriceObservation.selling_price,
                PriceObservation.currency,
                PriceObservation.shipping_cost,
                PriceObservation.product_url,
                PriceObservation.observation_timestamp,
                PriceObservation.source_type,
                PriceObservation.verification_status,
                PriceObservation.matching_confidence,
            )
            .join(Product, Product.id == PriceObservation.product_id)
            .join(Category, Category.id == Product.category_id)
            .join(Retailer, Retailer.id == PriceObservation.retailer_id)
        ).all()
    df = pd.DataFrame(
        rows,
        columns=[
            "id", "product_code", "category", "retailer_code", "retailer_name",
            "is_own_store", "listed_price", "selling_price", "currency",
            "shipping_cost", "product_url", "observation_timestamp",
            "source_type", "verification_status", "matching_confidence",
        ],
    )
    if not df.empty:
        df["selling_price"] = df["selling_price"].astype(float)
        df["observation_timestamp"] = pd.to_datetime(df["observation_timestamp"])
    return df


products_df = load_products_df()
obs_df = load_price_obs_df()

if products_df.empty or obs_df.empty:
    st.warning("No market observations found in the database yet. Run ingestion to populate PostgreSQL.")
    st.stop()


# ==============================================================================
# PAGE 1: EXECUTIVE OVERVIEW
# ==============================================================================
if selected_page == "1. Executive Overview":
    st.title("Executive Overview")
    st.caption("All metrics are computed directly from verified PostgreSQL records.")

    with SessionLocal() as db:
        gaps = pd.DataFrame(top_products_by_price_gap(db, limit=200))
        cat_summary = pd.DataFrame(category_wise_pricing(db))

    verified_cnt = int((obs_df["verification_status"] == "VERIFIED").sum())
    latest_dt = obs_df["observation_timestamp"].max().strftime("%Y-%m-%d")
    avg_gap_pct = round(float(gaps["pct_price_gap"].astype(float).mean()), 2) if not gaps.empty else 0.0
    above_cnt = int((gaps["pct_price_gap"].astype(float) > 0).sum()) if not gaps.empty else 0
    below_cnt = int((gaps["pct_price_gap"].astype(float) < 0).sum()) if not gaps.empty else 0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Products", len(products_df))
    c2.metric("Total Retailers", obs_df["retailer_code"].nunique())
    c3.metric("Verified Observations", f"{verified_cnt:,}")
    c4.metric("Latest Observation Date", latest_dt)

    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Average Price Gap", f"{avg_gap_pct:+.2f}%")
    c6.metric("Products Above Benchmark", above_cnt)
    c7.metric("Products Below Benchmark", below_cnt)
    c8.metric("Categories Covered", products_df["category"].nunique())

    col_a, col_b = st.columns(2)
    with col_a:
        ret_avg = obs_df.groupby("retailer_name", as_index=False)["selling_price"].mean().sort_values("selling_price")
        fig_ret = px.bar(ret_avg, x="retailer_name", y="selling_price", title="Average Price by Retailer", color="retailer_name")
        fig_ret.update_layout(showlegend=False, xaxis_title="", yaxis_title="Average Selling Price")
        st.plotly_chart(fig_ret, use_container_width=True)

    with col_b:
        if not cat_summary.empty:
            fig_cat = px.bar(
                cat_summary,
                x="category",
                y="product_count",
                title="Category Distribution (Products)",
                color="avg_price",
                color_continuous_scale="Blues",
            )
            fig_cat.update_layout(xaxis_title="", yaxis_title="Product Count")
            st.plotly_chart(fig_cat, use_container_width=True)

    trend_df = compute_price_trends(
        obs_df.rename(columns={"observation_timestamp": "observation_date", "selling_price": "price"})
    )
    fig_trend = px.line(trend_df, x="observation_date", y=["avg_price", "moving_avg"], title="Historical Market Price Trend")
    st.plotly_chart(fig_trend, use_container_width=True)

    if not gaps.empty:
        st.subheader("Top Pricing Opportunities (Largest Benchmark Gaps)")
        st.dataframe(gaps.head(15), use_container_width=True)


# ==============================================================================
# PAGE 2: COMPETITIVE BENCHMARKING
# ==============================================================================
elif selected_page == "2. Competitive Benchmarking":
    st.title("Competitive Benchmarking")
    f1, f2, f3 = st.columns(3)
    cat_filter = f1.selectbox("Category", ["All"] + sorted(products_df["category"].unique().tolist()))
    filtered_prods = products_df if cat_filter == "All" else products_df[products_df["category"] == cat_filter]
    prod_code = f2.selectbox("Product", filtered_prods["product_code"].tolist())
    ret_filter = f3.multiselect("Retailers", sorted(obs_df["retailer_code"].unique().tolist()), default=sorted(obs_df["retailer_code"].unique().tolist()))

    sub = obs_df[(obs_df["product_code"] == prod_code) & (obs_df["retailer_code"].isin(ret_filter))]
    latest_sub = sub.sort_values("observation_timestamp").groupby("retailer_code", as_index=False).last()

    own_rows = latest_sub[latest_sub["is_own_store"]]
    own_price = float(own_rows["selling_price"].iloc[0]) if not own_rows.empty else None
    comp_map = {
        row["retailer_code"]: float(row["selling_price"])
        for _, row in latest_sub[~latest_sub["is_own_store"]].iterrows()
    }
    bm = compute_product_benchmark(own_price, comp_map)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Own Price", f"{bm.own_price:.2f}" if bm.own_price else "N/A")
    k2.metric("Competitor Mean", f"{bm.comp_mean:.2f}" if bm.comp_mean else "N/A")
    k3.metric("Price Spread", f"{bm.price_spread:.2f}" if bm.price_spread is not None else "N/A")
    k4.metric("Lowest-Price Retailer", bm.lowest_retailer or "N/A")

    fig_bm = px.bar(latest_sub, x="retailer_name", y="selling_price", color="is_own_store", title=f"Latest Price Comparison: {prod_code}")
    st.plotly_chart(fig_bm, use_container_width=True)
    st.dataframe(pd.DataFrame(bm.retailer_rankings), use_container_width=True)


# ==============================================================================
# PAGE 3: PRODUCT INTELLIGENCE
# ==============================================================================
elif selected_page == "3. Product Intelligence":
    st.title("Product Intelligence")
    prod_code = st.selectbox("Select Product", products_df["product_code"].tolist())
    p_info = products_df[products_df["product_code"] == prod_code].iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Category", p_info["category"])
    c2.metric("Brand", p_info["brand"] or "Unbranded / Historical")
    c3.metric("Weight (g)", int(p_info["weight_g"]) if pd.notna(p_info["weight_g"]) else "N/A")
    c4.metric("Avg Review Score", f"{p_info['avg_score']:.2f}" if pd.notna(p_info["avg_score"]) else "N/A")

    p_obs = obs_df[obs_df["product_code"] == prod_code].sort_values("observation_timestamp", ascending=False)
    st.subheader("Retailer Listings & Observations")
    st.dataframe(
        p_obs[["retailer_name", "selling_price", "currency", "observation_timestamp", "matching_confidence", "verification_status", "product_url"]],
        use_container_width=True,
    )


# ==============================================================================
# PAGE 4: CATEGORY INTELLIGENCE
# ==============================================================================
elif selected_page == "4. Category Intelligence":
    st.title("Category Intelligence")
    with SessionLocal() as db:
        cat_df = pd.DataFrame(category_wise_pricing(db))
    st.dataframe(cat_df, use_container_width=True)

    sel_cat = st.selectbox("Inspect Category Distribution", sorted(obs_df["category"].unique().tolist()))
    c_obs = obs_df[obs_df["category"] == sel_cat]
    fig_box = px.box(c_obs, x="retailer_name", y="selling_price", title=f"Price Distribution by Retailer in {sel_cat}")
    st.plotly_chart(fig_box, use_container_width=True)


# ==============================================================================
# PAGE 5: HISTORICAL TRENDS
# ==============================================================================
elif selected_page == "5. Historical Trends":
    st.title("Historical Trends & Volatility")
    prod_code = st.selectbox("Product", products_df["product_code"].tolist())
    sub = obs_df[(obs_df["product_code"] == prod_code) & (obs_df["is_own_store"])].sort_values("observation_timestamp")

    vol = compute_volatility_metrics(sub["selling_price"].tolist())
    v1, v2, v3, v4 = st.columns(4)
    v1.metric("Observations", vol.observation_count)
    v2.metric("Mean Price", f"{vol.mean_price:.2f}" if vol.mean_price else "N/A")
    v3.metric("Std Dev", f"{vol.std_dev:.4f}" if vol.std_dev else "N/A")
    v4.metric("Coeff. of Variation", f"{vol.coeff_variation_pct:.2f}%" if vol.coeff_variation_pct else "N/A")

    if not sub.empty:
        t_df = compute_price_trends(sub.rename(columns={"observation_timestamp": "observation_date", "selling_price": "price"}))
        fig = px.line(t_df, x="observation_date", y=["avg_price", "moving_avg"], title=f"Price History & 3-Period Moving Average ({prod_code})")
        st.plotly_chart(fig, use_container_width=True)


# ==============================================================================
# PAGE 6: DEMAND ANALYTICS
# ==============================================================================
elif selected_page == "6. Demand Analytics":
    st.title("Demand Analytics, Elasticity & Forecasting")
    prod_code = st.selectbox("Select Product", products_df["product_code"].tolist())

    with SessionLocal() as db:
        prod = db.scalar(select(Product).where(Product.product_code == prod_code))
        sales_rows = db.execute(
            select(SalesObservation.observation_date, SalesObservation.qty, SalesObservation.unit_price, SalesObservation.seasonality_index, SalesObservation.customers)
            .where(SalesObservation.product_id == prod.id)
            .order_by(SalesObservation.observation_date.asc())
        ).all()

    s_df = pd.DataFrame(sales_rows, columns=["observation_date", "qty", "unit_price", "seasonality_index", "customers"])
    if s_df.empty:
        st.info("No historical sales observations for this product.")
    else:
        s_df["unit_price"] = s_df["unit_price"].astype(float)
        col1, col2 = st.columns(2)
        with col1:
            fig_sc = px.scatter(s_df, x="unit_price", y="qty", trendline="ols", title="Price vs Quantity Observed")
            st.plotly_chart(fig_sc, use_container_width=True)
        with col2:
            el = estimate_price_elasticity(s_df, control_cols=["seasonality_index", "customers"])
            st.subheader("Log-Log Price Elasticity")
            st.metric("Estimated Elasticity", f"{el.elasticity}" if el.elasticity is not None else "Insufficient Data")
            st.write(el.interpretation)
            st.caption(f"R² = {el.r_squared} | p-value = {el.p_value} | n = {el.n_obs} | Controls: {el.controls_used}")
            st.warning(el.limitations)

        st.subheader("Chronological Demand Forecast Evaluation")
        fc = evaluate_demand_forecasts(s_df)
        if not fc["sufficient_data"]:
            st.warning(fc["message"])
        else:
            st.success(f"Best Model on Holdout Split: {fc['best_model']}")
            fc_table = pd.DataFrame(
                [
                    {
                        "Model": m.model_name,
                        "Train": m.train_size,
                        "Test": m.test_size,
                        "MAE": m.mae,
                        "RMSE": m.rmse,
                        "MAPE (%)": m.mape,
                        "Baseline Improvement (%)": m.baseline_improvement_pct,
                    }
                    for m in fc["models"]
                ]
            )
            st.dataframe(fc_table, use_container_width=True)


# ==============================================================================
# PAGE 7: PRICING SIMULATOR
# ==============================================================================
elif selected_page == "7. Pricing Simulator":
    st.title("Interactive Pricing Scenario Simulator")
    st.info("Model-based scenario estimates are clearly separated from observed market prices.")

    prod_code = st.selectbox("Product", products_df["product_code"].tolist())
    with SessionLocal() as db:
        prod = db.scalar(select(Product).where(Product.product_code == prod_code))
        latest_sale = db.scalar(
            select(SalesObservation).where(SalesObservation.product_id == prod.id).order_by(SalesObservation.observation_date.desc())
        )
        avg_q = db.scalar(select(func.avg(SalesObservation.qty)).where(SalesObservation.product_id == prod.id))

    default_price = float(latest_sale.unit_price) if latest_sale else 50.0
    default_qty = float(avg_q) if avg_q else 10.0

    c1, c2, c3, c4, c5 = st.columns(5)
    cur_p = c1.number_input("Current Price", min_value=0.01, value=default_price)
    prop_p = c2.number_input("Proposed Price", min_value=0.01, value=round(default_price * 0.95, 2))
    unit_c = c3.number_input("Unit Cost", min_value=0.0, value=round(default_price * 0.6, 2))
    base_q = c4.number_input("Baseline Monthly Qty", min_value=0.0, value=round(default_qty, 1))
    elast = c5.slider("Price Elasticity Assumption", min_value=-4.0, max_value=-0.1, value=-1.2, step=0.1)

    sim = simulate_pricing_scenarios(cur_p, prop_p, unit_c, base_q, elasticity=elast)
    sim_df = pd.DataFrame([s.__dict__ for s in sim["scenarios"]])
    st.dataframe(sim_df, use_container_width=True)

    fig_sim = go.Figure(
        data=[
            go.Bar(name="Revenue", x=sim_df["scenario_name"], y=sim_df["revenue"]),
            go.Bar(name="Gross Profit", x=sim_df["scenario_name"], y=sim_df["gross_profit"]),
        ]
    )
    fig_sim.update_layout(barmode="group", title="Scenario Revenue vs Gross Profit")
    st.plotly_chart(fig_sim, use_container_width=True)


# ==============================================================================
# PAGE 8: RESEARCH REPORTS
# ==============================================================================
elif selected_page == "8. Research Reports":
    st.title("Research Reports & Exports")
    report_type = st.selectbox(
        "Report Type",
        ["Market Overview", "Product Comparison", "Category Report", "Trend Report"],
    )
    with SessionLocal() as db:
        gaps_df = pd.DataFrame(top_products_by_price_gap(db, limit=52))
        cat_df = pd.DataFrame(category_wise_pricing(db))

    if report_type == "Category Report":
        export_df = cat_df
    else:
        export_df = gaps_df

    st.dataframe(export_df, use_container_width=True)

    csv_bytes = export_df.to_csv(index=False).encode("utf-8")
    st.download_button("Download CSV Report", data=csv_bytes, file_name=f"marketpulse_{report_type.lower().replace(' ', '_')}.csv", mime="text/csv")

    lines = [
        f"Generated from PostgreSQL verified records.",
        f"Total Products: {len(products_df)} | Total Observations: {len(obs_df)}",
        "",
    ] + [str(row) for row in export_df.head(20).to_dict(orient="records")]
    pdf_bytes = generate_pdf_bytes(f"MarketPulse AI - {report_type}", lines)
    st.download_button("Download PDF Summary", data=pdf_bytes, file_name=f"marketpulse_{report_type.lower().replace(' ', '_')}.pdf", mime="application/pdf")


# ==============================================================================
# PAGE 9: DATA QUALITY & SOURCES
# ==============================================================================
elif selected_page == "9. Data Quality & Sources":
    st.title("Data Quality, Sources & Ingestion History")
    with SessionLocal() as db:
        sources = db.scalars(select(DataSource)).all()
        runs = db.scalars(select(IngestionRun).order_by(IngestionRun.started_at.desc())).all()
        issues = db.scalars(select(ValidationIssue).order_by(ValidationIssue.id.desc()).limit(200)).all()
        cov_df = pd.DataFrame(competitor_coverage(db))

    st.subheader("Competitor Coverage")
    st.dataframe(cov_df, use_container_width=True)

    st.subheader("Ingestion Runs")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "run_id": r.id,
                    "status": r.status,
                    "total_rows": r.total_rows,
                    "accepted": r.accepted_rows,
                    "rejected": r.rejected_rows,
                    "duplicates": r.duplicate_rows,
                    "started_at": r.started_at,
                }
                for r in runs
            ]
        ),
        use_container_width=True,
    )

    st.subheader("Validation Issues & Anomaly Flags")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "id": i.id,
                    "issue_type": i.issue_type,
                    "severity": i.severity,
                    "field": i.field_name,
                    "message": i.message,
                    "status": i.resolution_status,
                }
                for i in issues
            ]
        ),
        use_container_width=True,
    )
