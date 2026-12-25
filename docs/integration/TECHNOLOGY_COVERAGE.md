# Technology Coverage Matrix

| Technology | Role in QuantPulse | Concrete Implementation |
| :--- | :--- | :--- |
| **Python 3.14** | Core language | Type-annotated modular packages (`marketpulse`, `quantlab`, `shared`) |
| **NumPy** | Vectorized numerical computing | Log returns, covariance/correlation, Sharpe/Sortino, price gaps |
| **Pandas** | Time-series & tabular engineering | Rolling/expanding windows, OHLCV resampling, chronological splits |
| **PostgreSQL / SQL** | Normalized relational persistence | 25+ tables across shared/retail/quant, CTEs, window functions |
| **SQLAlchemy / Alembic** | ORM & schema migrations | Pooled sessions, domain models, versioned migrations |
| **Scikit-learn** | Classical ML & preprocessing | Linear, Ridge, Lasso, Random Forest, Gradient Boosting |
| **Statsmodels** | Econometrics & time-series | OLS elasticity, residual diagnostics, Exponential Smoothing, ARIMA |
| **XGBoost** | Tabular gradient boosting | Financial return/direction & retail demand experiments |
| **PyTorch** | Deep learning sequence modeling | `Dataset`, `DataLoader`, LSTM, early stopping, checkpointing, baseline comparison |
| **FastAPI / Streamlit / React** | Serving & UI | Versioned REST API, 3-workspace Streamlit app, React management console |
