# Security & Engineering Quality

1. **Secrets Management**: All credentials (`DATABASE_URL`, `API_ADMIN_KEY`, `OPENROUTER_API_KEY`) are loaded via environment variables (`.env`, excluded from Git via `.gitignore`). `.env.example` provides non-secret defaults.
2. **Parameterized SQL**: All analytical SQL queries in `src/marketpulse/db/queries.py` use SQLAlchemy `text()` with bound parameters (`:limit`, `:product_code`), preventing SQL injection.
3. **AI Tool Guardrails**: The AI assistant (`src/marketpulse/ai/tools.py`) is restricted to 7 allowlisted Python analytical functions. Unrestricted AI-generated SQL execution is strictly prohibited.
4. **Administrative Access Control**: Mutating endpoints (`POST /products`, `POST /observations`, `POST /ingestion/csv`, `POST /matches/{id}/review`, `POST /validation-issues/{id}/resolve`) require `X-API-Key`.
5. **Upload & CORS Restrictions**: CSV uploads are restricted to `.csv` extensions and <= 25 MB. CORS origins are explicitly configured via `CORS_ORIGINS`.
6. **Safe Error Handling**: Unhandled exceptions are logged server-side and return generic `500` JSON responses without leaking raw stack traces.
