"""Workspace 3: Research Laboratory (Shared Experiment & Dataset Registry)."""

import pandas as pd
import streamlit as st
from sqlalchemy import select

from shared.db_models import DatasetRegistry, EvaluationResult, ModelArtifact, ModelExperiment

LAB_PAGES = [
    "1. Experiment Registry",
    "2. Model Comparison",
    "3. Dataset Registry",
    "4. Reproducibility & Artifacts",
]


def render_research_lab_workspace(SessionLocal) -> None:
    page = st.sidebar.radio("Research Lab Navigation", LAB_PAGES)

    with SessionLocal() as db:
        exps = db.scalars(select(ModelExperiment).order_by(ModelExperiment.executed_at.desc())).all()
        datasets = db.scalars(select(DatasetRegistry).order_by(DatasetRegistry.retrieved_at.desc())).all()
        evals = {e.experiment_id: e.metrics_json for e in db.scalars(select(EvaluationResult)).all()}
        artifacts = db.scalars(select(ModelArtifact)).all()

    if page == "1. Experiment Registry":
        st.title("Research Laboratory — Experiment Registry")
        if not exps:
            st.info("No experiments registered yet.")
        else:
            rows = [
                {
                    "experiment_code": e.experiment_code,
                    "domain": e.domain,
                    "model_name": e.model_name,
                    "target": e.target_variable,
                    "train_period": e.train_period,
                    "test_period": e.test_period,
                    "seed": e.random_seed,
                    "executed_at": e.executed_at,
                }
                for e in exps
            ]
            st.dataframe(pd.DataFrame(rows), use_container_width=True)

    elif page == "2. Model Comparison":
        st.title("Domain-Separated Model Comparison")
        domain = st.selectbox("Select Domain (Targets are never mixed across domains)", ["quant", "retail"])
        dom_exps = [e for e in exps if e.domain == domain]
        if not dom_exps:
            st.info(f"No experiments recorded for domain '{domain}'.")
        else:
            rows = [{"experiment_code": e.experiment_code, "model_name": e.model_name, **evals.get(e.id, {})} for e in dom_exps]
            st.dataframe(pd.DataFrame(rows), use_container_width=True)

    elif page == "3. Dataset Registry":
        st.title("Dataset Registry & Provenance")
        if not datasets:
            st.info("No datasets registered yet.")
        else:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "dataset_code": d.dataset_code,
                            "domain": d.domain,
                            "method": d.collection_method,
                            "coverage": f"{d.coverage_start} to {d.coverage_end}",
                            "accepted": d.accepted_record_count,
                            "rejected": d.rejected_record_count,
                        }
                        for d in datasets
                    ]
                ),
                use_container_width=True,
            )

    elif page == "4. Reproducibility & Artifacts":
        st.title("Model Artifacts & Reproducibility Checksums")
        if not artifacts:
            st.info("No model artifacts persisted yet.")
        else:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "experiment_id": a.experiment_id,
                            "type": a.artifact_type,
                            "path": a.artifact_path,
                            "sha256": a.checksum_sha256,
                        }
                        for a in artifacts
                    ]
                ),
                use_container_width=True,
            )
