# Canon Engine

**Deterministic state-machine, canonical continuity engine, and stage-gated production workflow for multi-book fiction series.**

Canon Engine treats a multi-book novel series like a version-controlled, state-tracked pipeline—enforcing strict boundaries between enduring series rules, planned world specifications, and realized prose so authors and studios can eliminate cross-volume canonical drift.

> **Privacy-First & Zero-IP-in-Repo:** All series manuscripts, SQLite databases, and Phoenix traces live outside the repository under `${CANON_DATA_DIR:-~/data/canon-engine}` and bind-mount into stateless Docker containers at runtime.

---

## Core Capabilities (Wedge A MVP)

- **Author Continuity Workbench (`http://127.0.0.1:8100`):**
  - **Overview & Canon Bible:** Inspect `[C]` Established Canon and `[P]` Proposed candidates with verbatim source quotes, filterable by status or search.
  - **Approvals:** Explicit human gate (`[P] → [C]`)—extracted facts never silently promote themselves to canon.
  - **Ingest Books `1..N`:** Upload `.txt` / `.md` chapters or paste prose to chunk into immutable SHA-256 `ExtractedFragment`s and extract `[P]` facts + `K/B/I/U` knowledge snapshots (via Gemini when `GEMINI_API_KEY` is set, or the built-in deterministic extractor offline).
  - **Audit Draft (`Book N+1`):** Run non-mutating dry-run continuity diffs (`simulate=true`) to catch `[C]` canon violations, timeline regressions, and `K/B/I/U` epistemic leaks before adopting changes.
  - **Export Markdown:** Download a portable `Unified_Canonical_Reference_Bible.md` at any time.
- **MCP Integration (`just mcp`):** Exposes `stdio` JSON-RPC 2.0 tools (`get_canonical_bible`, `validate_package_completeness`) for AI coding/writing clients.

---

## System Architecture

Canon Engine runs as **four independent Docker Compose projects** on a shared bridge network (`canon-net`):

```mermaid
flowchart LR
    User["Author Browser (:8100)"] --> Web["canon-web-ui (nginx:1.27-alpine)"]
    Web -->|"/api/*"| CanonAPI["canon-api (:8101)"]
    Web -->|"/api/schema/*"| SchemaReg["schema-registry (:8102)"]
    MCP["AI Clients (stdio)"] -->|"just mcp"| CanonAPI

    subgraph CanonNet["Docker Bridge (canon-net)"]
        CanonAPI -->|"Extract [P] Candidates"| IngestAPI["ingest-api (:8103)"]
        CanonAPI -.->|"OTLP/HTTP :6106/v1/traces"| Phoenix["canon-phoenix (:6106)"]
    end

    CanonAPI <--> CanonDB[("~/data/canon-engine/series/<id>/canon.db")]
    SchemaReg <--> SchemaDB[("~/data/canon-engine/platform/schema/schema.db")]
    IngestAPI <--> IngestDir[("~/data/canon-engine/platform/ingest/")]
    Phoenix <--> PhxDB[("~/data/canon-engine/observer/phoenix/")]
```

| Compose Plane | Service(s) | Port(s) | Responsibility |
| :--- | :--- | :--- | :--- |
| **`canonflow`** | `canon-web-ui`, `canon-api` | `8100`, `8101` | Author Workbench UI, SQLite WAL store, deterministic continuity laws, `[P] → [C]` gate, Markdown export, MCP server. |
| **`schemaflow`** | `schema-registry` | `8102` | Pluggable `SeriesSchema` definitions, `canon_schema.json` contract, `SchemaDeficitNote` triage. |
| **`ingestflow`** | `ingest-api` | `8103` | Stateless manuscript chunking (`ExtractedFragment` + SHA-256) and `[P]` candidate extraction. |
| **`canon-observer`** | `canon-phoenix` | `6106`, `4417` | Arize Phoenix LLM trace collector. |

---

## Quick Start

### Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- [`just`](https://github.com/casey/just)

### 1. Configure Environment (Optional)
```bash
cp .env.example .env
```
Optionally set `GEMINI_API_KEY` in `.env` for LLM-powered extraction (if left blank, Canon Engine uses its deterministic pattern extractor).

### 2. Launch the Stack
```bash
just up
```
Open **`http://127.0.0.1:8100`** in your browser.

---

## Operational Commands

| Command | Description |
| :--- | :--- |
| `just up` | Build images and start all four Compose planes on `canon-net` |
| `just down` | Stop and remove all containers (external data in `~/data/canon-engine` is preserved) |
| `just status` | Show container status and probe `/health` endpoints |
| `just test` | Run `pytest` contract and Wedge A end-to-end tests inside `canon-api` |
| `just mcp` | Launch the ephemeral `stdio` MCP server |
| `just logs` | Tail logs from `canonflow`, `schemaflow`, and `ingestflow` |

---

## Documentation
- [ai_coding_agent_project_brief.md](ai_coding_agent_project_brief.md) — Product, market, and state-machine specification
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Technical architecture and plane isolation invariants
- [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) — Phased implementation plan
