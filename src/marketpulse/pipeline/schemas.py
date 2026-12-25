"""Pydantic schemas for data validation and pipeline outputs."""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field, field_validator


class SourceType(str, Enum):
    HISTORICAL_BENCHMARK = "HISTORICAL_BENCHMARK"
    MANUAL_VERIFIED = "MANUAL_VERIFIED"
    CSV_IMPORT = "CSV_IMPORT"
    PERMITTED_API = "PERMITTED_API"


class VerificationStatus(str, Enum):
    VERIFIED = "VERIFIED"
    UNVERIFIED = "UNVERIFIED"
    SUSPICIOUS = "SUSPICIOUS"
    REJECTED = "REJECTED"


class AvailabilityStatus(str, Enum):
    IN_STOCK = "IN_STOCK"
    OUT_OF_STOCK = "OUT_OF_STOCK"
    LIMITED = "LIMITED"
    UNKNOWN = "UNKNOWN"


class IssueSeverity(str, Enum):
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


class CompetitorObservationInput(BaseModel):
    """Standardized competitor price observation schema."""

    observation_id: Optional[str] = None
    product_id: str = Field(..., min_length=1, max_length=128)
    retailer_id: str = Field(..., min_length=1, max_length=64)
    retailer_product_name: str = Field(..., min_length=1, max_length=512)
    brand: Optional[str] = Field(default=None, max_length=128)
    model_number: Optional[str] = Field(default=None, max_length=128)
    category: str = Field(..., min_length=1, max_length=128)
    listed_price: Optional[Decimal] = Field(default=None, gt=0)
    selling_price: Decimal = Field(..., gt=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    shipping_cost: Optional[Decimal] = Field(default=None, ge=0)
    availability: AvailabilityStatus = AvailabilityStatus.UNKNOWN
    product_url: Optional[str] = Field(default=None, max_length=1024)
    observation_timestamp: datetime
    source_type: SourceType = SourceType.MANUAL_VERIFIED
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    matching_confidence: float = Field(default=1.0, ge=0.0, le=1.0)

    @field_validator("currency")
    @classmethod
    def uppercase_currency(cls, v: str) -> str:
        val = v.strip().upper()
        if len(val) != 3 or not val.isalpha():
            raise ValueError("Currency must be a 3-letter ISO 4217 code")
        return val

    @field_validator("listed_price")
    @classmethod
    def listed_not_less_than_zero(cls, v: Optional[Decimal]) -> Optional[Decimal]:
        if v is not None and v <= 0:
            raise ValueError("listed_price must be positive when provided")
        return v


class ValidationIssueRecord(BaseModel):
    """Structured record of a validation error or anomaly warning."""

    row_index: Optional[int] = None
    issue_type: str
    severity: IssueSeverity
    field_name: Optional[str] = None
    message: str
    raw_payload: Optional[Dict[str, Any]] = None


class PipelineSummary(BaseModel):
    """Summary metrics for a pipeline validation run."""

    total_rows: int
    accepted_rows: int
    rejected_rows: int
    duplicate_rows: int
    warning_count: int
    error_count: int
    missing_value_counts: Dict[str, int] = Field(default_factory=dict)
