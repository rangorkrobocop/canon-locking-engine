"""Core Pydantic models for Canon Engine's state machine and epistemic graph."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class CanonicalStatus(str, Enum):
    """Explicit status tag for every tracked fact, event, or detail."""

    C = "C"  # Established Canon / Controlling Constraint
    W = "W"  # Working (provisional date, window, or implementation)
    P = "P"  # Proposed (suggested or extracted, not yet adopted)
    O = "O"  # Open (intentionally unspecified fact or unresolved question)
    V = "V"  # Verification Required (external fact needing verification)


class CanonLayer(str, Enum):
    """Strict source-of-truth hierarchy (highest authority first)."""

    SCHEMA = "SCHEMA"
    PITCH = "PITCH"
    CHARACTER_BIBLE = "CHARACTER_BIBLE"
    DEV_SPEC = "DEV_SPEC"
    UNIFIED_BIBLE = "UNIFIED_BIBLE"
    ADOPTED_PROSE = "ADOPTED_PROSE"
    WORKING_DRAFT = "WORKING_DRAFT"


LAYER_PRIORITY: Dict[CanonLayer, int] = {
    CanonLayer.SCHEMA: 1,
    CanonLayer.PITCH: 2,
    CanonLayer.CHARACTER_BIBLE: 3,
    CanonLayer.DEV_SPEC: 4,
    CanonLayer.UNIFIED_BIBLE: 5,
    CanonLayer.ADOPTED_PROSE: 6,
    CanonLayer.WORKING_DRAFT: 7,
}


class EpistemicLevel(str, Enum):
    """Character/Narrator/Reader knowledge states."""

    K = "K"  # Known (confirmed knowledge)
    B = "B"  # Broad / Partial
    I = "I"  # Inference (unconfirmed assumption or suspicion)
    U = "U"  # Unaware (no established knowledge)


class EpistemicPerspective(str, Enum):
    WORLD_TRUTH = "WORLD_TRUTH"
    NARRATOR = "NARRATOR"
    READER = "READER"
    CHARACTER = "CHARACTER"


class ExtractedFragment(BaseModel):
    """Immutable provenance anchor pointing to verbatim source text."""

    fragment_id: str
    artifact_id: str
    volume_number: int = 1
    chapter_number: int = 1
    line_start: int = 1
    line_end: int = 1
    excerpt: str
    content_hash: str


class CanonicalFact(BaseModel):
    """A tracked canonical assertion with explicit status and provenance."""

    fact_id: str
    series_id: str
    entity_name: str
    attribute: str
    value: str
    status: CanonicalStatus = CanonicalStatus.P
    layer: CanonLayer = CanonLayer.WORKING_DRAFT
    volume_number: int = 1
    chapter_number: int = 1
    timeline_day: Optional[int] = None
    is_realized: bool = False  # Distinguishes [C] planning constraint vs realized prose fact
    fragment_id: Optional[str] = None
    sensitivity: str = "public_to_chapter"
    notes: str = ""
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class KnowledgeSnapshot(BaseModel):
    """Tracks what a perspective knows about a fact at a specific narrative point."""

    snapshot_id: str
    series_id: str
    fact_id: str
    perspective: EpistemicPerspective
    character_name: Optional[str] = None
    level: EpistemicLevel
    volume_number: int = 1
    chapter_number: int = 1
    source_description: str = ""
    limits: str = ""


class CanonicalConflict(BaseModel):
    """Flagged contradiction or layer conflict requiring human editorial resolution."""

    conflict_id: str
    series_id: str
    conflict_type: str  # e.g. CANON_VIOLATION, EPISTEMIC_LEAK, TIMELINE_MISMATCH, SILENT_PROMOTION
    severity: str = "ERROR"
    description: str
    existing_fact_id: Optional[str] = None
    incoming_fact_id: Optional[str] = None
    requires_human_resolution: bool = True
    resolved: bool = False


class DryRunDiff(BaseModel):
    """Non-mutating preview of an audit or promotion action."""

    simulated: bool = True
    canon_version: str
    proposed_promotions: List[str] = Field(default_factory=list)
    conflicts_detected: List[CanonicalConflict] = Field(default_factory=list)
    before_summary: Dict[str, Any] = Field(default_factory=dict)
    after_summary: Dict[str, Any] = Field(default_factory=dict)


class AuditReport(BaseModel):
    """Structured Continuity Audit Report for Wedge A & Stage 3 verification."""

    audit_id: str
    series_id: str
    canon_version: str
    simulated: bool = True
    passed: bool
    conflicts: List[CanonicalConflict] = Field(default_factory=list)
    checked_facts: int = 0
    checked_snapshots: int = 0
    summary: str = ""
