"""Contract, epistemic egress, and deterministic continuity law tests."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from services.canon_api import app as canon_app_module
from services.canon_api import canon_laws, canon_store
from shared.canon_contract import (
    compute_canon_version,
    epistemic_egress_guard,
    load_canon_schema,
    validate_n_plus_2_package,
)
from shared.models import (
    CanonicalFact,
    CanonicalStatus,
    CanonLayer,
    EpistemicLevel,
    EpistemicPerspective,
    KnowledgeSnapshot,
)


def test_canon_version_is_deterministic():
    schema = load_canon_schema()
    v1 = compute_canon_version(schema, "Pitch v1")
    v2 = compute_canon_version(schema, "Pitch v1")
    v3 = compute_canon_version(schema, "Pitch v2")
    assert v1 == v2
    assert len(v1) == 12
    assert v1 != v3


def test_n_plus_2_package_validation():
    ok = validate_n_plus_2_package(
        2,
        ["CHARACTER_BIBLE", "DEV_SPEC_1", "DEV_SPEC_2", "UNIFIED_BIBLE"],
    )
    assert ok == []

    missing = validate_n_plus_2_package(2, ["CHARACTER_BIBLE", "DEV_SPEC_1"])
    assert len(missing) == 3
    assert any("UNIFIED_BIBLE" in m for m in missing)
    assert any("DEV_SPEC_2" in m for m in missing)


def test_epistemic_egress_guard_masks_future_and_unaware():
    facts = [
        CanonicalFact(
            fact_id="f1",
            series_id="s1",
            entity_name="Alice",
            attribute="hometown",
            value="Boston",
            status=CanonicalStatus.C,
            layer=CanonLayer.CHARACTER_BIBLE,
            volume_number=1,
            chapter_number=1,
        ),
        CanonicalFact(
            fact_id="f2",
            series_id="s1",
            entity_name="Bob",
            attribute="secret",
            value="Spy",
            status=CanonicalStatus.C,
            layer=CanonLayer.DEV_SPEC,
            volume_number=1,
            chapter_number=2,
        ),
        CanonicalFact(
            fact_id="f3",
            series_id="s1",
            entity_name="Alice",
            attribute="fate",
            value="Moves to Paris",
            status=CanonicalStatus.C,
            layer=CanonLayer.DEV_SPEC,
            volume_number=2,
            chapter_number=1,
        ),
    ]
    snaps = [
        KnowledgeSnapshot(
            snapshot_id="k1",
            series_id="s1",
            fact_id="f2",
            perspective=EpistemicPerspective.CHARACTER,
            character_name="Alice",
            level=EpistemicLevel.U,
            volume_number=1,
            chapter_number=2,
        )
    ]

    result = epistemic_egress_guard(
        facts,
        target_volume=1,
        target_chapter=3,
        pov_character="Alice",
        knowledge_snapshots=snaps,
    )
    assert [f.fact_id for f in result["facts"]] == ["f1"]
    assert result["masked_count"] == 2


def test_blocks_silent_promotion_to_canon():
    fact = CanonicalFact(
        fact_id="f_prop",
        series_id="s1",
        entity_name="Alice",
        attribute="eye_color",
        value="green",
        status=CanonicalStatus.P,
        layer=CanonLayer.WORKING_DRAFT,
    )
    blocked = canon_laws.check_promotion_allowed(fact, CanonicalStatus.C, explicit_human_approval=False)
    assert blocked is not None
    assert blocked.conflict_type == "SILENT_PROMOTION"

    allowed = canon_laws.check_promotion_allowed(fact, CanonicalStatus.C, explicit_human_approval=True)
    assert allowed is None


def test_audit_detects_canon_violation_timeline_and_epistemic_leak():
    existing = [
        CanonicalFact(
            fact_id="f_canon",
            series_id="s1",
            entity_name="Alice",
            attribute="birth_year",
            value="1990",
            status=CanonicalStatus.C,
            layer=CanonLayer.CHARACTER_BIBLE,
            volume_number=1,
            chapter_number=1,
            timeline_day=100,
        )
    ]
    incoming = [
        CanonicalFact(
            fact_id="f_draft",
            series_id="s1",
            entity_name="Alice",
            attribute="birth_year",
            value="1992",
            status=CanonicalStatus.P,
            layer=CanonLayer.WORKING_DRAFT,
            volume_number=2,
            chapter_number=1,
            timeline_day=50,
        )
    ]
    snaps = [
        KnowledgeSnapshot(
            snapshot_id="s_early",
            series_id="s1",
            fact_id="f_secret",
            perspective=EpistemicPerspective.CHARACTER,
            character_name="Alice",
            level=EpistemicLevel.K,
            volume_number=1,
            chapter_number=1,
        ),
        KnowledgeSnapshot(
            snapshot_id="s_later",
            series_id="s1",
            fact_id="f_secret",
            perspective=EpistemicPerspective.CHARACTER,
            character_name="Alice",
            level=EpistemicLevel.U,
            volume_number=1,
            chapter_number=4,
        ),
    ]

    report = canon_laws.audit_continuity("s1", "abc123", existing, incoming, snaps, simulated=True)
    assert not report.passed
    types = {c.conflict_type for c in report.conflicts}
    assert {"CANON_VIOLATION", "TIMELINE_MISMATCH", "EPISTEMIC_LEAK"} <= types


def test_dry_run_audit_does_not_mutate_db(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(canon_store, "DEFAULT_SERIES_DIR", tmp_path)
    client = TestClient(canon_app_module.app)

    res = client.post(
        "/api/series",
        json={"series_id": "test-series", "title": "Test Series", "planned_volumes": 2},
    )
    assert res.status_code == 200

    audit_res = client.post(
        "/api/series/test-series/audit",
        json={
            "simulate": True,
            "incoming_facts": [
                {
                    "fact_id": "f_new",
                    "series_id": "test-series",
                    "entity_name": "Hero",
                    "attribute": "city",
                    "value": "Chicago",
                    "status": "P",
                    "layer": "WORKING_DRAFT",
                }
            ],
        },
    )
    assert audit_res.status_code == 200
    assert audit_res.json()["simulated"] is True

    bible = client.get("/api/series/test-series/bible").json()
    assert bible["facts"] == []
