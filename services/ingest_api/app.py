"""FastAPI service for ingest-api (ingestflow plane).

Chunks manuscripts/notes into immutable ExtractedFragments with SHA-256 content hashes
and extracts [P] candidate facts and K/B/I/U knowledge snapshots. Zero access to canon.db.
"""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import FastAPI
from pydantic import BaseModel

from services.ingest_api.extractor import chunk_text_to_fragments, extract_candidates
from shared.models import ExtractedFragment

app = FastAPI(title="Canon Engine — ingest-api", version="0.2.0")


class IngestTextRequest(BaseModel):
    artifact_id: str
    volume_number: int = 1
    chapter_number: int = 1
    text: str
    lines_per_fragment: int = 20


class ExtractRequest(BaseModel):
    series_id: str
    artifact_id: str
    volume_number: int = 1
    chapter_number: int = 1
    text: str
    mode: str = "auto"
    lines_per_fragment: int = 20


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "service": "ingest-api"}


@app.post("/api/ingest/chunk", response_model=List[ExtractedFragment])
def chunk_text(req: IngestTextRequest) -> List[ExtractedFragment]:
    return chunk_text_to_fragments(
        artifact_id=req.artifact_id,
        volume_number=req.volume_number,
        chapter_number=req.chapter_number,
        text=req.text,
        lines_per_fragment=req.lines_per_fragment,
    )


@app.post("/api/ingest/extract")
def extract(req: ExtractRequest) -> Dict[str, Any]:
    result = extract_candidates(
        series_id=req.series_id,
        artifact_id=req.artifact_id,
        volume_number=req.volume_number,
        chapter_number=req.chapter_number,
        text=req.text,
        mode=req.mode,
        lines_per_fragment=req.lines_per_fragment,
    )
    return {
        "extractor": result["extractor"],
        "fragments": [f.model_dump(mode="json") for f in result["fragments"]],
        "facts": [f.model_dump(mode="json") for f in result["facts"]],
        "snapshots": [s.model_dump(mode="json") for s in result["snapshots"]],
    }
