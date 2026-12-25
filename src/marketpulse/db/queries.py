"""Analytical SQL queries using CTEs, joins, aggregations, and window functions."""

from typing import Any, Dict, List

from sqlalchemy import text
from sqlalchemy.orm import Session


def fetch_all_dicts(db: Session, sql: str, params: Dict[str, Any] | None = None) -> List[Dict[str, Any]]:
    """Execute parameterized SQL safely and return list of dicts."""
    result = db.execute(text(sql), params or {})
    keys = list(result.keys())
    return [dict(zip(keys, row)) for row in result.fetchall()]


def avg_price_by_product_and_retailer(db: Session) -> List[Dict[str, Any]]:
    """1. Average price by product and retailer."""
    sql = """
    SELECT
        p.product_code,
        c.slug AS category,
        r.retailer_code,
        r.name AS retailer_name,
        r.is_own_store,
        COUNT(po.id) AS observation_count,
        ROUND(CAST(AVG(po.selling_price) AS NUMERIC), 2) AS avg_selling_price,
        ROUND(CAST(MIN(po.selling_price) AS NUMERIC), 2) AS min_selling_price,
        ROUND(CAST(MAX(po.selling_price) AS NUMERIC), 2) AS max_selling_price
    FROM price_observations po
    JOIN products p ON p.id = po.product_id
    JOIN categories c ON c.id = p.category_id
    JOIN retailers r ON r.id = po.retailer_id
    WHERE po.verification_status != 'REJECTED'
    GROUP BY p.product_code, c.slug, r.retailer_code, r.name, r.is_own_store
    ORDER BY p.product_code, avg_selling_price ASC
    """
    return fetch_all_dicts(db, sql)


def lowest_priced_retailer_by_product(db: Session) -> List[Dict[str, Any]]:
    """2. Lowest-priced retailer by matched product using latest observation per retailer."""
    sql = """
    WITH latest_obs AS (
        SELECT
            po.product_id,
            po.retailer_id,
            po.selling_price,
            po.observation_timestamp,
            ROW_NUMBER() OVER (
                PARTITION BY po.product_id, po.retailer_id
                ORDER BY po.observation_timestamp DESC
            ) AS rn
        FROM price_observations po
        WHERE po.verification_status != 'REJECTED'
    ),
    ranked AS (
        SELECT
            p.product_code,
            r.retailer_code,
            r.name AS retailer_name,
            lo.selling_price,
            RANK() OVER (
                PARTITION BY lo.product_id
                ORDER BY lo.selling_price ASC
            ) AS price_rank
        FROM latest_obs lo
        JOIN products p ON p.id = lo.product_id
        JOIN retailers r ON r.id = lo.retailer_id
        WHERE lo.rn = 1
    )
    SELECT product_code, retailer_code, retailer_name, ROUND(CAST(selling_price AS NUMERIC), 2) AS lowest_price
    FROM ranked
    WHERE price_rank = 1
    ORDER BY product_code
    """
    return fetch_all_dicts(db, sql)


def highest_priced_retailer_by_product(db: Session) -> List[Dict[str, Any]]:
    """3. Highest-priced retailer by matched product using latest observation per retailer."""
    sql = """
    WITH latest_obs AS (
        SELECT
            po.product_id,
            po.retailer_id,
            po.selling_price,
            ROW_NUMBER() OVER (
                PARTITION BY po.product_id, po.retailer_id
                ORDER BY po.observation_timestamp DESC
            ) AS rn
        FROM price_observations po
        WHERE po.verification_status != 'REJECTED'
    ),
    ranked AS (
        SELECT
            p.product_code,
            r.retailer_code,
            r.name AS retailer_name,
            lo.selling_price,
            RANK() OVER (
                PARTITION BY lo.product_id
                ORDER BY lo.selling_price DESC
            ) AS price_rank
        FROM latest_obs lo
        JOIN products p ON p.id = lo.product_id
        JOIN retailers r ON r.id = lo.retailer_id
        WHERE lo.rn = 1
    )
    SELECT product_code, retailer_code, retailer_name, ROUND(CAST(selling_price AS NUMERIC), 2) AS highest_price
    FROM ranked
    WHERE price_rank = 1
    ORDER BY product_code
    """
    return fetch_all_dicts(db, sql)


