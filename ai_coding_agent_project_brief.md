# Project Brief: Canon Engine (Working Title)

> **Purpose of this document:** Provide full product, market, and architectural context for AI coding agents working on this repository. Read this before proposing architecture, data models, or features.

---

## 1. What We Are Building

We are building a **deterministic state-machine, canonical continuity engine, and stage-gated production workflow** for multi-book fiction series.

Unlike generic "AI prose generators" (which focus on churning out text and rely on shallow RAG/static story bibles), this system treats a multi-book novel series like a **version-controlled, state-tracked production pipeline**. It enforces strict boundaries between:
1. **Enduring Rules / Series Schema** (world rules, character archetypes, tone/genre constraints)
2. **Conceptual Pitch** (broad trajectory, entry/exit states, planned volume count $N$)
3. **World Development Package** ($N + 2$ structured canonical documents: 1 Character Bible, $N$ Narrative Development Specifications, 1 Unified Canonical Reference Bible)
4. **Literary Realization & Reconciliation** (outlines, manuscripts, continuity auditing, and canonical diffing)

---

## 2. Why We Are Building It (Product-Market Fit & Market Context)

### The Market Reality
- **Winner-Takes-All Series Economics:** Self-published titles make up ~85% of published books. Prolific indie series authors make their money on **read-through** (Books 2–10+) and **release velocity** (publishing 4–12+ books/year).
- **The Unsolved Bottleneck:** Once a series reaches Book 3–5+, the primary bottleneck is not "generating sentences"—it is **cross-volume canonical drift** (timeline contradictions, forgotten character knowledge states, accidental retcons, and stale wikis).
- **The AI Stigma Divide:** High-earning commercial authors and publishers are increasingly hostile toward *generative* AI prose (fearing voice dilution, reader backlash, and platform/contract issues). However, they actively pay for **analytical/editorial AI** (e.g., Marlowe, ProWritingAid) and expensive human continuity editors ($1,000–$3,000+ per book).
- **Post-ZIRP Strategy:** We are not building a horizontal, venture-scale $10/mo "AI writer" to fight a price war. We are going **narrow, workflow-deep, and revenue-first**, targeting high-value operational bottlenecks where tight feedback loops with a small number of real series authors or studios refine the AI workflow.

### Competitive Landscape & Our Gap
| Category | Existing Tools | Where They Break Down |
| :--- | :--- | :--- |
| **AI Prose & Drafting** | Sudowrite, NovelCrafter, NovelAI | Shallow state management. Static text snippets injected via RAG; no strict canonical governance or cross-volume epistemic tracking. |
| **Manual Planning** | Scrivener, Plottr, Campfire, Obsidian, Aeon Timeline | 100% manual maintenance. The moment an author revises a scene in Book 3, their Book 1–2 notes go stale. |
| **Analytical AI** | Authors A.I. (Marlowe), ProWritingAid, raw Claude/GPT | Single-book and reactive. Dumping 500k+ words into a long context window still misses subtle epistemic contradictions and does not maintain a structured, queryable canon. |

---

## 3. Target Product Wedges (Prioritized)

The architecture should be modular enough to support our primary validation wedge first, while keeping the broader pipeline intact:

1. **Wedge A — Automated Continuity & Canon Auditor (Primary Concierge MVP):**
   - **User:** Prolific indie series authors who write their own prose and refuse generative AI.
   - **Workflow:** Ingest existing Books $1 \dots N$ + messy notes $\rightarrow$ extract a living **Unified Canonical Reference Bible** $\rightarrow$ audit Book $N+1$ drafts for timeline bugs, dropped threads, and epistemic contradictions.
   - **Advantage:** Zero AI-stigma friction; direct ROI against human continuity editors.

