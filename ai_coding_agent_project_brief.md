# Project Brief: Canon Engine (Working Title)

> **Purpose of this document:** Provide full product, market, and architectural context for AI coding agents working on this repository. Read this before proposing architecture, data models, or features.

## 1. What We Are Building

We are building a **prose-agnostic "Second Brain" and canonical state engine for long-form fiction**—effectively **Git, CI/CD, and observability for multi-book storytelling**.

We are **not** building an AI prose generator. Whether the actual manuscript text is written 100% by hand (in Scrivener, Word, or Obsidian), delegated to ghostwriters, or drafted with an external LLM is completely up to the author. Our system focuses on everything that happens **before and after a drafting session**, sitting *above* the prose layer to manage world state, enforce canonical invariants, track character knowledge, and flag structural or causal breakage across volumes.

### Three Core Product Pillars
1. **Automated Lore & Entity Graphing:** Zero-manual-entry compilation of messy notes and drafted chapters into structured character sheets, relationship maps, and chronological timelines (`N + 2` canonical documents).
2. **Manuscript Telemetry & Diagnostics:** Treating a book or series like a complex system—surfacing plot holes, timeline contradictions, epistemic leaks, dropped Chekhov's guns, pacing bottlenecks, and POV imbalances.
3. **Revision & Version Intelligence (Draft-to-Draft Semantic Diff):** Going far beyond text-level "Track Changes" to summarize what changed *structurally and causally* between Draft 1 and Draft 2 (e.g., *"You moved the confrontation to Chapter 9, which leaves Marcus's motivation in Chapter 11 unexplained"*).

## 2. Why We Are Building It (Product-Market Fit & Market Context)

### The Market Reality
* **Winner-Takes-All Series Economics:** Self-published titles make up ~85% of published books. Prolific indie series authors make their money on **read-through** (Books 2–10+) and **release velocity** (publishing 4–12+ books/year).
* **The Unsolved Bottleneck:** Once a series reaches Book 3–5+, the primary bottleneck is not "writing sentences"—it is **cross-volume canonical drift** (timeline contradictions, forgotten character knowledge states, accidental retcons, and stale wikis).
* **The AI Stigma Divide:** High-earning commercial authors and publishers are increasingly hostile toward *generative* AI prose (fearing voice dilution, reader backlash, and platform/contract issues). However, they actively pay for **analytical/editorial tooling** (e.g., Marlowe, ProWritingAid) and expensive human continuity editors ($1,000–$3,000+ per book).
* **Prose-Agnostic Moat:** Prose-generation models will continue to commoditize. A deterministic **canonical state machine** that manages timelines, epistemic states (`K/B/I/U`), commitments, and cross-volume dependencies becomes *more* valuable as prose becomes faster to produce (whether by humans or AI).
* **Post-ZIRP Strategy:** We are not building a horizontal, venture-scale $10/mo "AI writer" to fight a price war. We are going **narrow, workflow-deep, and revenue-first**, targeting high-value operational bottlenecks where tight feedback loops with real series authors or studios refine the workflow.

### Competitive Landscape & Our Gap

