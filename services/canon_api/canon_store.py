"""SQLite WAL-mode persistence for per-series canonical state."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional

from shared.models import (
    CanonicalConflict,
    CanonicalFact,
    CanonicalStatus,
    CanonLayer,
    EpistemicLevel,
    EpistemicPerspective,
    ExtractedFragment,
    KnowledgeSnapshot,
)

DEFAULT_SERIES_DIR = Path(os.environ.get("CANON_SERIES_DIR", "/app/data/series"))


def get_db_path(series_id: str, base_dir: Path = DEFAULT_SERIES_DIR) -> Path:
    series_dir = base_dir / series_id
    series_dir.mkdir(parents=True, exist_ok=True)
    return series_dir / "canon.db"


def connect(series_id: str, base_dir: Path = DEFAULT_SERIES_DIR) -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path(series_id, base_dir))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    init_schema(conn)
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS series (
            series_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            schema_id TEXT NOT NULL,
            planned_volumes INTEGER NOT NULL DEFAULT 1,
            canon_version TEXT NOT NULL,
            pitch_text TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS artifacts (
            artifact_id TEXT PRIMARY KEY,
            series_id TEXT NOT NULL,
            role TEXT NOT NULL,
            title TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS fragments (
            fragment_id TEXT PRIMARY KEY,
            series_id TEXT NOT NULL,
            artifact_id TEXT NOT NULL,
            volume_number INTEGER NOT NULL DEFAULT 1,
            chapter_number INTEGER NOT NULL DEFAULT 1,
            line_start INTEGER NOT NULL DEFAULT 1,
            line_end INTEGER NOT NULL DEFAULT 1,
            excerpt TEXT NOT NULL,
            content_hash TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS canonical_facts (
            fact_id TEXT PRIMARY KEY,
            series_id TEXT NOT NULL,
            entity_name TEXT NOT NULL,
            attribute TEXT NOT NULL,
            value TEXT NOT NULL,
            status TEXT NOT NULL,
            layer TEXT NOT NULL,
            volume_number INTEGER NOT NULL DEFAULT 1,
            chapter_number INTEGER NOT NULL DEFAULT 1,
            timeline_day INTEGER,
            is_realized INTEGER NOT NULL DEFAULT 0,
            fragment_id TEXT,
            sensitivity TEXT NOT NULL DEFAULT 'public_to_chapter',
            notes TEXT DEFAULT '',
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS knowledge_snapshots (
            snapshot_id TEXT PRIMARY KEY,
            series_id TEXT NOT NULL,
            fact_id TEXT NOT NULL,
            perspective TEXT NOT NULL,
            character_name TEXT,
            level TEXT NOT NULL,
            volume_number INTEGER NOT NULL DEFAULT 1,
            chapter_number INTEGER NOT NULL DEFAULT 1,
            source_description TEXT DEFAULT '',
            limits TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS conflicts (
            conflict_id TEXT PRIMARY KEY,
            series_id TEXT NOT NULL,
            conflict_type TEXT NOT NULL,
            severity TEXT NOT NULL,
            description TEXT NOT NULL,
            existing_fact_id TEXT,
            incoming_fact_id TEXT,
            requires_human_resolution INTEGER NOT NULL DEFAULT 1,
            resolved INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS audit_runs (
            audit_id TEXT PRIMARY KEY,
            series_id TEXT NOT NULL,
            canon_version TEXT NOT NULL,
            simulated INTEGER NOT NULL,
            passed INTEGER NOT NULL,
            summary TEXT NOT NULL,
            report_json TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    conn.commit()


def upsert_series(
    conn: sqlite3.Connection,
    *,
    series_id: str,
    title: str,
    schema_id: str,
    planned_volumes: int,
    canon_version: str,
    pitch_text: str = "",
) -> None:
    conn.execute(
        """
        INSERT INTO series (series_id, title, schema_id, planned_volumes, canon_version, pitch_text)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(series_id) DO UPDATE SET
            title = excluded.title,
            schema_id = excluded.schema_id,
            planned_volumes = excluded.planned_volumes,
            canon_version = excluded.canon_version,
            pitch_text = excluded.pitch_text
        """,
        (series_id, title, schema_id, planned_volumes, canon_version, pitch_text),
    )
    conn.commit()


def list_facts(conn: sqlite3.Connection, series_id: str) -> List[CanonicalFact]:
    rows = conn.execute(
        "SELECT * FROM canonical_facts WHERE series_id = ? ORDER BY volume_number, chapter_number, fact_id",
        (series_id,),
    ).fetchall()
    return [
        CanonicalFact(
            fact_id=r["fact_id"],
            series_id=r["series_id"],
            entity_name=r["entity_name"],
            attribute=r["attribute"],
            value=r["value"],
            status=CanonicalStatus(r["status"]),
            layer=CanonLayer(r["layer"]),
            volume_number=r["volume_number"],
            chapter_number=r["chapter_number"],
            timeline_day=r["timeline_day"],
            is_realized=bool(r["is_realized"]),
            fragment_id=r["fragment_id"],
            sensitivity=r["sensitivity"],
            notes=r["notes"],
        )
        for r in rows
    ]


def save_fact(conn: sqlite3.Connection, fact: CanonicalFact) -> None:
    conn.execute(
        """
        INSERT INTO canonical_facts (
            fact_id, series_id, entity_name, attribute, value, status, layer,
            volume_number, chapter_number, timeline_day, is_realized, fragment_id,
            sensitivity, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(fact_id) DO UPDATE SET
            entity_name = excluded.entity_name,
            attribute = excluded.attribute,
            value = excluded.value,
            status = excluded.status,
            layer = excluded.layer,
            volume_number = excluded.volume_number,
            chapter_number = excluded.chapter_number,
            timeline_day = excluded.timeline_day,
            is_realized = excluded.is_realized,
            fragment_id = excluded.fragment_id,
            sensitivity = excluded.sensitivity,
            notes = excluded.notes,
            updated_at = CURRENT_TIMESTAMP
        """,
        (
            fact.fact_id,
            fact.series_id,
            fact.entity_name,
            fact.attribute,
            fact.value,
            fact.status.value,
            fact.layer.value,
            fact.volume_number,
            fact.chapter_number,
            fact.timeline_day,
            int(fact.is_realized),
            fact.fragment_id,
            fact.sensitivity,
            fact.notes,
        ),
    )
    conn.commit()


def list_snapshots(conn: sqlite3.Connection, series_id: str) -> List[KnowledgeSnapshot]:
    rows = conn.execute(
        "SELECT * FROM knowledge_snapshots WHERE series_id = ? ORDER BY volume_number, chapter_number",
        (series_id,),
    ).fetchall()
    return [
        KnowledgeSnapshot(
            snapshot_id=r["snapshot_id"],
            series_id=r["series_id"],
            fact_id=r["fact_id"],
            perspective=EpistemicPerspective(r["perspective"]),
            character_name=r["character_name"],
            level=EpistemicLevel(r["level"]),
            volume_number=r["volume_number"],
            chapter_number=r["chapter_number"],
            source_description=r["source_description"],
            limits=r["limits"],
        )
        for r in rows
    ]


def save_snapshot(conn: sqlite3.Connection, snap: KnowledgeSnapshot) -> None:
    conn.execute(
        """
        INSERT INTO knowledge_snapshots (
            snapshot_id, series_id, fact_id, perspective, character_name, level,
            volume_number, chapter_number, source_description, limits
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(snapshot_id) DO UPDATE SET
            level = excluded.level,
            volume_number = excluded.volume_number,
            chapter_number = excluded.chapter_number,
            source_description = excluded.source_description,
            limits = excluded.limits
        """,
        (
            snap.snapshot_id,
            snap.series_id,
            snap.fact_id,
            snap.perspective.value,
            snap.character_name,
            snap.level.value,
            snap.volume_number,
            snap.chapter_number,
            snap.source_description,
            snap.limits,
        ),
    )
    conn.commit()


def save_conflicts(conn: sqlite3.Connection, conflicts: List[CanonicalConflict]) -> None:
    for c in conflicts:
        conn.execute(
            """
            INSERT INTO conflicts (
                conflict_id, series_id, conflict_type, severity, description,
                existing_fact_id, incoming_fact_id, requires_human_resolution, resolved
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(conflict_id) DO UPDATE SET
                description = excluded.description,
                resolved = excluded.resolved
            """,
            (
                c.conflict_id,
                c.series_id,
                c.conflict_type,
                c.severity,
                c.description,
                c.existing_fact_id,
                c.incoming_fact_id,
                int(c.requires_human_resolution),
                int(c.resolved),
            ),
        )
    conn.commit()


def list_all_series(base_dir: Path = DEFAULT_SERIES_DIR) -> List[Dict[str, Any]]:
    if not base_dir.exists():
        return []
    results: List[Dict[str, Any]] = []
    for db_file in sorted(base_dir.glob("*/canon.db")):
        series_id = db_file.parent.name
        conn = connect(series_id, base_dir)
        try:
            row = conn.execute("SELECT * FROM series WHERE series_id = ?", (series_id,)).fetchone()
            if row:
                results.append(dict(row))
        finally:
            conn.close()
    return results


def save_fragments(conn: sqlite3.Connection, series_id: str, fragments: List[ExtractedFragment]) -> None:
    for frag in fragments:
        conn.execute(
            """
            INSERT INTO fragments (
                fragment_id, series_id, artifact_id, volume_number, chapter_number,
                line_start, line_end, excerpt, content_hash
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(fragment_id) DO UPDATE SET
                excerpt = excluded.excerpt,
                content_hash = excluded.content_hash
            """,
            (
                frag.fragment_id,
                series_id,
                frag.artifact_id,
                frag.volume_number,
                frag.chapter_number,
                frag.line_start,
                frag.line_end,
                frag.excerpt,
                frag.content_hash,
            ),
        )
    conn.commit()


def list_fragments(conn: sqlite3.Connection, series_id: str) -> List[ExtractedFragment]:
    rows = conn.execute(
        "SELECT * FROM fragments WHERE series_id = ? ORDER BY volume_number, chapter_number, line_start",
        (series_id,),
    ).fetchall()
    return [
        ExtractedFragment(
            fragment_id=r["fragment_id"],
            artifact_id=r["artifact_id"],
            volume_number=r["volume_number"],
            chapter_number=r["chapter_number"],
            line_start=r["line_start"],
            line_end=r["line_end"],
            excerpt=r["excerpt"],
            content_hash=r["content_hash"],
        )
        for r in rows
    ]


def list_conflicts(conn: sqlite3.Connection, series_id: str) -> List[CanonicalConflict]:
    rows = conn.execute(
        "SELECT * FROM conflicts WHERE series_id = ? ORDER BY resolved, conflict_id",
        (series_id,),
    ).fetchall()
    return [
        CanonicalConflict(
            conflict_id=r["conflict_id"],
            series_id=r["series_id"],
            conflict_type=r["conflict_type"],
            severity=r["severity"],
            description=r["description"],
            existing_fact_id=r["existing_fact_id"],
            incoming_fact_id=r["incoming_fact_id"],
            requires_human_resolution=bool(r["requires_human_resolution"]),
            resolved=bool(r["resolved"]),
        )
        for r in rows
    ]


def resolve_conflict(conn: sqlite3.Connection, series_id: str, conflict_id: str) -> bool:
    cur = conn.execute(
        "UPDATE conflicts SET resolved = 1 WHERE series_id = ? AND conflict_id = ?",
        (series_id, conflict_id),
    )
    conn.commit()
    return cur.rowcount > 0


def export_series_markdown(conn: sqlite3.Connection, series_id: str) -> Optional[str]:
    series = conn.execute("SELECT * FROM series WHERE series_id = ?", (series_id,)).fetchone()
    if not series:
        return None
    facts = list_facts(conn, series_id)
    lines = [
        f"# {series['title']} — Unified Canonical Reference Bible",
        "",
        f"- **Series ID:** `{series['series_id']}`",
        f"- **Schema ID:** `{series['schema_id']}`",
        f"- **Planned Volumes (N):** {series['planned_volumes']}",
        f"- **Canon Version:** `{series['canon_version']}`",
        "",
        "## Tracked Canonical Facts",
        "",
    ]
    for f in facts:
        lines.append(
            f"- `[{f.status.value}]` **({f.layer.value})** `{f.entity_name}.{f.attribute}` = `{f.value}` "
            f"(Vol {f.volume_number}, Ch {f.chapter_number})"
        )
    return "\n".join(lines)