2. **Wedge B — Series Production Engine for Studios & Packagers (High-Ticket B2B):**
   - **User:** Fiction packagers, serial-fiction studios, and multi-author shared universes.
   - **Workflow:** Generalized 3-stage gated pipeline (`Pitch -> N+2 World Package -> Outlines/Drafting`) so a Lead Showrunner can lock down canon and delegate drafting without world drift.

3. **Wedge C — "Canon-Locked" Co-Writer (Future Expansion):**
   - **User:** AI-forward indie authors frustrated by hallucinations in long-form drafting.
   - **Workflow:** Every drafted chapter must pass a canonical diff check against the World Bible before being promoted from `[P]` (Proposed) to `[C]` (Established Canon).

---

## 4. Core Architectural Principles & Data Model

The system is generalized from a battle-tested, 4-stage manual framework. **Do not dilute these state-management rules when implementing:**

### A. Strict Source-of-Truth Hierarchy
Material conflicts between layers must be **flagged for human/editorial resolution**—never silently resolved by privileging the newest file or most detailed draft.
1. **Series Schema / Archetype** (enduring rules & constraints)
2. **Approved Pitch** (conceptual authority, planned volume count $N$)
3. **World Development Package ($N+2$ artifacts):**
   - `Character_Bible` (baseline first-appearance states)
   - `Development_Specification[1..N]` (one per planned volume)
   - `Unified_Canonical_Reference_Bible` (master reconciled state across all $N$ volumes)
4. **Adopted Literary Material** (realized canon; working drafts do *not* establish canon merely by being written)

### B. Canonical Status State Machine
Every tracked fact, event, date, or detail must carry an explicit status tag. **Never silently promote `[P]` or `[W]` to `[C]`.**
- `[C]` — **Established Canon / Controlling Constraint** (distinguish between *adopted planning constraints* for unwritten books vs. *realized facts* in adopted prose).
- `[W]` — **Working** (provisional date, window, or implementation).
- `[P]` — **Proposed** (suggested scene or detail, not yet adopted).
- `[O]` — **Open** (intentionally unspecified fact or unresolved question).
- `[V]` — **Verification Required** (external historical, geographical, or technical fact needing verification).

### C. Epistemic Knowledge Tracking
Distinguish **Author/World Truth**, **Narrator Knowledge**, **Reader Knowledge**, and **Individual Character Knowledge**. Track material knowledge transitions (with timing, source, and limits) using:
- `K` — **Known** (confirmed knowledge)
- `B` — **Broad / Partial** (incomplete or general awareness)
- `I` — **Inference** (unconfirmed assumption or suspicion)
- `U` — **Unaware** (no established knowledge)

### D. Stage-Gated Execution
- **No automatic downstream execution:** Completing a Pitch does not auto-generate a World Package; completing a World Package does not auto-draft a manuscript.
- **Scoped revisions:** Identify the exact level of a change (prose/voice vs. causality/timeline vs. core concept) and compute downstream continuity impacts rather than regenerating everything.
- **Portable state:** All canonical records, checkpoints, and outputs must be human-readable, diffable, and portable (e.g., Markdown/JSON/structured text) so authors own their IP and can inspect every state transition.

---

## 5. Immediate Engineering Focus (MVP / Validation)

When designing the initial codebase, prioritize:
1. **Schema Abstraction:** Separate any specific genre/character archetype from the core engine so any author's series rules can be loaded as a configurable schema.
2. **Ingestion & Extraction Pipeline (for Wedge A):** Parse multi-book manuscripts into structured canonical entities, timelines, and `K/B/I/U` knowledge snapshots.
3. **Continuity Diff & Audit Engine:** Compare a new draft or revision against the `Unified_Canonical_Reference_Bible` and output a structured Continuity Audit Report (flagging `[C]` violations, timeline mismatches, and impossible character knowledge).
4. **CLI / Local-First Workflow:** Start with a clean, scriptable pipeline (CLI or lightweight local UI) to run concierge audits for 3–5 real series authors before building multi-tenant SaaS infrastructure.