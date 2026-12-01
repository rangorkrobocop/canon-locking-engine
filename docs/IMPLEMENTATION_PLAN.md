# Implementation Plan: Canon Engine — Core Ontology Contract & Microservice Scaffold

## Goal Description
Build the foundational **Canon Engine** architecture for multi-book fiction series continuity and stage-gated production, combining:
1. **The Core Ontology & Data Contract** (generalized from `Jessica__framework` and `ai_coding_agent_project_brief.md`), including:
   - Strict source-of-truth hierarchy (`Series Schema` -> `Approved Pitch` -> `N+2 World Package` -> `Adopted Literary Material`).
   - Canonical status state machine (`[C]`, `[W]`, `[P]`, `[O]`, `[V]`) with no silent promotion to `[C]`.
   - Epistemic knowledge tracking (`K`, `B`, `I`, `U` across World Truth, Narrator, Reader, and Character Knowledge).
   - Provenance chain (`RawArtifact` -> `ExtractedFragment` -> `CanonicalRecord` / `AuditFinding`) and `canon_version` SHA-256 contract hashing.
   - Deterministic Continuity Laws & `simulate=true` dry-run reconciliation.
2. **A Docker Microservice-First Scaffold** (adapted from `semantic-portfolio-analyzer`), providing zero-host-dependency local execution via `justfile`, independent Compose projects on a shared `canon-net` bridge, externalized `${CANON_DATA_DIR:-~/data/canon-engine}` persistence, and `docs/` architecture & plan documentation.

---

## Design Decisions & Scope

- **Port Allocation & Coexistence:** To avoid port collisions if `semantic-portfolio-analyzer` runs simultaneously, this plan assigns `8100–8103` and `6106` (`canon-net` bridge) instead of `8000–8003` and `6006`.
- **Storage Footprint for Wedge A MVP:**
  - **`canonflow`** uses embedded **SQLite (WAL + FTS5)** per series (`~/data/canon-engine/series/<series_id>/canon.db`) plus bidirectional **Markdown/JSON export** (`Unified_Canonical_Reference_Bible.md`, `N+2` files) so authors retain portable IP.
  - **`schemaflow`** uses its own isolated SQLite/JSON registry (`~/data/canon-engine/platform/schema.db`).
  - **`ingestflow`** starts as a dedicated FastAPI + background worker container (`ingest-api`) with `~/data/canon-engine/platform/ingest/`, ready to swap in Restate/SurrealDB later if 500k+ word durability requires it.
  - **`observer`** runs **Arize Phoenix** (`arizephoenix/phoenix:latest`) for LLM extraction/audit tracing and golden-dataset continuity benchmarks.

---

## Proposed Changes

### 1. Documentation (`docs/`)
- `docs/ARCHITECTURE.md`: Documents the 4-plane Docker microservice topology (`canonflow`, `schemaflow`, `ingestflow`, `observer`), strict plane isolation, `canon_version` contract hashing, provenance chain, and Wedge A (bottom-up audit) vs. Wedge B (top-down stage-gated) flows.
- `docs/IMPLEMENTATION_PLAN.md`: This implementation plan and phased milestones (`Phase 1: Contract & Scaffold`, `Phase 2: Wedge A Ingestion & Audit`, `Phase 3: Wedge B Stage Gates & UI`).

---

### 2. Core Ontology & Data Contract (`ontology/` + `shared/`)

```mermaid
flowchart LR
    Schema["Series Schema (Archetype / Rules)"] -->|"[C] Enduring Constraints"| Contract["canon_contract.py (SHA-256 canon_version)"]
    Pitch["Approved Pitch (N volumes)"] --> Contract
    WorldPkg["N+2 World Package"] --> Contract
    Contract -->|"Validates & Masks Context"| Laws["canon_laws.py (Deterministic Checks)"]
    Raw["RawArtifact (Manuscript / Note)"] --> Frag["ExtractedFragment (hash + offset)"]
    Frag -->|"Candidate [P]"| Laws
    Laws -->|"Dry-Run Diff (simulate=true)"| Audit["Continuity Audit Report / Conflict"]
    Audit -->|"Explicit Human Approval"| Canon["[C] Unified Canonical Reference Bible"]
```

- `ontology/canon_schema.json`: Declares canonical Object Types (`Series`, `Volume`, `Character`, `Location`, `TimelineEvent`, `CanonicalFact`, `KnowledgeState`, `RawArtifact`, `ExtractedFragment`, `CanonicalConflict`), allowed status enums (`C`, `W`, `P`, `O`, `V`), epistemic enums (`K`, `B`, `I`, `U`), sensitivity/spoiler tags (`public_to_chapter`, `future_spoiler`, `author_only`), and relation bindings.
- `ontology/schemas/example_series_schema.json`: Genre-agnostic Series Schema template demonstrating how enduring rules, tone constraints, and character/relationship invariants plug into the engine without hardcoding any specific archetype.
- `shared/models.py`: Pydantic v2 models for the entire state machine (`CanonicalStatus`, `CanonLayer`, `EpistemicLevel`, `EpistemicPerspective`, `ExtractedFragment`, `CanonicalFact`, `KnowledgeSnapshot`, `CanonicalConflict`, `AuditReport`, `DryRunDiff`).
- `shared/canon_contract.py`:
  - Computes `canon_version` (12-char SHA-256 over Series Schema + Approved Pitch + `N+2` Package manifest).
  - Validates the **$N + 2$ completeness invariant** (1 `Character_Bible` + $N$ `Development_Specification`s + 1 `Unified_Canonical_Reference_Bible`).
  - Implements `epistemic_egress_guard(context, target_chapter, pov_character)` to strip future-book `[C]`/`[P]` spoilers and `U` (Unaware) facts before any outbound LLM prompt.

