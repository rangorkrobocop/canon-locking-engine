"""FastAPI service for ingest-api (ingestflow plane).

Chunks manuscripts/notes into immutable ExtractedFragments with SHA-256 content hashes.
Zero access to canon.db; emits [P] candidate fragments only.
"""

from __future__ import annotations

from hashlib import sha256
from typing import Any, Dict, List
from uuid import uuid4

from fastapi import FastAPI
from pydantic import BaseModel

from shared.models import ExtractedFragment

app = FastAPI(title="Canon Engine — ingest-api", version="0.1.0")


class IngestTextRequest(BaseModel):
    artifact_id: str
    volume_number: int = 1
    chapter_number: int = 1
    text: str
    lines_per_fragment: int = 20


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "service": "ingest-api"}


@app.post("/api/ingest/chunk", response_model=List[ExtractedFragment])
def chunk_text(req: IngestTextRequest) -> List[ExtractedFragment]:
    lines = req.text.splitlines()
    if not lines:
        return []

    step = max(1, req.lines_per_fragment)
    fragments: List[ExtractedFragment] = []
    for idx in range(0, len(lines), step):
        chunk_lines = lines[idx : idx + step]
        excerpt = "\n".join(chunk_lines)
        fragments.append(
            ExtractedFragment(
                fragment_id=f"frag_{uuid4().hex[:8]}",
                artifact_id=req.artifact_id,
                volume_number=req.volume_number,
                chapter_number=req.chapter_number,
                line_start=idx + 1,
                line_end=idx + len(chunk_lines),
                excerpt=excerpt,
                content_hash=sha256(excerpt.encode("utf-8")).hexdigest()[:16],
            )
        )
    return fragments