def monthly_price_changes(db: Session, product_code: str | None = None) -> List[Dict[str, Any]]:
    """4. Monthly price changes using LAG window function."""
    sql = """
    WITH monthly AS (
        SELECT
            p.product_code,
            r.retailer_code,
            DATE_TRUNC('month', po.observation_timestamp)::date AS obs_month,
            AVG(po.selling_price) AS avg_price
        FROM price_observations po
        JOIN products p ON p.id = po.product_id
        JOIN retailers r ON r.id = po.retailer_id
        WHERE po.verification_status != 'REJECTED'
          AND (:product_code IS NULL OR p.product_code = :product_code)
        GROUP BY p.product_code, r.retailer_code, DATE_TRUNC('month', po.observation_timestamp)
    )
    SELECT
        product_code,
        retailer_code,
        obs_month,
        ROUND(avg_price::numeric, 2) AS avg_price,
        ROUND(LAG(avg_price) OVER (PARTITION BY product_code, retailer_code ORDER BY obs_month)::numeric, 2) AS prev_month_price,
        ROUND(
            ((avg_price - LAG(avg_price) OVER (PARTITION BY product_code, retailer_code ORDER BY obs_month))
            / NULLIF(LAG(avg_price) OVER (PARTITION BY product_code, retailer_code ORDER BY obs_month), 0) * 100)::numeric,
            2
        ) AS mom_pct_change
    FROM monthly
    ORDER BY product_code, retailer_code, obs_month
    """
    return fetch_all_dicts(db, sql, {"product_code": product_code})


def top_products_by_price_gap(db: Session, limit: int = 20) -> List[Dict[str, Any]]:
    """5. Top products by absolute and percentage price gap vs competitor mean."""
    sql = """
    WITH latest_obs AS (
        SELECT
            po.product_id,
            r.is_own_store,
            po.selling_price,
            ROW_NUMBER() OVER (
                PARTITION BY po.product_id, po.retailer_id
                ORDER BY po.observation_timestamp DESC
            ) AS rn
        FROM price_observations po
        JOIN retailers r ON r.id = po.retailer_id
        WHERE po.verification_status != 'REJECTED'
    ),
    agg AS (
        SELECT
            p.product_code,
            c.slug AS category,
            MAX(CASE WHEN lo.is_own_store THEN lo.selling_price END) AS own_price,
            AVG(CASE WHEN NOT lo.is_own_store THEN lo.selling_price END) AS comp_mean_price,
            MIN(CASE WHEN NOT lo.is_own_store THEN lo.selling_price END) AS comp_min_price,
            MAX(CASE WHEN NOT lo.is_own_store THEN lo.selling_price END) AS comp_max_price
        FROM latest_obs lo
        JOIN products p ON p.id = lo.product_id
        JOIN categories c ON c.id = p.category_id
        WHERE lo.rn = 1
        GROUP BY p.product_code, c.slug
    )
    SELECT
        product_code,
        category,
        ROUND(CAST(own_price AS NUMERIC), 2) AS own_price,
        ROUND(CAST(comp_mean_price AS NUMERIC), 2) AS comp_mean_price,
        ROUND(CAST((own_price - comp_mean_price) AS NUMERIC), 2) AS price_gap,
        ROUND(CAST(((own_price - comp_mean_price) / NULLIF(comp_mean_price, 0) * 100) AS NUMERIC), 2) AS pct_price_gap
    FROM agg
    WHERE own_price IS NOT NULL AND comp_mean_price IS NOT NULL
    ORDER BY ABS(own_price - comp_mean_price) DESC
    LIMIT :limit
    """
    return fetch_all_dicts(db, sql, {"limit": limit})


def category_wise_pricing(db: Session) -> List[Dict[str, Any]]:
    """6. Category-wise pricing summary."""
    is_pg = db.bind is not None and db.bind.dialect.name == "postgresql"
    std_expr = "ROUND(CAST(STDDEV_POP(po.selling_price) AS NUMERIC), 2)" if is_pg else "NULL"
    sql = f"""
    SELECT
        c.slug AS category,
        COUNT(DISTINCT p.id) AS product_count,
        COUNT(po.id) AS observation_count,
        ROUND(CAST(AVG(po.selling_price) AS NUMERIC), 2) AS avg_price,
        ROUND(CAST(MIN(po.selling_price) AS NUMERIC), 2) AS min_price,
        ROUND(CAST(MAX(po.selling_price) AS NUMERIC), 2) AS max_price,
        {std_expr} AS price_stddev
    FROM price_observations po
    JOIN products p ON p.id = po.product_id
    JOIN categories c ON c.id = p.category_id
    WHERE po.verification_status != 'REJECTED'
    GROUP BY c.slug
    ORDER BY avg_price DESC
    """
    return fetch_all_dicts(db, sql)


