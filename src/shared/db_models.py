"""Shared database models for dataset registry, experiment tracking, and audit logs."""

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from marketpulse.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DatasetRegistry(Base):
    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_code: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # retail | quant
    data_source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True
    )
    collection_method: Mapped[str] = mapped_column(String(64), nullable=False)
    coverage_start: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    coverage_end: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    schema_version: Mapped[str] = mapped_column(String(32), default="1.0", nullable=False)
    original_record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accepted_record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rejected_record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    validation_summary_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    license_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ModelExperiment(Base):
    __tablename__ = "model_experiments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    experiment_code: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # retail | quant
    dataset_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True, index=True
    )
    target_variable: Mapped[str] = mapped_column(String(128), nullable=False)
    feature_config_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    hyperparameters_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    train_period: Mapped[str] = mapped_column(String(128), nullable=False)
    validation_period: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    test_period: Mapped[str] = mapped_column(String(128), nullable=False)
    random_seed: Mapped[int] = mapped_column(Integer, default=42, nullable=False)
    baseline_comparison_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    limitations: Mapped[str] = mapped_column(Text, nullable=False)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ModelArtifact(Base):
    __tablename__ = "model_artifacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    experiment_id: Mapped[int] = mapped_column(
        ForeignKey("model_experiments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    artifact_type: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(512), nullable=False)
    checksum_sha256: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class EvaluationResult(Base):
    __tablename__ = "evaluation_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    experiment_id: Mapped[int] = mapped_column(
        ForeignKey("model_experiments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    split_name: Mapped[str] = mapped_column(String(32), default="test", nullable=False)
    metrics_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ApplicationAuditLog(Base):
    __tablename__ = "application_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    domain: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    details_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
