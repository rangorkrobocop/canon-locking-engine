"""FastAPI service for schema-registry (schemaflow plane).

Holds pluggable Series Schemas and SchemaDeficitNotes; zero access to series canon.db.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sqlite3
from typing import Any, Dict, List
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from shared.canon_contract import compute_canon_version, load_canon_schema

app = FastAPI(title="Canon Engine — schema-registry", version="0.1.0")

STORAGE_DIR = Path(os.environ.get("SCHEMA_STORAGE_DIR", "/app/data/schema"))
SCHEMAS_DIR = Path(__file__).resolve().parents[2] / "ontology" / "schemas"


class DeficitNoteRequest(BaseModel):
    schema_id: str
    description: str
    proposed_patch: str = ""


def _db() -> sqlite3.Connection:
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(STORAGE_DIR / "schema.db")
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_deficits (
            deficit_id TEXT PRIMARY KEY,
            schema_id TEXT NOT NULL,
            description TEXT NOT NULL,
            proposed_patch TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'OPEN',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    return conn


@app.get("/health")
def health() -> Dict[str, Any]:
    schema = load_canon_schema()
    return {
        "status": "ok",
        "service": "schema-registry",
        "canon_version": compute_canon_version(schema),
    }


@app.get("/api/schema/contract")
def get_contract() -> Dict[str, Any]:
    schema = load_canon_schema()
    schema["canon_version"] = compute_canon_version(schema)
    return schema


@app.get("/api/schema/series-schemas")
def list_series_schemas() -> List[Dict[str, Any]]:
    if not SCHEMAS_DIR.exists():
        return []
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(SCHEMAS_DIR.glob("*.json"))]


@app.post("/api/schema/deficits")
def log_deficit(req: DeficitNoteRequest) -> Dict[str, Any]:
    deficit_id = f"def_{uuid4().hex[:8]}"
    conn = _db()
    try:
        conn.execute(
            "INSERT INTO schema_deficits (deficit_id, schema_id, description, proposed_patch) VALUES (?, ?, ?, ?)",
            (deficit_id, req.schema_id, req.description, req.proposed_patch),
        )
        conn.commit()
    finally:
        conn.close()
    return {"deficit_id": deficit_id, "status": "OPEN", "auto_mutated": False}