| Category | Existing Tools | Where They Break Down |
| :--- | :--- | :--- |
| **AI Prose & Drafting** | Sudowrite, NovelCrafter, NovelAI | Focused on generating prose with shallow state management (static RAG snippets). No strict canonical governance, no draft-vs-canon promotion gates, and no cross-volume epistemic tracking. |
| **Manual Planning & Wikis** | Scrivener, Plottr, Campfire, Obsidian, Aeon Timeline | 100% manual maintenance. The moment an author revises a scene in Book 3, their Book 1–2 notes go stale. |
| **Analytical AI & Diagnostics** | Authors A.I. (Marlowe), ProWritingAid, Fictionary, raw Claude/GPT | Single-book and reactive. Good at surface pacing/word choice for one manuscript, but weak on **deep causal logic** (dropped Chekhov's guns, cross-volume timeline/epistemic leaks) and zero support for **semantic draft-to-draft diffing**. |

## 3. Target Product Wedges (Prioritized)

The architecture should be modular enough to support our primary validation wedge first, while keeping the broader production pipeline intact:

1. **Wedge A — Automated Continuity, Telemetry & Revision Auditor (Primary Concierge MVP):**
   * **User:** Prolific indie series authors who write their own prose (Scrivener/Word) and want zero AI prose generation.
   * **Workflow:** Ingest existing Books $1 \dots N$ + messy notes $\rightarrow$ compile a living **Unified Canonical Reference Bible** & entity graph $\rightarrow$ run diagnostics and **Draft-to-Draft Semantic Diffs** on Book $N+1$ revisions to catch timeline bugs, dropped Chekhov's guns, pacing/POV imbalances, and impossible character knowledge.
   * **Advantage:** Zero AI-stigma friction; direct ROI against human continuity editors.

2. **Wedge B — Series Showrunner Engine for Studios & Packagers (High-Ticket B2B):**
   * **User:** Fiction packagers, serial-fiction studios, and multi-author shared universes.
   * **Workflow:** Generalized 3-stage gated pipeline (`Pitch -> N+2 World Package -> Canon-Bounded Specs`) so a Lead Showrunner can lock down canon, export strict chapter/scene specs to human writers or external LLMs, and lint returned drafts before merging them into canon.

## 4. Core Architectural Principles & Data Model

The system is generalized from a battle-tested, 4-stage manual framework. **Do not dilute these state-management rules when implementing:**

### A. Strict Source-of-Truth Hierarchy
Material conflicts between layers must be **flagged for human/editorial resolution**—never silently resolved by privileging the newest file or most detailed draft.
1. **Series Schema / Archetype** (enduring rules & constraints)
2. **Approved Pitch** (conceptual authority, planned volume count $N$)
3. **World Development Package ($N+2$ artifacts):**
   * `Character_Bible` (baseline first-appearance states)
   * `Development_Specification[1..N]` (one per planned volume)
   * `Unified_Canonical_Reference_Bible` (master reconciled state across all $N$ volumes)
4. **Adopted Literary Material** (realized canon; working drafts do *not* establish canon merely by being written)

### B. Canonical Status State Machine
Every tracked fact, event, date, or detail must carry an explicit status tag. **Never silently promote `[P]` or `[W]` to `[C]`.**
* `[C]` — **Established Canon / Controlling Constraint** (distinguish between *adopted planning constraints* for unwritten books vs. *realized facts* in adopted prose).
* `[W]` — **Working** (provisional date, window, or implementation).
* `[P]` — **Proposed** (suggested scene or detail, not yet adopted).
* `[O]` — **Open** (intentionally unspecified fact or unresolved question).
* `[V]` — **Verification Required** (external historical, geographical, or technical fact needing verification).

### C. Epistemic Knowledge Tracking
Distinguish **Author/World Truth**, **Narrator Knowledge**, **Reader Knowledge**, and **Individual Character Knowledge**. Track material knowledge transitions (with timing, source, and limits) using:
* `K` — **Known** (confirmed knowledge)
* `B` — **Broad / Partial** (incomplete or general awareness)
* `I` — **Inference** (unconfirmed assumption or suspicion)
* `U` — **Unaware** (no established knowledge)

### D. Stage-Gated Execution & Prose-Agnostic I/O
* **No automatic downstream execution:** Completing a Pitch does not auto-generate a World Package; approving a World Package does not auto-draft prose.
* **Draft-to-Draft Semantic Diff & Ripple-Effect Analysis:** Compare manuscript versions structurally, not just lexically. Identify the exact level of a revision (prose/voice vs. causality/timeline vs. core concept) and trace downstream continuity dependencies across all $N$ volumes.
* **Context export (Offshoot / Chapter Specs):** Allow authors to export a clean, point-in-time snapshot of canon, active obligations, and `K/B/I/U` boundaries for any chapter, sequel, or spinoff—usable by human writers or external AI tools.
* **Portable state:** All canonical records, checkpoints, and outputs must be human-readable, diffable, and portable (e.g., Markdown/JSON) so authors own their IP and can inspect every state transition.

## 5. Explicit Non-Goals (Do Not Build)

To keep the codebase focused and differentiated, **do not build**:
* A rich-text manuscript editor or Scrivener/Word replacement.
* Built-in AI prose generation, "continue writing" buttons, or stylistic rewriting features.
* Multi-tenant SaaS auth, billing, or complex web dashboards during the MVP validation phase.

## 6. Immediate Engineering Focus (MVP / Validation)

When designing the initial codebase, prioritize:
1. **Schema Abstraction:** Separate any specific genre/character archetype from the core engine so any author's series rules can be loaded as a configurable schema.
2. **Automated Lore & Entity Graphing (Ingestion):** Parse multi-book manuscripts and notes (Markdown/TXT/DOCX) into structured character sheets, relationship maps, timelines, and `K/B/I/U` knowledge snapshots.
3. **Manuscript Telemetry & Diagnostics Engine:** Analyze manuscripts against the `Unified_Canonical_Reference_Bible` to output a structured **Diagnostic & Continuity Report** (flagging `[C]` violations, timeline mismatches, impossible character knowledge, dropped Chekhov's guns, pacing bottlenecks, and POV imbalances).
4. **Revision & Version Intelligence (Semantic Diff):** Given Draft $V$ and Draft $V+1$, generate a structural changelog and **Ripple-Effect Impact Report** highlighting broken causal chains or invalidated downstream scenes.
5. **CLI / Local-First Workflow:** Start with a clean, scriptable pipeline (CLI or lightweight local UI) to run concierge audits for 3–5 real series authors before building web infrastructure.
