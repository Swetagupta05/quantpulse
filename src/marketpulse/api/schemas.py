"""Pydantic request and response schemas for FastAPI."""

from decimal import Decimal
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class ProductCreateRequest(BaseModel):
    product_code: str = Field(..., min_length=1, max_length=128)
    title: str = Field(..., min_length=1, max_length=512)
    category_slug: str = Field(..., min_length=1, max_length=128)
    brand_name: Optional[str] = Field(default=None, max_length=128)
    model_number: Optional[str] = Field(default=None, max_length=128)
    sku: Optional[str] = Field(default=None, max_length=128)
    unit_cost: Optional[Decimal] = Field(default=None, ge=0)


class ProductResponse(BaseModel):
    id: int
    product_code: str
    title: str
    category: str
    brand: Optional[str] = None
    model_number: Optional[str] = None
    sku: Optional[str] = None
    avg_score: Optional[float] = None


class RetailerResponse(BaseModel):
    id: int
    retailer_code: str
    name: str
    domain: Optional[str] = None
    is_own_store: bool


class ElasticityRequest(BaseModel):
    product_code: Optional[str] = None
    category_slug: Optional[str] = None
    include_controls: bool = True


class ForecastRequest(BaseModel):
    product_code: str
    test_ratio: float = Field(default=0.25, ge=0.1, le=0.5)


class SimulateRequest(BaseModel):
    product_code: Optional[str] = None
    current_price: float = Field(..., gt=0)
    proposed_price: float = Field(..., gt=0)
    unit_cost: float = Field(..., ge=0)
    baseline_quantity: float = Field(..., ge=0)
    elasticity: float = Field(default=-1.2)
    duration_months: int = Field(default=1, ge=1, le=24)


class ReportGenerateRequest(BaseModel):
    report_type: str = Field(..., pattern="^(market_overview|product_comparison|category|trend|pricing_scenario)$")
    title: Optional[str] = None
    product_code: Optional[str] = None
    category_slug: Optional[str] = None


class AIQueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)


class MatchReviewRequest(BaseModel):
    review_status: str = Field(..., pattern="^(APPROVED|REJECTED)$")
    reviewed_by: str = Field(default="analyst", min_length=1, max_length=128)


class IssueResolutionRequest(BaseModel):
    resolution_status: str = Field(..., pattern="^(APPROVED|DISMISSED|RESOLVED)$")


class GenericStatusResponse(BaseModel):
    status: str
    detail: Dict[str, Any] = Field(default_factory=dict)
