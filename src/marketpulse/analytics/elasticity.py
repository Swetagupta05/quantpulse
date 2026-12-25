"""Log-log price elasticity estimation with observational limitations."""

from dataclasses import dataclass
from typing import List, Optional

import numpy as np
import pandas as pd
import statsmodels.api as sm


@dataclass
class ElasticityResult:
    elasticity: Optional[float]
    intercept: Optional[float]
    p_value: Optional[float]
    r_squared: Optional[float]
    n_obs: int
    controls_used: List[str]
    sufficient_data: bool
    interpretation: str
    limitations: str


def estimate_price_elasticity(
    df: pd.DataFrame,
    price_col: str = "unit_price",
    qty_col: str = "qty",
    control_cols: Optional[List[str]] = None,
    min_observations: int = 8,
) -> ElasticityResult:
    """
    Estimate price elasticity of demand via log-log OLS:
        log(quantity) = intercept + elasticity * log(price) + controls + error
    """
    if df.empty or price_col not in df.columns or qty_col not in df.columns:
        return ElasticityResult(
            elasticity=None,
            intercept=None,
            p_value=None,
            r_squared=None,
            n_obs=0,
            controls_used=[],
            sufficient_data=False,
            interpretation="Insufficient data columns for elasticity estimation.",
            limitations="Requires positive price and quantity observations.",
        )

    work = df[[price_col, qty_col]].copy()
    used_controls: List[str] = []
    if control_cols:
        for col in control_cols:
            if col in df.columns and df[col].notna().sum() >= min_observations:
                work[col] = pd.to_numeric(df[col], errors="coerce")
                used_controls.append(col)

    work[price_col] = pd.to_numeric(work[price_col], errors="coerce")
    work[qty_col] = pd.to_numeric(work[qty_col], errors="coerce")
    work = work.dropna()
    work = work[(work[price_col] > 0) & (work[qty_col] > 0)]

    n_obs = len(work)
    if n_obs < min_observations or work[price_col].nunique() < 2:
        return ElasticityResult(
            elasticity=None,
            intercept=None,
            p_value=None,
            r_squared=None,
            n_obs=n_obs,
            controls_used=[],
            sufficient_data=False,
            interpretation=(
                f"Insufficient variation or observations (n={n_obs}, need >= {min_observations} "
                "with >= 2 distinct price points)."
            ),
            limitations="Observational elasticity cannot be reliably estimated without price variation.",
        )

    y = np.log(work[qty_col].astype(float))
    X_data = pd.DataFrame({"log_price": np.log(work[price_col].astype(float))}, index=work.index)

    # Add controls only if degrees of freedom remain healthy
    final_controls: List[str] = []
    for col in used_controls:
        if work[col].nunique() > 1 and (n_obs - len(final_controls) - 3) >= 3:
            X_data[col] = work[col].astype(float)
            final_controls.append(col)

    X = sm.add_constant(X_data, has_constant="add")
    model = sm.OLS(y, X).fit()

    elast = float(model.params["log_price"])
    pval = float(model.pvalues["log_price"])
    intercept = float(model.params["const"])
    r2 = float(model.rsquared)

    if elast < -1.0:
        interp = f"Elastic demand ({elast:.2f}): a 1% price increase is associated with a {abs(elast):.2f}% decrease in quantity."
    elif -1.0 <= elast < 0:
        interp = f"Inelastic demand ({elast:.2f}): quantity is relatively insensitive to price changes."
    else:
        interp = f"Positive/atypical price-quantity slope ({elast:.2f}): likely reflects confounding (e.g. seasonality or stockouts), not a causal demand curve."

    limitations = (
        "Estimated from observational monthly data via log-log OLS; subject to endogeneity, "
        "unobserved promotions, stockouts, and omitted variable bias. Do not interpret as a pure causal effect."
    )

    return ElasticityResult(
        elasticity=round(elast, 4),
        intercept=round(intercept, 4),
        p_value=round(pval, 4),
        r_squared=round(r2, 4),
        n_obs=n_obs,
        controls_used=final_controls,
        sufficient_data=True,
        interpretation=interp,
        limitations=limitations,
    )
