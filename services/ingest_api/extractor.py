"""Manuscript chunking and candidate fact/knowledge extraction for ingest-api."""

from __future__ import annotations

from hashlib import sha256
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

import httpx

from shared.models import (
    CanonicalFact,
    CanonicalStatus,
    CanonLayer,
    EpistemicLevel,
    EpistemicPerspective,
    ExtractedFragment,
    KnowledgeSnapshot,
)

DAY_RE = re.compile(r"\bDay\s+(\d+)\b", re.IGNORECASE)
BORN_NAMED_RE = re.compile(r"\b([A-Z][a-z]+)\b[^.\n]{0,30}?\bborn(?:\s+in)?\s+(\d{4})\b")
BORN_BARE_RE = re.compile(r"\b[Bb]orn(?:\s+in)?\s+(\d{4})\b")
LIVES_RE = re.compile(r"\b([A-Z][a-z]+)\s+(?:lived|lives)\s+in\s+([A-Z][a-zA-Z\s]{1,25}?)(?:[.,;\n]|$)")
UNAWARE_RE = re.compile(
    r"\b([A-Z][a-z]+)\s+(?:did not know|didn't know|was unaware of|had no idea about)\s+([a-zA-Z0-9_\s-]{2,40}?)(?:[.,;\n]|$)",
    re.IGNORECASE,
)
KNEW_RE = re.compile(
    r"\b([A-Z][a-z]+)\s+(?:knew|learned|discovered)\s+(?:the\s+)?([a-zA-Z0-9_\s-]{2,40}?)(?:[.,;\n]|$)",
    re.IGNORECASE,
)


def chunk_text_to_fragments(
    *,
    artifact_id: str,
    volume_number: int,
    chapter_number: int,
    text: str,
    lines_per_fragment: int = 20,
) -> List[ExtractedFragment]:
    lines = text.splitlines()
    if not lines:
        return []

    step = max(1, lines_per_fragment)
    fragments: List[ExtractedFragment] = []
    for idx in range(0, len(lines), step):
        chunk_lines = lines[idx : idx + step]
        excerpt = "\n".join(chunk_lines)
        fragments.append(
            ExtractedFragment(
                fragment_id=f"frag_{uuid4().hex[:8]}",
                artifact_id=artifact_id,
                volume_number=volume_number,
                chapter_number=chapter_number,
                line_start=idx + 1,
                line_end=idx + len(chunk_lines),
                excerpt=excerpt,
                content_hash=sha256(excerpt.encode("utf-8")).hexdigest()[:16],
            )
        )
    return fragments


