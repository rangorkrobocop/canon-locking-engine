"""Versioned ontology contract, N+2 validator, and epistemic egress guard."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from shared.models import CanonicalFact, CanonicalStatus, EpistemicLevel, KnowledgeSnapshot

ROOT = Path(__file__).resolve().parents[1] / "ontology"
SCHEMA_PATH = ROOT / "canon_schema.json"


def load_canon_schema(path: Path = SCHEMA_PATH) -> Dict[str, Any]:
    """Load the canonical schema definition."""
    return json.loads(path.read_text(encoding="utf-8"))


def compute_canon_version(
    schema_payload: Dict[str, Any],
    pitch_text: str = "",
    world_package_manifest: Optional[Dict[str, str]] = None,
) -> str:
    """Compute a deterministic 12-char SHA-256 version hash for a series contract."""
    parts = [
        json.dumps(schema_payload, sort_keys=True, separators=(",", ":")),
        pitch_text.strip(),
        json.dumps(world_package_manifest or {}, sort_keys=True, separators=(",", ":")),
    ]
    return sha256("\n".join(parts).encode("utf-8")).hexdigest()[:12]


def validate_n_plus_2_package(planned_volumes: int, artifact_roles: Iterable[str]) -> List[str]:
    """Verify the Stage 2 N+2 package invariant: 1 Character Bible + N Dev Specs + 1 Unified Bible."""
    if planned_volumes < 1:
        return ["Planned volume count N must be >= 1."]

    roles = list(artifact_roles)
    warnings: List[str] = []

    char_bibles = [r for r in roles if r == "CHARACTER_BIBLE"]
    unified_bibles = [r for r in roles if r == "UNIFIED_BIBLE"]
    dev_specs = [r for r in roles if r.startswith("DEV_SPEC_")]

    if len(char_bibles) != 1:
        warnings.append(f"Expected exactly 1 CHARACTER_BIBLE, found {len(char_bibles)}.")
    if len(unified_bibles) != 1:
        warnings.append(f"Expected exactly 1 UNIFIED_BIBLE, found {len(unified_bibles)}.")
    if len(dev_specs) != planned_volumes:
        warnings.append(f"Expected {planned_volumes} DEV_SPEC_<k> artifacts, found {len(dev_specs)}.")

    expected_specs = {f"DEV_SPEC_{i}" for i in range(1, planned_volumes + 1)}
    missing_specs = sorted(expected_specs - set(dev_specs))
    if missing_specs:
        warnings.append(f"Missing volume development specifications: {', '.join(missing_specs)}.")

    return warnings


def epistemic_egress_guard(
    facts: List[CanonicalFact],
    *,
    target_volume: int,
    target_chapter: int,
    pov_character: Optional[str] = None,
    knowledge_snapshots: Optional[List[KnowledgeSnapshot]] = None,
    include_proposed: bool = False,
) -> Dict[str, Any]:
    """Filter facts before outbound LLM calls to prevent future-book spoilers and U-knowledge leaks."""
    unaware_fact_ids = set()
    if pov_character and knowledge_snapshots:
        for snap in knowledge_snapshots:
            if (
                snap.character_name == pov_character
                and (snap.volume_number, snap.chapter_number) <= (target_volume, target_chapter)
                and snap.level == EpistemicLevel.U
            ):
                unaware_fact_ids.add(snap.fact_id)

    allowed: List[CanonicalFact] = []
    masked_count = 0

    for fact in facts:
        is_future = (fact.volume_number, fact.chapter_number) > (target_volume, target_chapter)
        if is_future or fact.sensitivity in ("future_spoiler", "author_only"):
            masked_count += 1
            continue
        if not include_proposed and fact.status == CanonicalStatus.P:
            masked_count += 1
            continue
        if fact.fact_id in unaware_fact_ids:
            masked_count += 1
            continue
        allowed.append(fact)

    return {
        "facts": allowed,
        "masked_count": masked_count,
    }
