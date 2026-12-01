"""Deterministic Continuity Laws for Canon Engine.

All timeline math, status promotion gates, layer precedence checks, and epistemic
boundary checks are deterministic Python functions. The LLM never owns canon rules.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple
from uuid import uuid4

from shared.models import (
    AuditReport,
    CanonicalConflict,
    CanonicalFact,
    CanonicalStatus,
    CanonLayer,
    EpistemicLevel,
    KnowledgeSnapshot,
    LAYER_PRIORITY,
)


def check_promotion_allowed(
    fact: CanonicalFact,
    target_status: CanonicalStatus,
    *,
    explicit_human_approval: bool = False,
) -> Optional[CanonicalConflict]:
    """Enforce that [P] or [W] facts never silently promote to [C]."""
    if target_status == CanonicalStatus.C and fact.status != CanonicalStatus.C and not explicit_human_approval:
        return CanonicalConflict(
            conflict_id=f"conf_{uuid4().hex[:8]}",
            series_id=fact.series_id,
            conflict_type="SILENT_PROMOTION",
            severity="ERROR",
            description=(
                f"Blocked silent promotion of fact '{fact.fact_id}' "
                f"({fact.entity_name}.{fact.attribute}) from [{fact.status.value}] to [C]."
            ),
            existing_fact_id=fact.fact_id,
        )
    return None


def audit_continuity(
    series_id: str,
    canon_version: str,
    existing_facts: List[CanonicalFact],
    incoming_facts: List[CanonicalFact],
    knowledge_snapshots: List[KnowledgeSnapshot],
    *,
    simulated: bool = True,
) -> AuditReport:
    """Run deterministic continuity checks across existing canon and incoming draft facts."""
    conflicts: List[CanonicalConflict] = []

    # Index established [C] facts by (entity_name, attribute)
    canon_index: Dict[Tuple[str, str], List[CanonicalFact]] = {}
    for fact in existing_facts:
        if fact.status == CanonicalStatus.C:
            canon_index.setdefault((fact.entity_name.lower(), fact.attribute.lower()), []).append(fact)

    # 1. Check incoming facts against [C] canon and timeline monotonicity
    for inc in incoming_facts:
        if inc.status == CanonicalStatus.C and inc.layer == CanonLayer.WORKING_DRAFT:
            conflicts.append(
                CanonicalConflict(
                    conflict_id=f"conf_{uuid4().hex[:8]}",
                    series_id=series_id,
                    conflict_type="SILENT_PROMOTION",
                    severity="ERROR",
                    description=f"Working draft fact '{inc.fact_id}' cannot enter directly as [C].",
                    incoming_fact_id=inc.fact_id,
                )
            )

        key = (inc.entity_name.lower(), inc.attribute.lower())
        for existing in canon_index.get(key, []):
            if existing.value.strip().lower() != inc.value.strip().lower():
                # Flag conflict rather than silently overwriting higher-authority layer
                higher_layer = LAYER_PRIORITY[existing.layer] <= LAYER_PRIORITY[inc.layer]
                conflicts.append(
                    CanonicalConflict(
                        conflict_id=f"conf_{uuid4().hex[:8]}",
                        series_id=series_id,
                        conflict_type="CANON_VIOLATION",
                        severity="ERROR" if higher_layer else "WARNING",
                        description=(
                            f"Conflict on {inc.entity_name}.{inc.attribute}: "
                            f"established [C] ({existing.layer.value})='{existing.value}' vs "
                            f"incoming ({inc.layer.value})='{inc.value}'."
                        ),
                        existing_fact_id=existing.fact_id,
                        incoming_fact_id=inc.fact_id,
                    )
                )

            if (
                existing.timeline_day is not None
                and inc.timeline_day is not None
                and (inc.volume_number, inc.chapter_number) >= (existing.volume_number, existing.chapter_number)
                and inc.timeline_day < existing.timeline_day
            ):
                conflicts.append(
                    CanonicalConflict(
                        conflict_id=f"conf_{uuid4().hex[:8]}",
                        series_id=series_id,
                        conflict_type="TIMELINE_MISMATCH",
                        severity="ERROR",
                        description=(
                            f"Timeline regression for {inc.entity_name}.{inc.attribute}: "
                            f"Vol {inc.volume_number} Ch {inc.chapter_number} has day={inc.timeline_day} "
                            f"< earlier day={existing.timeline_day}."
                        ),
                        existing_fact_id=existing.fact_id,
                        incoming_fact_id=inc.fact_id,
                    )
                )

    # 2. Epistemic check: flag if a character has K (Known) at or before a point marked U (Unaware)
    by_char_fact: Dict[Tuple[str, str], List[KnowledgeSnapshot]] = {}
    for snap in knowledge_snapshots:
        if snap.character_name:
            by_char_fact.setdefault((snap.character_name.lower(), snap.fact_id), []).append(snap)

    for (char_name, fact_id), snaps in by_char_fact.items():
        ordered = sorted(snaps, key=lambda s: (s.volume_number, s.chapter_number))
        seen_k_at: Optional[Tuple[int, int]] = None
        for s in ordered:
            pos = (s.volume_number, s.chapter_number)
            if s.level == EpistemicLevel.K and seen_k_at is None:
                seen_k_at = pos
            elif s.level == EpistemicLevel.U and seen_k_at is not None and seen_k_at <= pos:
                conflicts.append(
                    CanonicalConflict(
                        conflict_id=f"conf_{uuid4().hex[:8]}",
                        series_id=series_id,
                        conflict_type="EPISTEMIC_LEAK",
                        severity="ERROR",
                        description=(
                            f"Character '{char_name}' has K (Known) on fact '{fact_id}' at "
                            f"Vol {seen_k_at[0]} Ch {seen_k_at[1]} before/at U (Unaware) at "
                            f"Vol {pos[0]} Ch {pos[1]}."
                        ),
                        existing_fact_id=fact_id,
                    )
                )

    passed = len(conflicts) == 0
    return AuditReport(
        audit_id=f"aud_{uuid4().hex[:8]}",
        series_id=series_id,
        canon_version=canon_version,
        simulated=simulated,
        passed=passed,
        conflicts=conflicts,
        checked_facts=len(existing_facts) + len(incoming_facts),
        checked_snapshots=len(knowledge_snapshots),
        summary=f"Checked {len(existing_facts) + len(incoming_facts)} facts; found {len(conflicts)} conflict(s).",
    )
