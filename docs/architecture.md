# LoreLock — Technical Architecture

> **Status:** Phases 1–7 Implemented & Verified Locally (Ready for Live `GEMINI_API_KEY` & Cloud Run Deploy)  
> **Proposal Source:** `LoreLock_Gaming_3Slide_Deck.pptx` (Gemini 4 Sprints — Gaming Track)

---

## 1. Project Overview & Problem Statement

**LoreLock** is a **Deterministic World-State Knowledge Graph and Contradiction Firewall for Generative AI NPCs**, demonstrated through a playable noir detective mystery (*"The Midnight Study Murder"*) deployed on Google Cloud Run.

### Why Raw Generative AI NPCs Break Immersion
Unconstrained Large Language Models (LLMs) are brilliant at creative noir dialogue, but they behave like improvisational actors who **cannot take notes** and **want to be helpful**:

1. **Alibi & Timeline Drift:** Under questioning, an LLM often contradicts what it said 3–4 turns earlier (e.g., claiming to be in two rooms at the same timestamp).
2. **Omniscient Secret Leaks:** When developers place the shared mystery lore in a prompt, LLMs routinely reveal clues, rooms, or events a character never witnessed—even when instructed not to.
3. **Phantom World State:** Because the LLM is disconnected from game state, it can reference dead characters as alive, invent nonexistent keys/items, or break procedural quest prerequisites.

### Our Solution: The "Actor + Referee" (Neuro-Symbolic) Pattern
- **Google Gemini (Neural "Actor"):** Generates natural, atmospheric, in-character noir speech and assists with structured claim extraction and repair.
- **NetworkX + Python Rules (Symbolic "Referee"):** Stores the authoritative world truth, per-NPC knowledge, and NPC beliefs/cover stories, and deterministically validates every claim and world action before anything reaches the player or mutates the game world.
- **Contradiction Firewall:** Catches violations mathematically, feeds the exact violated rule back to Gemini for repair (max 2 retries), and falls back to a safe deterministic response if repair fails.

---

## 2. Three-Layer Temporal Knowledge Graph Architecture

In a detective game, **not every false statement is a hallucination**. Guilty suspects must be able to tell planned lies, and innocent suspects can hold sincere mistaken beliefs. To model this cleanly, LoreLock separates its NetworkX `MultiDiGraph` into **three distinct layers**:

### Layer 1: Authoritative World State (Ground Truth)
*What physically happened and what actually exists in the game world.*

- **Entities (Nodes):** `Character` (`id`, `name`, `role`, `status`: `alive` | `dead`, `death_time`, `personality`), `Location` (`id`, `name`, `is_locked`, `unlock_clue_id`), `Item` (`id`, `name`, `exists`), `Fact` / `Clue` (`id`, `summary`, `is_secret`, `discovered_by_player`), `Event` (`id`, `summary`, `timestamp`, `location_id`, `participant_ids`, `is_secret`).
- **Temporal & Structural Edges:**
  - `WAS_AT(character -> location, t_start, t_end)` — physical presence timeline
  - `POSSESSES(character -> item, t_start, t_end)` — inventory ownership over time
  - `LOCATED_IN(item -> location)` — physical placement of clues/items
  - `UNLOCKS(clue -> location)` — procedural progression prerequisites
  - `OCCURRED_AT(event -> location, timestamp)` & `PARTICIPATED_IN(character -> event, timestamp)` — timeline event anchors
- **Invariant:** **Only verified actions** that pass the Action Mutation Gate may modify Layer 1.

### Layer 2: NPC Knowledge (`KNOWS` — Epistemic Scope)
*What a specific character has genuinely witnessed, experienced, or been told by time `t`.*

- **Edge:** `KNOWS(npc_id -> fact_id, since_t, source)` (exported in `GraphSnapshot` as `knowledge_source` so edge provenance never collides with the serialized `source` node ID)
- **Example:** `KNOWS(dr_victor_hale -> fact_secret_arsenic_vial, since_t="21:55", source="witnessed")`. Arthur and Elena have **no** `KNOWS` edge to `fact_secret_arsenic_vial`.
- **Rule:** Even a lying character **cannot reveal a secret they do not know** (`knows(npc, fact, t) == False`).
- **Dynamic Updates:** Presenting a discovered clue to an NPC during interrogation adds a verified `KNOWS(npc, fact, since_t=game_time, source="disclosed_by_player")` edge via `ActionMutationGate`, updating the live graph visualizer.

### Layer 3: NPC Beliefs & Authorized Deception (`BELIEVES`, `AUTHORIZED_LIE`, `STATED_CLAIM`)
*What a character sincerely believes or deliberately wants the player to think.*