def _slug_topic(raw: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", raw.strip().lower()).strip("_") or "secret"


def extract_deterministic(
    *,
    series_id: str,
    fragments: List[ExtractedFragment],
) -> Tuple[List[CanonicalFact], List[KnowledgeSnapshot]]:
    """Deterministic pattern extractor so Wedge A works with zero API keys."""
    facts: List[CanonicalFact] = []
    snapshots: List[KnowledgeSnapshot] = []
    last_entity: Optional[str] = None

    for frag in fragments:
        day_match = DAY_RE.search(frag.excerpt)
        timeline_day = int(day_match.group(1)) if day_match else None

        # Track most recently mentioned capitalized name for bare attributes
        names = re.findall(r"\b([A-Z][a-z]{2,})\b", frag.excerpt)
        for n in names:
            if n.lower() not in {"day", "born", "chapter", "volume", "the", "she", "he", "they"}:
                last_entity = n
                break

        matched_born_spans = set()
        for m in BORN_NAMED_RE.finditer(frag.excerpt):
            entity, year = m.group(1), m.group(2)
            last_entity = entity
            matched_born_spans.add(m.span())
            facts.append(
                CanonicalFact(
                    fact_id=f"fact_{uuid4().hex[:8]}",
                    series_id=series_id,
                    entity_name=entity,
                    attribute="birth_year",
                    value=year,
                    status=CanonicalStatus.P,
                    layer=CanonLayer.WORKING_DRAFT,
                    volume_number=frag.volume_number,
                    chapter_number=frag.chapter_number,
                    timeline_day=timeline_day,
                    fragment_id=frag.fragment_id,
                )
            )

        if not matched_born_spans:
            for m in BORN_BARE_RE.finditer(frag.excerpt):
                entity = last_entity or "Protagonist"
                facts.append(
                    CanonicalFact(
                        fact_id=f"fact_{uuid4().hex[:8]}",
                        series_id=series_id,
                        entity_name=entity,
                        attribute="birth_year",
                        value=m.group(1),
                        status=CanonicalStatus.P,
                        layer=CanonLayer.WORKING_DRAFT,
                        volume_number=frag.volume_number,
                        chapter_number=frag.chapter_number,
                        timeline_day=timeline_day,
                        fragment_id=frag.fragment_id,
                    )
                )

        for m in LIVES_RE.finditer(frag.excerpt):
            entity, city = m.group(1), m.group(2).strip()
            last_entity = entity
            facts.append(
                CanonicalFact(
                    fact_id=f"fact_{uuid4().hex[:8]}",
                    series_id=series_id,
                    entity_name=entity,
                    attribute="residence",
                    value=city,
                    status=CanonicalStatus.P,
                    layer=CanonLayer.WORKING_DRAFT,
                    volume_number=frag.volume_number,
                    chapter_number=frag.chapter_number,
                    timeline_day=timeline_day,
                    fragment_id=frag.fragment_id,
                )
            )

        for m in UNAWARE_RE.finditer(frag.excerpt):
            entity = m.group(1).capitalize()
            topic = _slug_topic(m.group(2))
            snapshots.append(
                KnowledgeSnapshot(
                    snapshot_id=f"snap_{uuid4().hex[:8]}",
                    series_id=series_id,
                    fact_id=f"topic:{topic}",
                    perspective=EpistemicPerspective.CHARACTER,
                    character_name=entity,
                    level=EpistemicLevel.U,
                    volume_number=frag.volume_number,
                    chapter_number=frag.chapter_number,
                    source_description=f"Extracted from {frag.fragment_id}",
                )
            )

        for m in KNEW_RE.finditer(frag.excerpt):
            entity = m.group(1).capitalize()
            topic = _slug_topic(m.group(2))
            snapshots.append(
                KnowledgeSnapshot(
                    snapshot_id=f"snap_{uuid4().hex[:8]}",
                    series_id=series_id,
                    fact_id=f"topic:{topic}",
                    perspective=EpistemicPerspective.CHARACTER,
                    character_name=entity,
                    level=EpistemicLevel.K,
                    volume_number=frag.volume_number,
                    chapter_number=frag.chapter_number,
                    source_description=f"Extracted from {frag.fragment_id}",
                )
            )

    return facts, snapshots


def _extract_with_gemini(
    *,
    series_id: str,
    fragments: List[ExtractedFragment],
    api_key: str,
) -> Optional[Tuple[List[CanonicalFact], List[KnowledgeSnapshot]]]:
    """Optional Gemini structured extraction; returns None on failure so fallback runs."""
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    joined = "\n\n".join(
        f"[{f.fragment_id} | Vol {f.volume_number} Ch {f.chapter_number}]\n{f.excerpt}"
        for f in fragments
    )
    prompt = (
        "Extract canonical entity facts and character knowledge states (K/B/I/U) from the text.\n"
        "Return strict JSON: {\"facts\": [{\"entity_name\": str, \"attribute\": str, \"value\": str, "
        "\"timeline_day\": int|null, \"fragment_id\": str}], "
        "\"snapshots\": [{\"character_name\": str, \"topic\": str, \"level\": \"K\"|\"B\"|\"I\"|\"U\"}]}.\n\n"
        f"{joined}"
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    try:
        resp = httpx.post(
            url,
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json"},
            },
            timeout=20.0,
        )
        resp.raise_for_status()
        raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        parsed: Dict[str, Any] = json.loads(raw_text)
    except Exception:
        return None

    frag_map = {f.fragment_id: f for f in fragments}
    default_frag = fragments[0]
    facts: List[CanonicalFact] = []
    for item in parsed.get("facts", []):
        frag = frag_map.get(item.get("fragment_id", ""), default_frag)
        facts.append(
            CanonicalFact(
                fact_id=f"fact_{uuid4().hex[:8]}",
                series_id=series_id,
                entity_name=str(item["entity_name"]),
                attribute=str(item["attribute"]),
                value=str(item["value"]),
                status=CanonicalStatus.P,
                layer=CanonLayer.WORKING_DRAFT,
                volume_number=frag.volume_number,
                chapter_number=frag.chapter_number,
                timeline_day=item.get("timeline_day"),
                fragment_id=frag.fragment_id,
            )
        )

    snapshots: List[KnowledgeSnapshot] = []
    for s in parsed.get("snapshots", []):
        level = s.get("level", "K")
        if level not in ("K", "B", "I", "U"):
            continue
        snapshots.append(
            KnowledgeSnapshot(
                snapshot_id=f"snap_{uuid4().hex[:8]}",
                series_id=series_id,
                fact_id=f"topic:{_slug_topic(str(s.get('topic', 'secret')))}",
                perspective=EpistemicPerspective.CHARACTER,
                character_name=str(s["character_name"]),
                level=EpistemicLevel(level),
                volume_number=default_frag.volume_number,
                chapter_number=default_frag.chapter_number,
                source_description=f"Gemini extraction from {default_frag.fragment_id}",
            )
        )
    return facts, snapshots


def extract_candidates(
    *,
    series_id: str,
    artifact_id: str,
    volume_number: int,
    chapter_number: int,
    text: str,
    mode: str = "auto",
    lines_per_fragment: int = 20,
) -> Dict[str, Any]:
    fragments = chunk_text_to_fragments(
        artifact_id=artifact_id,
        volume_number=volume_number,
        chapter_number=chapter_number,
        text=text,
        lines_per_fragment=lines_per_fragment,
    )
    if not fragments:
        return {"fragments": [], "facts": [], "snapshots": [], "extractor": "none"}

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if mode in ("auto", "llm") and api_key:
        llm_result = _extract_with_gemini(series_id=series_id, fragments=fragments, api_key=api_key)
        if llm_result is not None:
            facts, snapshots = llm_result
            return {
                "fragments": fragments,
                "facts": facts,
                "snapshots": snapshots,
                "extractor": "gemini",
            }

    facts, snapshots = extract_deterministic(series_id=series_id, fragments=fragments)
    return {
        "fragments": fragments,
        "facts": facts,
        "snapshots": snapshots,
        "extractor": "deterministic",
    }
