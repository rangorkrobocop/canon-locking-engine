"""FastAPI entrypoint for canon-api (canonflow plane)."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from services.canon_api import canon_laws, canon_store
from shared.canon_contract import compute_canon_version, load_canon_schema, validate_n_plus_2_package
from shared.models import AuditReport, CanonicalFact, CanonicalStatus, KnowledgeSnapshot

app = FastAPI(title="Canon Engine — canon-api", version="0.1.0")


class CreateSeriesRequest(BaseModel):
    series_id: str
    title: str
    schema_id: str = "generic-commercial-series-v1"
    planned_volumes: int = 1
    pitch_text: str = ""
    artifact_roles: List[str] = Field(default_factory=list)


class AuditRequest(BaseModel):
    incoming_facts: List[CanonicalFact] = Field(default_factory=list)
    incoming_snapshots: List[KnowledgeSnapshot] = Field(default_factory=list)
    simulate: bool = True


class PromoteFactRequest(BaseModel):
    fact_id: str
    target_status: CanonicalStatus
    explicit_human_approval: bool = False


@app.get("/health")
def health() -> Dict[str, Any]:
    schema = load_canon_schema()
    return {
        "status": "ok",
        "service": "canon-api",
        "canon_version": compute_canon_version(schema),
    }


@app.post("/api/series")
def create_series(req: CreateSeriesRequest) -> Dict[str, Any]:
    schema = load_canon_schema()
    canon_version = compute_canon_version(schema, req.pitch_text)
    package_warnings = validate_n_plus_2_package(req.planned_volumes, req.artifact_roles) if req.artifact_roles else []

    conn = canon_store.connect(req.series_id)
    try:
        canon_store.upsert_series(
            conn,
            series_id=req.series_id,
            title=req.title,
            schema_id=req.schema_id,
            planned_volumes=req.planned_volumes,
            canon_version=canon_version,
            pitch_text=req.pitch_text,
        )
    finally:
        conn.close()

    return {
        "series_id": req.series_id,
        "canon_version": canon_version,
        "package_warnings": package_warnings,
    }


@app.get("/api/series/{series_id}/bible")
def get_bible(series_id: str) -> Dict[str, Any]:
    conn = canon_store.connect(series_id)
    try:
        series = conn.execute("SELECT * FROM series WHERE series_id = ?", (series_id,)).fetchone()
        if not series:
            raise HTTPException(status_code=404, detail=f"Series '{series_id}' not found.")
        facts = canon_store.list_facts(conn, series_id)
        snapshots = canon_store.list_snapshots(conn, series_id)
        return {
            "series": dict(series),
            "facts": [f.model_dump(mode="json") for f in facts],
            "knowledge_snapshots": [s.model_dump(mode="json") for s in snapshots],
        }
    finally:
        conn.close()


@app.post("/api/series/{series_id}/facts")
def add_fact(series_id: str, fact: CanonicalFact) -> Dict[str, Any]:
    if fact.series_id != series_id:
        raise HTTPException(status_code=400, detail="fact.series_id must match path series_id.")
    conn = canon_store.connect(series_id)
    try:
        canon_store.save_fact(conn, fact)
        return {"saved": True, "fact_id": fact.fact_id, "status": fact.status.value}
    finally:
        conn.close()


@app.post("/api/series/{series_id}/audit", response_model=AuditReport)
def run_audit(series_id: str, req: AuditRequest) -> AuditReport:
    conn = canon_store.connect(series_id)
    try:
        series = conn.execute("SELECT * FROM series WHERE series_id = ?", (series_id,)).fetchone()
        if not series:
            raise HTTPException(status_code=404, detail=f"Series '{series_id}' not found.")

        existing_facts = canon_store.list_facts(conn, series_id)
        existing_snaps = canon_store.list_snapshots(conn, series_id)
        report = canon_laws.audit_continuity(
            series_id=series_id,
            canon_version=series["canon_version"],
            existing_facts=existing_facts,
            incoming_facts=req.incoming_facts,
            knowledge_snapshots=existing_snaps + req.incoming_snapshots,
            simulated=req.simulate,
        )

        if not req.simulate:
            for fact in req.incoming_facts:
                canon_store.save_fact(conn, fact)
            for snap in req.incoming_snapshots:
                canon_store.save_snapshot(conn, snap)
            canon_store.save_conflicts(conn, report.conflicts)
            conn.execute(
                """
                INSERT INTO audit_runs (audit_id, series_id, canon_version, simulated, passed, summary, report_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report.audit_id,
                    series_id,
                    report.canon_version,
                    0,
                    int(report.passed),
                    report.summary,
                    report.model_dump_json(),
                ),
            )
            conn.commit()

        return report
    finally:
        conn.close()


@app.post("/api/series/{series_id}/promote")
def promote_fact(series_id: str, req: PromoteFactRequest) -> Dict[str, Any]:
    conn = canon_store.connect(series_id)
    try:
        facts = {f.fact_id: f for f in canon_store.list_facts(conn, series_id)}
        fact = facts.get(req.fact_id)
        if not fact:
            raise HTTPException(status_code=404, detail=f"Fact '{req.fact_id}' not found.")

        conflict = canon_laws.check_promotion_allowed(
            fact,
            req.target_status,
            explicit_human_approval=req.explicit_human_approval,
        )
        if conflict:
            canon_store.save_conflicts(conn, [conflict])
            raise HTTPException(status_code=409, detail=conflict.model_dump(mode="json"))

        fact.status = req.target_status
        canon_store.save_fact(conn, fact)
        return {"promoted": True, "fact_id": fact.fact_id, "status": fact.status.value}
    finally:
        conn.close()


@app.get("/api/series/{series_id}/export", response_class=PlainTextResponse)
def export_bible(series_id: str) -> str:
    conn = canon_store.connect(series_id)
    try:
        md = canon_store.export_series_markdown(conn, series_id)
        if md is None:
            raise HTTPException(status_code=404, detail=f"Series '{series_id}' not found.")
        return md
    finally:
        conn.close()
