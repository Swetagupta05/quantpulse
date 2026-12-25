"""API dependencies including admin key verification."""

from fastapi import Header, HTTPException, status

from marketpulse.config import get_settings


def require_admin_key(x_api_key: str | None = Header(default=None)) -> str:
    """Protect administrative and mutating endpoints with X-API-Key."""
    expected = get_settings().api_admin_key
    if not x_api_key or x_api_key != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-API-Key for administrative operation.",
        )
    return x_api_key
