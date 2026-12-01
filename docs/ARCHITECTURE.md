# Canon Engine — Technical Architecture

**Four-Plane Docker Microservice Architecture: Author Canon State + Schema Governance + Durable Ingestion + LLM Observability**

> **Companion Documents:** See [ai_coding_agent_project_brief.md](../ai_coding_agent_project_brief.md) for product context and [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) for phased execution milestones.

---

## 1. Core Architectural Principles

1. **Strict Source-of-Truth Hierarchy**
   - `Series Schema / Archetype` (enduring rules) $\rightarrow$ `Approved Pitch` ($N$ planned volumes) $\rightarrow$ `N+2 World Package` (`Character_Bible`, $N \times$ `Development_Specification`, `Unified_Canonical_Reference_Bible`) $\rightarrow$ `Adopted Literary Material`.
   - Material conflicts between layers are surfaced as `CanonicalConflict` records for human editorial resolution—never silently overwritten.

2. **Canonical Status State Machine (`[C] / [W] / [P] / [O] / [V]`)**
   - `[C]` Established Canon / Controlling Constraint
   - `[W]` Working (provisional date, window, or implementation)
   - `[P]` Proposed (extracted from draft or suggested, not yet adopted)
   - `[O]` Open (intentionally unspecified)
   - `[V]` Verification Required (external historical/technical fact)
   - **Invariant:** Automated extraction and draft ingestion may only emit `[P]` candidates. Promotion to `[C]` requires explicit human approval via `/api/series/{series_id}/promote`.

3. **Epistemic Knowledge Tracking (`K / B / I / U`)**
   - Separates `WORLD_TRUTH`, `NARRATOR`, `READER`, and individual `CHARACTER` knowledge (`K` Known, `B` Broad/Partial, `I` Inference, `U` Unaware).
   - `epistemic_egress_guard()` strips future-book spoilers and `U` (Unaware) facts before any outbound LLM prompt.

4. **Immutable Provenance Chain & Versioned Contracts**
   - Every tracked fact links back to `RawArtifact` $\rightarrow$ `ExtractedFragment` (chapter, byte/line offsets, SHA-256 `content_hash`).
   - `canon_contract.py` computes a deterministic 12-char SHA-256 `canon_version` over the active Series Schema, Approved Pitch, and `N+2` Package manifest.

---

## 2. Deployment Topology & Plane Isolation

All services run as **four independent Docker Compose projects** on a shared bridge network (`canon-net`), orchestrated via [justfile](../justfile). Persistent data lives outside the git repo under `${CANON_DATA_DIR:-~/data/canon-engine}`.

```mermaid
flowchart TB
    Browser["Author / Editor Browser (:8100)"] --> WebUI["canon-web-ui (nginx:alpine)"]
    WebUI -->|"/api/*"| CanonAPI["canon-api (FastAPI :8101)"]
    MCP["AI Clients (stdio)"] -->|"just mcp"| CanonAPI

    subgraph CanonNet["Docker Bridge (canon-net)"]
        CanonAPI -->|"Schema & Deficit Triage"| SchemaReg["schema-registry (:8102)"]
        CanonAPI -->|"Ingest & Chunk Manuscripts"| IngestAPI["ingest-api (:8103)"]
        CanonAPI -.->|"OTLP/HTTP :6106/v1/traces"| Phoenix["phoenix (:6106 / :4417)"]
    end

    CanonAPI <--> CanonDB[("~/data/canon-engine/series/<id>/canon.db + exports/")]
    SchemaReg <--> SchemaDB[("~/data/canon-engine/platform/schema.db")]
    IngestAPI <--> IngestCache[("~/data/canon-engine/platform/ingest/")]
    Phoenix <--> PhxDB[("~/data/canon-engine/observer/phoenix/")]
```

| Compose Project | Plane | Service | Ports | Responsibility |
| :--- | :--- | :--- | :--- | :--- |
| `canonflow` | Author Canon OS | `canon-web-ui`, `canon-api` | `8100`, `8101` | Authoritative SQLite WAL store, deterministic continuity laws, `simulate=true` dry-run diffs, `[P]->[C]` promotion gate, Markdown/JSON export, MCP server. |
| `schemaflow` | Schema Governance | `schema-registry` | `8102` | Pluggable `SeriesSchema` definitions, `canon_schema.json` contract, `SchemaDeficitNote` triage (zero autonomous schema mutation). |
| `ingestflow` | Ingestion & Extraction | `ingest-api` | `8103` | Stateless manuscript/note chunking into `RawArtifact -> ExtractedFragment` with SHA-256 hashes; emits `[P]` candidates only. |
| `observer` | LLM Observability | `phoenix` | `6106`, `4417` | Arize Phoenix trace collector and golden-dataset continuity audit benchmarks. |