---

### 3. Docker Microservice Topology (`docker/`, `justfile`, `.env.example`)
- `justfile`: Recipes for `build`, `up`, `down`, `restart`, `status`, `test`, `validate`, `logs`, `mcp`, plus per-plane `{canonflow,schemaflow,ingestflow,observer}-{up,down}`.
- `.env.example` & `.gitignore`: Default ports (`CANON_WEB_PORT=8100`, `CANON_API_PORT=8101`, `SCHEMA_PORT=8102`, `INGEST_PORT=8103`, `PHOENIX_PORT=6106`, `PHOENIX_GRPC_PORT=4417`), `CANON_DATA_DIR=~/data/canon-engine`, and optional LLM keys.
- `docker/compose.canonflow.yml` (`canon-web-ui` + `canon-api`)
- `docker/compose.schemaflow.yml` (`schema-registry`)
- `docker/compose.ingestflow.yml` (`ingest-api`)
- `docker/compose.observer.yml` (`phoenix`)
- `docker/Dockerfile.canon`, `docker/Dockerfile.schema`, `docker/Dockerfile.ingest`, `docker/Dockerfile.web`, `docker/nginx.conf`

---

### 4. Microservice Skeletons (`services/` & `apps/web/`)
- `services/canon_api/` (`canonflow` — Port `8101`):
  - `app.py`: FastAPI endpoints (`/health`, `/api/series`, `/api/series/{id}/bible`, `/api/series/{id}/audit` with `simulate: bool = True`, `/api/series/{id}/promote`, `/api/series/{id}/export`).
  - `canon_store.py`: SQLite WAL-mode schema (`series`, `artifacts`, `fragments`, `canonical_facts`, `knowledge_snapshots`, `conflicts`, `audit_runs`).
  - `canon_laws.py`: Deterministic continuity rules (no silent `[P]->[C]`, `N+2` completeness, timeline age/date monotonicity, `K/B/I/U` impossibility detection, layer-conflict surfacing).
  - `mcp_server.py`: `stdio` JSON-RPC 2.0 MCP server exposing `get_canonical_bible`, `run_continuity_audit`, `check_character_knowledge`, and `validate_package_completeness`.
- `services/schema_registry/` (`schemaflow` — Port `8102`):
  - `app.py`: Serves versioned `SeriesSchema` definitions, `canon_schema.json`, and `SchemaDeficitNote` / `CanonicalConflict` triage endpoints (zero autonomous schema mutation).
- `services/ingest_api/` (`ingestflow` — Port `8103`):
  - `app.py`: Stateless manuscript/note chunker & provenance extractor (`RawArtifact` -> `ExtractedFragment` with SHA-256 `content_hash` and chapter/line anchors), emitting `[P]` candidates to `canon-api` without direct DB access to `canon.db`.
- `apps/web/` (`canon-web-ui` — Port `8100`):
  - Minimal zero-build HTML/CSS/JS shell (`index.html`, `styles.css`, `app.js`) reverse-proxied via Nginx to `canon-api`, showing series health, `canon_version`, Continuity Audit findings, and `[P] -> [C]` approval controls.

---

### 5. Verification & Benchmark Suite (`tests/`)
- `tests/test_canon_contract.py`:
  - `canon_version` deterministic hashing & `N+2` completeness checks.
  - Epistemic egress guard strips `future_spoiler` and `U` (Unaware) facts.
  - Deterministic `canon_laws.py` catches: (a) silent `[P] -> [C]` promotion attempt, (b) character acting on `U` knowledge, (c) timeline/age contradiction, and (d) `simulate=true` dry-run leaves `canon.db` untouched.

---

## Verification Plan

### Automated Tests
1. **Contract & Deterministic Laws Suite:**
   ```bash
   just test
   ```
   Runs `pytest tests/test_canon_contract.py` inside the `canon-api` container.
2. **Docker Stack Build & Health Check:**
   ```bash
   just build && just up && just status
   ```
   Verifies all 4 Compose projects (`canonflow`, `schemaflow`, `ingestflow`, `observer`) start cleanly on `canon-net` and respond to `/health` probes.
3. **Plane Isolation Check:**
   Verify `schema_registry` and `ingest_api` have zero references to `canon.db` mounts or SQLite user paths.

### Manual Verification
- Open `http://127.0.0.1:8100` to confirm the `canon-web-ui` shell loads and displays `canon-api` health and `canon_version`.
- Open `http://127.0.0.1:6106` to confirm Arize Phoenix (`observer`) is reachable.
