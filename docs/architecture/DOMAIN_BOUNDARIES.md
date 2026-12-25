# Domain Boundaries

QuantPulse enforces strict separation between retail and financial domains:
- **Retail Domain (`marketpulse`)**: Product price observations, competitor gaps, discounts, unit demand (`qty`), and pricing simulations.
- **Financial Domain (`quantlab`)**: Financial instruments, OHLCV bars, simple/log returns, technical indicators, portfolio weights, and trading backtests.
- **Shared Core (`shared`)**: `datasets`, `model_experiments`, `model_artifacts`, `evaluation_results`, `application_audit_logs`, and chronological evaluation metrics.

Experiments and targets are always namespaced by `domain` (`retail` vs `quant`) and are never compared across incompatible targets.