- **`BELIEVES(npc_id -> target_id)` (Mistaken or Sincere Beliefs):** Lets an NPC speak from a plausible misunderstanding without violating world integrity (e.g., `belief_elena_saw_arthur`: Elena genuinely believes she glimpsed Arthur near the `study` doorway between `22:05` and `22:15`, formed `since_t="22:10"`).
- **`AUTHORIZED_LIE(npc_id, claim_type, target, t_start, t_end, broken_by_clue_id)` (Intentional Narrative Deception):** A story-authored cover story a guilty or nervous suspect deliberately maintains until the player presents counter-evidence (e.g., `lie_hale_alibi_conservatory`: Dr. Hale claims he was in the `conservatory` from `[21:50, 22:18)`, even though Layer 1 records `wine_cellar [21:50, 22:05)` and `study [22:05, 22:18)`, until `fact_torn_prescription` breaks the cover).
- **`STATED_CLAIM(npc_id -> subject_id, turn_number, game_time)` (Session Statement Memory):** Tracks what the NPC has already asserted in earlier turns (including self-loop alibi claims where `npc_id == subject_id`) so they do not accidentally contradict their own alibi or cover story later.

### Temporal Representation & Interval Semantics (Implemented in Phase 2)
- **Canonical time format:** 24-hour `"HH:MM"` string (`"00:00"`–`"23:59"`), internally converted to integer minutes since midnight (`0`–`1439`) by `backend/app/graph/time_utils.py`.
- **Half-open intervals `[t_start, t_end)`:** Used by `WAS_AT`, `POSSESSES`, and `AUTHORIZED_LIE` (`t_end=None` denotes an open-ended ongoing state `[t_start, present)`). `t_start` is inclusive (`t >= t_start`) and `t_end` is exclusive (`t < t_end`). Adjacent intervals such as Elena moving from `conservatory [21:30, 22:00)` to `study [22:00, 22:05)` never collide at `"22:00"`.
- **Point-in-time knowledge acquisition:** `knows(npc_id, fact_id, game_time)` returns `True` iff a `KNOWS` edge exists with `since_t <= game_time` (inclusive).

### "The Midnight Study Murder" Authoritative Timeline (Seed Graph)

| Character | Role / Status | Authoritative `WAS_AT` Intervals (`[t_start, t_end)`) |
| :--- | :--- | :--- |
| **Lord Julian Vance** (`lord_vance`) | Victim — `dead` at `22:15` | `study [21:30, present)` (`t_end=None`) |
| **Arthur Pendelton** (`arthur_pendelton`) | Butler — `alive` | `kitchen [21:30, 22:20)`, `study [22:20, present)` (`t_end=None`) |
| **Elena Vance** (`elena_vance`) | Niece — `alive` | `conservatory [21:30, 22:00)`, `study [22:00, 22:05)`, `conservatory [22:05, present)` (`t_end=None`) |
| **Dr. Victor Hale** (`dr_victor_hale`) | Physician — `alive` | `conservatory [21:30, 21:50)`, `wine_cellar [21:50, 22:05)`, `study [22:05, 22:18)`, `conservatory [22:18, present)` (`t_end=None`) |

### Authorized Deception Safety Invariants (`register_authorized_lie`)
Every intentional cover story registered in Layer 3 is strictly validated against Layer 1 and Layer 2:
1. **Entity Existence:** `npc_id`, `subject_id`, `claimed_target_id` (and `broken_by_clue_id` if present) must exist in the graph.
2. **Vitality Safety:** A cover-story `alibi_location` cannot claim a dead character was at a different location after `death_time`.
3. **Secret-Disclosure Safety:** Every secret fact listed in `referenced_fact_ids` must already be known to `npc_id` at `t_start` (`knows(npc_id, fact_id, t_start) == True`).

### Session Storage Contract (Implemented in Phase 2)
`backend/app/sessions/store.py` defines `GameSession`, abstract `SessionStore` (`create_session`, `get_session`, `save_session`, `delete_session`, `reset_session`, `list_session_ids`), and thread-safe `InMemorySessionStore` with TTL expiration and LRU max-session eviction.

### How the Verifier Distinguishes Authorized Deception From Hallucination

