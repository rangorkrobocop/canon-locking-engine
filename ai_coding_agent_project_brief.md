# Project Brief: Fictional World Studio (Working Title)

> **Purpose of this document:** Provide full product, strategic, and architectural context for AI coding agents working on this repository. Read this before proposing architecture, data models, or features.

## 1. Product Thesis & Identity

> **Create worlds, not just books.**
> A creative home for authors and the imaginations of their readers.
> *Conceive. Develop. Write. Publish. Explore. Extend.*

We are building a **world-first creative studio and entertainment platform**. Unlike manuscript-first tools—where a story bible merely supports the production of a book—our platform treats the **fictional world as the primary, enduring creative asset**. Novels, offshoot stories, and reader-facing World Portals are all realizations and projections of that living world.

Our strategy is organized into three layers:

| Layer | Identity | Purpose |
| :--- | :--- | :--- |
| **Long-Term Vision** | **Participatory Entertainment** | Fictional worlds that audiences can continuously experience, explore, and extend. |
| **Product Identity** | **Fictional World Studio** | Create, develop, maintain, and publish enduring fictional worlds. |
| **Foundational Capability** | **Canonical Intelligence** | Preserve narrative coherence, creative intent, continuity, and perspective under the hood. |

**Prose-Agnostic ≠ Prose-Generation-Free:** The platform must support *freedom of creative methodology*. A serious author who writes 100% of their prose by hand (in Scrivener, Word, or locally) must find the studio indispensable. Equally, a creator who prefers **creative delegation**—directing the world at the conceptual level and delegating literary realization to AI—must be fully supported without turning the product into a high-speed AI content factory.

## 2. Competitive Landscape & Strategic Differentiation

We do not claim competitors lack individual features (such as companion wikis, spoiler controls, or shared worlds). Our differentiation is **center of gravity and end-to-end integration**: *competitors primarily use worlds to produce literature; we use literature to establish worlds that people can continue exploring.*

| Competitor | Primary Proposition | Strategic Overlap |
| :--- | :--- | :--- |
| **Novelmint** | AI-native fiction development, serial publishing, character chat, and Open Worlds (supports human prose and creator royalties) | High overlap on creative production and extensible worlds; centered on serial publishing velocity. |
| **World Anvil** | Private world-building, public companion encyclopedias, manuscripts, and manual spoiler controls | Relevant to Acts I and II; requires separate manual wiki upkeep. |
| **Campfire** | Writing, world-building, publishing, and progressively revealed companion lore | Relevant to Acts II and IV; manual maintenance and no participatory extension. |
| **Sudowrite / NovelCrafter** | AI-assisted creative writing and novel development | Shallow, manuscript-first state management. |
| **Scrivener / Fandom** | Long-form manuscript organization / community-maintained wikis | Fragmented workflow; no authoritative, automated link between drafts and public lore. |

## 3. The Five-Act Roadmap (Product-Led)

We sequence the product so each act earns the right to the next—never bootstrapping a marketplace before real worlds and audiences exist:

| Act | Product Identity | Strategic Objective |
| :--- | :--- | :--- |
| **Act I (Now)** | **Fictional World Studio** *(+ Lightweight World Portals)* | Become indispensable to creative development, continuity, and author-controlled companion worlds. |
| **Act II** | **Author-Native World Portals** | Establish public, authoritative, progress-aware homes for fictional worlds. |
| **Act III** | **Participatory Fandom** | Enable readers to explore, discuss, and creatively extend worlds. |
| **Act IV** | **Literary Publishing** | Bring official literature directly into established reader communities. |
| **Act V** | **Licensed Shared Worlds** | Selectively enable commercial derivative creation and personalized offshoots. |

## 4. Act I: Six Core Product Pillars & Lightweight World Portals

Act I must accommodate both structured planners and discovery writers across six pillars:

1. **Conceive:** Discover, test, and refine compelling fictional concepts and pitches.
2. **Develop:** Give characters, relationships, and worlds independent substance (via stage-gated planning or automated extraction from existing notes/drafts).
3. **Direct:** Steer creative development and delegated AI realization without tedious micromanagement.
4. **Realize:** Transform fictional concepts into literature—via human writing (import/sync) or delegated AI generation.
5. **Maintain:** Preserve coherence as the world evolves—combining automated lore/entity graphing, manuscript telemetry (plot holes, timeline contradictions, dropped Chekhov's guns, pacing/POV imbalances), and **Revision & Version Intelligence** (Draft-to-Draft Semantic Diffs and Ripple-Effect Impact Analysis).
6. **Extend:** Return to established worlds to develop sequels, novellas, or offshoots with clean re-entry state.

### Pulling Lightweight World Portals into Act I
As a direct byproduct of maintaining a world in Act I, an author should be able to publish a clean, **author-controlled, progress-aware World Portal** without maintaining a separate wiki. Readers select their reading progress (e.g., *Finished Book 1*), and the portal dynamically reveals only spoiler-safe entries, characters, and histories.

## 5. Core Architectural Principles & Data Model

**Canonical intelligence is our technical foundation.** Do not dilute these state-management rules when implementing:

### A. One World, Multiple Perspectives (Projection Architecture)
Model the foundational fictional world as a single canonical graph with **perspective-based projections**. Authors should never have to maintain separate databases for different audiences:
* **Author View:** Complete workspace (private plans, `[P]`/`[W]`/`[O]` states, unpublished material).
* **Editor View:** Relevant manuscripts, continuity diagnostics, and approved plans.
* **Reader View (World Portal):** Progress-aware, spoiler-gated public knowledge.
* **Character View:** Strictly what an individual fictional character knows or believes at a given point in time.
* **Future Creator View (Act V Optionality):** Licensed world state with locked `[C]` boundaries and open `[O]` sandbox hooks.

### B. Strict Source-of-Truth Hierarchy
Material conflicts between layers must be **flagged for editorial resolution**—never silently resolved by privileging the newest file or most detailed draft.
1. **Series Schema / Archetype** (enduring rules, tone, and constraints)
2. **Approved Pitch** (conceptual authority, planned volume count $N$)
3. **World Development Package ($N+2$ artifacts):**
   * `Character_Bible` (baseline first-appearance states)
   * `Development_Specification[1..N]` (one per planned volume)
   * `Unified_Canonical_Reference_Bible` (master reconciled state across all $N$ volumes)
4. **Adopted Literary Material** (realized canon; working drafts do *not* establish canon merely by being written)

### C. Canonical Status State Machine
Every tracked fact, event, date, or detail carries an explicit status tag. **Never silently promote `[P]` or `[W]` to `[C]`.**
* `[C]` — **Established Canon / Controlling Constraint** (distinguish *adopted planning constraints* for unwritten books from *realized facts* in adopted prose).
* `[W]` — **Working** (provisional date, window, or implementation).
* `[P]` — **Proposed** (suggested scene or detail, not yet adopted).
* `[O]` — **Open** (intentionally unspecified fact or unresolved question).
* `[V]` — **Verification Required** (external historical, geographical, or technical fact needing verification).

### D. Epistemic Knowledge Tracking
Distinguish **Author/World Truth**, **Narrator Knowledge**, **Reader Knowledge**, and **Individual Character Knowledge**. Track material knowledge transitions (with timing, source, and limits) using:
* `K` — **Known** (confirmed knowledge)
* `B` — **Broad / Partial** (incomplete or general awareness)
* `I` — **Inference** (unconfirmed assumption or suspicion)
* `U` — **Unaware** (no established knowledge)

### E. Architectural Optionality for Acts II–V
Design the Act I data model with clean primitives that serve solo authors today and scale to shared worlds later:
* **Versioned, immutable world snapshots:** Powers Draft 1 vs. Draft 2 semantic diffs today, and clean world-forking later.
* **Layered overlays on a read-only parent canon:** Powers safe "what-if" branches and spinoffs today, and authorized fan/co-author extensions later.
* **Portable, human-readable state:** All canonical records and outputs must be inspectable and portable (e.g., Markdown/JSON) so authors own their IP.

## 6. Three Strategic Traps to Avoid (Explicit Non-Goals)

1. **The AI Content Factory Trap:** Do not optimize the UX for "books generated per day," word-count velocity, or one-click pulp generation.
2. **The Enterprise Software Trap:** Do not let canonical integrity and revision management make the product feel like dry project-management or database software. Keep the experience creative, legible, and empowering.
3. **The Empty Marketplace Trap:** Do not build commercial licensing, royalty splits, multi-user community moderation, or storefronts during Act I.

## 7. Immediate Engineering Focus (Act I MVP)

Prioritize building a clean, modular core (CLI or lightweight local-first app) to validate with real series authors and delegated-creation workflows:

1. **Configurable World Schema:** Abstract any specific archetype into a loadable schema so any fictional world can be initialized or ingested.
2. **Automated Lore & Entity Graphing:** Compile structured world state (`Character_Bible`, timelines, relationships, and `K/B/I/U` snapshots) from either stage-gated planning or existing manuscripts/notes.
3. **Canonical Diagnostics & Telemetry:** Surface `[C]` violations, timeline contradictions, epistemic leaks, dropped Chekhov's guns, and pacing/POV imbalances.
4. **Revision & Version Intelligence (Semantic Diff):** Given Draft $V$ and Draft $V+1$, generate a structural changelog and **Ripple-Effect Impact Report** highlighting broken causal chains.
5. **Progress-Aware World Portal Export:** Compile a read-only, spoiler-gated static/web view of the world state keyed by book/chapter progress.