def retailer_price_volatility(db: Session) -> List[Dict[str, Any]]:
    """7. Retailer price volatility."""
    is_pg = db.bind is not None and db.bind.dialect.name == "postgresql"
    if is_pg:
        std_expr = "ROUND(CAST(STDDEV_POP(po.selling_price) AS NUMERIC), 2)"
        cv_expr = "ROUND(CAST((STDDEV_POP(po.selling_price) / NULLIF(AVG(po.selling_price), 0) * 100) AS NUMERIC), 2)"
    else:
        std_expr = "NULL"
        cv_expr = "NULL"
    sql = f"""
    SELECT
        r.retailer_code,
        r.name AS retailer_name,
        COUNT(po.id) AS observation_count,
        ROUND(CAST(AVG(po.selling_price) AS NUMERIC), 2) AS mean_price,
        {std_expr} AS price_stddev,
        {cv_expr} AS coeff_variation_pct
    FROM price_observations po
    JOIN retailers r ON r.id = po.retailer_id
    WHERE po.verification_status != 'REJECTED'
    GROUP BY r.retailer_code, r.name
    HAVING COUNT(po.id) >= 2
    ORDER BY mean_price DESC
    """
    return fetch_all_dicts(db, sql)


def discount_patterns(db: Session) -> List[Dict[str, Any]]:
    """8. Discount patterns where reliable listed_price exists."""
    sql = """
    SELECT
        r.retailer_code,
        c.slug AS category,
        COUNT(po.id) AS discounted_obs_count,
        ROUND(CAST(AVG(((po.listed_price - po.selling_price) / po.listed_price) * 100) AS NUMERIC), 2) AS avg_discount_pct,
        ROUND(CAST(MAX(((po.listed_price - po.selling_price) / po.listed_price) * 100) AS NUMERIC), 2) AS max_discount_pct
    FROM price_observations po
    JOIN products p ON p.id = po.product_id
    JOIN categories c ON c.id = p.category_id
    JOIN retailers r ON r.id = po.retailer_id
    WHERE po.verification_status != 'REJECTED'
      AND po.listed_price IS NOT NULL
      AND po.listed_price > 0
      AND po.listed_price >= po.selling_price
    GROUP BY r.retailer_code, c.slug
    ORDER BY avg_discount_pct DESC
    """
    return fetch_all_dicts(db, sql)


def product_observation_counts(db: Session) -> List[Dict[str, Any]]:
    """9. Product-level observation counts."""
    sql = """
    SELECT
        p.product_code,
        c.slug AS category,
        COUNT(po.id) AS price_observation_count,
        COUNT(DISTINCT po.retailer_id) AS retailer_count,
        MIN(po.observation_timestamp) AS first_observed,
        MAX(po.observation_timestamp) AS last_observed
    FROM products p
    JOIN categories c ON c.id = p.category_id
    LEFT JOIN price_observations po ON po.product_id = p.id AND po.verification_status != 'REJECTED'
    GROUP BY p.product_code, c.slug
    ORDER BY price_observation_count DESC, p.product_code
    """
    return fetch_all_dicts(db, sql)


def competitor_coverage(db: Session) -> List[Dict[str, Any]]:
    """10. Competitor coverage by retailer."""
    sql = """
    WITH total_products AS (
        SELECT COUNT(*) AS total_cnt FROM products
    )
    SELECT
        r.retailer_code,
        r.name AS retailer_name,
        r.is_own_store,
        COUNT(DISTINCT po.product_id) AS covered_products,
        tp.total_cnt AS total_products,
        ROUND((CAST(COUNT(DISTINCT po.product_id) AS NUMERIC) / NULLIF(tp.total_cnt, 0) * 100), 2) AS coverage_pct
    FROM retailers r
    CROSS JOIN total_products tp
    LEFT JOIN price_observations po ON po.retailer_id = r.id AND po.verification_status != 'REJECTED'
    GROUP BY r.retailer_code, r.name, r.is_own_store, tp.total_cnt
    ORDER BY coverage_pct DESC
    """
    return fetch_all_dicts(db, sql)