| Claim Category | Graph Check | Verifier Verdict |
| :--- | :--- | :--- |
| Matches an active `AUTHORIZED_LIE` (cover story not yet broken) | Layer 3 | **ALLOWED** (`valid_authorized_deception`) |
| Matches an authored `BELIEVES` edge | Layer 3 | **ALLOWED** (`valid_npc_belief`) |
| Matches Layer 1 ground truth AND NPC has `KNOWS` access | Layer 1 + 2 | **ALLOWED** (`valid_truth`) |
| Contradicts Layer 1 or prior `STATED_CLAIM` with NO active `AUTHORIZED_LIE` / `BELIEVES` | Layer 1 + 3 | **BLOCKED** (`ALIBI_TIMELINE_VIOLATION` / contradiction) |
| References a secret where `KNOWS` is `False` | Layer 2 | **ALWAYS BLOCKED** (`UNAUTHORIZED_SECRET_DISCLOSURE`) |
| Breaks vitality, entity existence, inventory, or action prerequisites | Layer 1 | **ALWAYS BLOCKED** (hard invariant) |

---

## 3. Six Deterministic Python Verification Rules (Implemented in Phase 3)

All verification logic runs in pure, read-only deterministic Python against the NetworkX graph (`backend/app/verifier/rules.py`, orchestrated by `backend/app/verifier/engine.py`):

| Priority | Rule Code | Function | What It Checks |
| :---: | :--- | :--- | :--- |
| **1** | `NONEXISTENT_ENTITY_VIOLATION` | `check_entity_existence()` | Verifies every referenced `character`, `location`, `item` (`exists=True`), `fact`, and `event` ID exists with the right node type. |
| **2** | `UNAUTHORIZED_SECRET_DISCLOSURE` | `check_secret_disclosure()` | Checks every referenced secret `fact_id` against `knows(npc_id, fact_id, game_time)`. **NEVER overridden by `AUTHORIZED_LIE` or `BELIEVES`.** |
| **3** | `VITAL_STATE_VIOLATION` | `check_vital_state()` | Prevents claiming dead characters are alive, acting at/after `death_time`, or moving elsewhere after death. **NEVER overridden.** |
| **4** | `ALIBI_TIMELINE_VIOLATION` | `check_alibi_and_timeline()` | Checks intra-response conflicts, prior `STATED_CLAIM` continuity, authoritative `WAS_AT`, active `AUTHORIZED_LIE` within `[t_start, t_end)`, and valid `BELIEVES`. |
| **5** | `INVENTORY_OWNERSHIP_VIOLATION` | `check_inventory_ownership()` | Checks temporal `POSSESSES` and `LOCATED_IN` edges; honors an active `AUTHORIZED_LIE` only for the authored claim without altering real ownership. |
| **6** | `INVALID_WORLD_ACTION` | `check_world_actions()` | Validates prerequisites for `unlock_location`, `reveal_clue`, `grant_item`, `break_cover_story`, and `update_npc_knowledge`. |

### Verification Precedence & Explicit Statuses
Rules execute without short-circuiting so **multiple violations** are collected and returned in reproducible sorted order `(RULE_PRECEDENCE[rule_code], offending_claim, explanation)` with sequential IDs (`viol_001_...`, `viol_002_...`).

Returned `VerificationStatus` values:
- `valid_truth` — Matches authoritative Layer 1 ground truth (and `KNOWS` access).
- `valid_npc_belief` — Explained by an authored Layer 3 `BELIEVES` edge (does not alter Layer 1).
- `valid_authorized_deception` — Permitted by an active Layer 3 `AUTHORIZED_LIE` within its `[t_start, t_end)` scope (does not bypass secrets or vitality).
- `invalid_contradiction` — Ontology, vitality, timeline, prior-statement, or inventory violation.
- `unauthorized_secret_disclosure` — Reference to an unwitnessed secret fact.
- `invalid_action` — Failed prerequisite check on a proposed world mutation.

### Action Mutation Gate (`backend/app/verifier/action_gate.py`)
1. Immediately rejects any `VerificationResult` where `is_valid` is `False` (0 mutations).
2. Performs an **atomic dry-run** by deep-cloning `world` and validating + applying the entire batch sequentially on the clone.
3. Only if **every single action** passes dry-run validation are mutations committed to the real authoritative `TemporalWorldGraph`.

### Deterministic Safe Fallback (`backend/app/verifier/fallback.py`)
When verification fails, `generate_safe_fallback()` deterministically selects an in-character, graph-grounded response keyed by the highest-precedence `RuleCode` (never inventing facts or leaking hidden secrets).

---

## 4. Limitations of Lexical / Keyword Checking

Simple keyword or regex matching over raw NPC dialogue **cannot guarantee complete natural-language contradiction detection**. Known failure modes include:

- **Paraphrasing Blind Spots:** An LLM can leak `secret_arsenic_vial` by saying *"the bitter white powder behind the vintage bottles downstairs"* without ever using the words `"arsenic"` or `"vial"`.
- **Negation False Positives:** If a player asks *"Where did you hide the arsenic vial?"* and an innocent NPC accurately replies *"I have never heard of any arsenic vial!"*, naive keyword matching falsely flags a valid denial as a secret leak.
- **Temporal & Semantic Ambiguity:** Natural-language expressions like *"just before ten"* or *"after he stopped breathing"* cannot be reliably verified by string matching alone.

**MVP Strategy (Honest & Rigorous):** Rather than pretending keyword matching solves NLU, LoreLock prioritizes:
1. **Structured Claim Extraction** via Pydantic schemas grounded in explicit entity and fact IDs (`character_id`, `location_id`, `item_id`, `fact_id`).
2. **Deterministic Python Rule Verification** over those structured claims and proposed actions.
3. **Deterministic Safe Fallback Responses** when automated repair cannot produce a clean, verified output.

---

## 5. Complete 7-Stage Verification & Automatic Repair Pipeline

Every LoreLock interrogation turn executes this pipeline:

1. **Gemini Draft:** Generate an in-character noir response using only the NPC's scoped visibility slice (`KNOWS` + `BELIEVES` + active `AUTHORIZED_LIE` + prior `STATED_CLAIM`).
2. **Structured Claim Extraction:** Extract structured assertions (explicit entity/fact/location/item IDs, timestamps, statuses, ownership, and `proposed_actions`) using Pydantic-backed Gemini Structured Outputs.
3. **Python Verification:** Run all 6 deterministic Python rule checkers against the 3-layer NetworkX graph.
   - If **0 violations**: commit *only* approved `proposed_actions` via the Action Mutation Gate and return the **Approved Response**.
4. **Violation Feedback:** If violations exist and `repair_attempts < 2`, package structured feedback (`rule_code`, `offending_claim`, `ground_truth_constraint`).
5. **Gemini Repair:** Call Gemini to rewrite only the violating parts while preserving noir tone and any authorized cover story.
6. **Python Re-Verification:** Re-run **Step 2 (Structured Claim Extraction)** and **Step 3 (Python Verification)** on the repaired draft. Repeat up to `MAX_REPAIR_ATTEMPTS = 2`.
7. **Approved Response OR Deterministic Fallback:** If still violating after 2 repair attempts, apply **zero** graph mutations and return a deterministic, graph-grounded safe fallback response.

Full traceability (original draft, extracted claims, violations caught, repair attempts `0–2`, fallback flag, and measured latency) is returned for inspection in the UI.

---

## 6. Fair Raw Gemini vs. LoreLock Benchmark Architecture

To guarantee an honest, judge-credible A/B comparison:

- **Identical Inputs:** Both modes receive the exact same player question, prior conversation history, Gemini model (`GEMINI_MODEL`), sampling parameters (same temperature), and equivalent authoritative game-state information (characters, timeline, rooms, items, vitality, and the suspect's role/cover story).
- **Two Selectable Comparison Modes (`ComparisonBenchmarkRunner`):**
  - **`complete_system` (Primary — Shared Lore vs. Epistemic Graph + Verifier):** Contrasts a prompt-only Raw Gemini baseline (given shared mystery lore + natural-language guardrails) against LoreLock's `get_npc_visible_world()` epistemic graph scoping + 6-rule deterministic verifier + constrained repair loop.
  - **`controlled_same_context` (Ablation — Identical Epistemic Context):** Gives both Mode A and Mode B the exact same graph-filtered NPC context slice so judges can isolate the contribution of the 6-rule verifier + repair loop alone.
- **Identical Read-Only Evaluation:** Both Raw Gemini's output and LoreLock's draft/final outputs are evaluated by the **exact same Structured Claim Extractor + Python Verifier** (read-only for Raw Gemini).
- **Real Telemetry Only (No Fabricated Statistics):** The backend records only actual observed runtime data: model response text, extracted claims, exact violations triggered, repair attempts (`0`, `1`, or `2`), fallback usage (`true`/`false`), and wall-clock latency (`ms`).

### Interactive Forensic React Caseboard (`frontend/src/`)
The Phase 6 React + Vite UI exposes every symbolic and neural layer interactively under a dual **Gaslight Noir** (`[data-theme="noir"]`) and **Archival Vellum** (`[data-theme="vellum"]`) theme system:
- **`App.jsx`:** 3-column forensic caseboard with 3-milestone investigation stepper, SVG suspect cameos, room scene-object inspection chips, 4 preset contradiction bait buttons, and rain/theme controls.
- **`ManorBlueprint.jsx`:** Interactive 4-wing SVG manor floorplan (`WING-NW` Study, `WING-NE` Conservatory, `WING-SW` Kitchen, `VAULT-SE` Wine Cellar) with live occupant monograms, vault corridor unlock state, click-to-focus, and double-click forensic sweep beam.
- **`FirewallPipelineStrip.jsx`:** 5-stage telemetry strip (`01 Epistemic Slice` → `05 Repair / Gate`) with clickable per-stage runtime inspection.
- **`DialogueFeed.jsx`:** Stenographer's ledger with per-suspect filtering, `Expand All Traces`, and strike-through draft-vs-verified diff boxes.
- **`GraphVisualizer.jsx`:** Kinetic 3-layer SVG canvas with temporal murder-night scrubber (`ALL TIMES`, `21:30`–`22:30`) updating both active temporal edges and character vitality across `death_time`, pointer-captured pan/zoom and draggable nodes, perimeter-trimmed directional arrowheads, cubic Bezier self-loops for `STATED_CLAIM` edges, and spoiler-safe redaction (`SEC?`, `EVT?`, `ITEM?`).
- **`ContradictionDashboard.jsx`:** SVG radial violation-rate vs. leak-rate gauges, 13 runtime telemetry tiles, and live 4-scenario suite runner.

---

## 7. Cloud Run Single-Container Deployment & Session Persistence Limitations

### Single-Container Strategy
A multi-stage `Dockerfile` compiles the React frontend (`frontend/dist`) and bundles it into the FastAPI Python container on port `8080`. FastAPI serves both `/api/*` and the static React SPA from one Google Cloud Run service—zero cross-origin (CORS) issues in production and a single `gcloud run deploy`.

### Independent Sessions (`SessionStore` Interface)
Each player/judge gets an independent `session_id` (UUID) with an isolated copy of the 3-layer NetworkX graph, statement history, and telemetry log, plus a **Reset Mystery** action.

### Limitations of In-Memory NetworkX Graphs on Cloud Run
For the initial hackathon prototype, `InMemorySessionStore` (bounded by `MAX_IN_MEMORY_SESSIONS` and `SESSION_TTL_MINUTES`) is intentionally simple and fast, **with three documented limitations**:

1. **Horizontal Scaling Split:** If Cloud Run spins up more than one container instance, requests for the same `session_id` can hit an instance whose RAM does not hold that session's graph.
2. **Scale-to-Zero & Restarts:** When Cloud Run scales idle containers to zero or redeploys, all in-memory sessions are wiped.
3. **Process Memory Bounds:** Unbounded session storage would consume container RAM until OOM; TTL eviction and a max-session cap mitigate this.

### Hackathon Mitigation & Migration Path to Firestore
- **MVP Cloud Run Deployment:** Deploy with `--max-instances=1` (and optionally `--min-instances=1` during live judging) so all judge traffic reaches a single warm container with consistent sessions and fast responses.
- **Drop-in Persistent Migration:** All routes interact with the abstract `SessionStore` interface (`create_session`, `get_session`, `save_session`, `delete_session`, `reset_session`, `list_session_ids`). Because `TemporalWorldGraph.to_snapshot()` exports typed JSON via Pydantic (`GraphSnapshot`), migrating to **Google Cloud Firestore** (or Redis) later requires only adding a `FirestoreSessionStore` implementation under `sessions/{session_id}` without modifying the verifier, NPC pipeline, or API routes.

---

## 8. Implementation Roadmap (MVP-First)

| Phase | Focus | Status |
| :--- | :--- | :--- |
| **Phase 1** | Repository setup, `.venv`, FastAPI `/health`, and 4 core docs | **Completed** |
| **Phase 2** | 3-Layer NetworkX Temporal Knowledge Graph, mystery seed, `SessionStore` interface | **Completed** |
| **Phase 3** | 6 deterministic Python verification rules, Action Mutation Gate, safe fallback + `pytest` | **Completed** |
| **Phase 4** | Gemini `google-genai` integration, `NpcContextBuilder`, `ClaimExtractor`, 7-stage Repair Loop | **Completed** |
| **Phase 5** | Fair Raw vs. LoreLock runner (`complete_system` + `controlled_same_context`), telemetry, FastAPI REST API | **Completed** |
| **Phase 6** | Gaslight Noir / Archival Vellum React Detective UI (`ManorBlueprint`, `FirewallPipelineStrip`, `DialogueFeed`, `GraphVisualizer` with Temporal Scrubber & Draggable Nodes, `ContradictionDashboard`) | **Completed** |
| **Phase 7** | Single-container SPA hosting, multi-stage `Dockerfile`, `.dockerignore`, `deploy_cloud_run.ps1` | **Completed (Local Build; Cloud Deploy awaits `gcloud` + credentials)** |
