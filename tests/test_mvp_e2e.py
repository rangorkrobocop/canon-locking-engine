"""End-to-end Wedge A MVP tests (ingest -> [P] -> [C] -> dry-run Book N+1 audit)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from services.canon_api import app as canon_app_module
from services.canon_api import canon_store
from services.ingest_api import app as ingest_app_module
from services.ingest_api.extractor import extract_candidates


def test_deterministic_extractor_captures_facts_and_epistemic_cues():
    text = (
        "Day 100. Alice was born in 1990 and Alice lived in Boston.\n"
        "Alice did not know the vault key."
    )
    res = extract_candidates(
        series_id="s_demo",
        artifact_id="book1_ch1",
        volume_number=1,
        chapter_number=1,
        text=text,
        mode="deterministic",
    )
    assert res["extractor"] == "deterministic"
    assert len(res["fragments"]) == 1
    assert any(f.entity_name == "Alice" and f.attribute == "birth_year" and f.value == "1990" for f in res["facts"])
    assert any(f.entity_name == "Alice" and f.attribute == "residence" and f.value == "Boston" for f in res["facts"])
    assert any(s.character_name == "Alice" and s.level.value == "U" for s in res["snapshots"])


def test_wedge_a_end_to_end_ingest_promote_and_dry_run_audit(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(canon_store, "DEFAULT_SERIES_DIR", tmp_path)
    canon_client = TestClient(canon_app_module.app)
    ingest_client = TestClient(ingest_app_module.app)

    class _MockResp:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    def _forward_to_ingest(url, json, timeout=30.0):
        r = ingest_client.post("/api/ingest/extract", json=json)
        return _MockResp(r.json())

    monkeypatch.setattr(canon_app_module.httpx, "post", _forward_to_ingest)

    # 1. Create series
    assert canon_client.post(
        "/api/series",
        json={"series_id": "glass-meridian", "title": "The Glass Meridian", "planned_volumes": 2},
    ).status_code == 200

    # 2. Ingest Book 1 Chapter 1 -> [P] candidates
    ing = canon_client.post(
        "/api/series/glass-meridian/ingest",
        json={
            "artifact_id": "book1_ch1",
            "volume_number": 1,
            "chapter_number": 1,
            "text": "Day 100. Alice was born in 1990. Alice lived in Boston.",
            "audit_only": False,
        },
    )
    assert ing.status_code == 200
    assert ing.json()["saved_facts"] == 2

    # 3. Promote all [P] facts to [C]
    bible = canon_client.get("/api/series/glass-meridian/bible").json()
    assert len(bible["facts"]) == 2
    assert len(bible["fragments"]) == 1
    for fact in bible["facts"]:
        prom = canon_client.post(
            "/api/series/glass-meridian/promote",
            json={"fact_id": fact["fact_id"], "target_status": "C", "explicit_human_approval": True},
        )
        assert prom.status_code == 200

    # 4. Audit Book 2 draft with planted contradictions (dry-run)
    audit = canon_client.post(
        "/api/series/glass-meridian/ingest",
        json={
            "artifact_id": "book2_ch1_draft",
            "volume_number": 2,
            "chapter_number": 1,
            "text": "Day 50. Alice was born in 1992.",
            "audit_only": True,
        },
    )
    assert audit.status_code == 200
    report = audit.json()["report"]
    assert report["simulated"] is True
    assert report["passed"] is False
    conflict_types = {c["conflict_type"] for c in report["conflicts"]}
    assert {"CANON_VIOLATION", "TIMELINE_MISMATCH"} <= conflict_types

    # Confirm dry-run did not mutate canon.db
    bible_after = canon_client.get("/api/series/glass-meridian/bible").json()
    assert len(bible_after["facts"]) == 2
