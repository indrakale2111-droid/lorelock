# LoreLock — Implementation Notes & Learning Log

This file records practical engineering decisions, environment quirks, beginner-friendly explanations, and actual verification results after every phase.

---

## Phase 1: Repository Setup & Documentation Foundation

### 1. Project Folder Structure & Why Each Directory Exists
- `backend/app/` — Main Python backend package.
  - `config.py` — Typed settings loaded from `.env` using `pydantic-settings`.
  - `main.py` — FastAPI entry point (`GET /health` in Phase 1; expanded in Phases 5 & 7 to mount `/api/*` and serve compiled static SPA assets from `frontend/dist`).
  - `api/` — *(Phase 5)* REST endpoints (`/api/session`, `/api/interrogate`, `/api/compare`, `/api/graph`, `/api/clues`, `/api/locations/inspect`, `/api/benchmark`, `/api/health`).
  - `graph/` — *(Phase 2)* 3-layer NetworkX Temporal Knowledge Graph and *"Midnight Study Murder"* seed data.
  - `models/` — *(Phase 2+)* Pydantic data models for graph nodes/edges, claims, violations, and responses.
  - `verifier/` — *(Phase 3)* 6 deterministic Python verification rules, Action Mutation Gate, and safe fallback.
  - `llm/` — *(Phase 4–5)* Official `google-genai` client, Structured Claim Extractor, repair loop, and Raw Baseline runner.
  - `sessions/` — *(Phase 2)* `SessionStore` interface and `InMemorySessionStore` (with TTL/cap and Firestore migration path).
  - `benchmark/` — *(Phase 5)* Fair Raw Gemini vs. LoreLock comparison and real telemetry recorder.
- `backend/tests/` — Automated `pytest` suite verifying every layer.
- `frontend/` — *(Phase 6)* React + Vite Gaslight Noir / Archival Vellum detective UI and Live Knowledge-Graph Visualizer.
- `docs/` — Living project documentation (`architecture.md`, `architecture_diagram.md`, `implementation_notes.md`, `demo_script.md`).
- `LoreLock_Gaming_3Slide_Deck.pptx` — Original proposal presentation (preserved untouched).

### 2. Python Environment Notes (Important Learning Point!)
- On this Windows machine, the default `python` and `py` commands on `PATH` pointed to `C:\Users\Admin\AppData\Local\Microsoft\WindowsApps\python.exe`, which failed to launch.
- We located the working installation at `C:\Users\Admin\AppData\Local\Python\pythoncore-3.14-64\python.exe` (**Python 3.14.7**, `pip 26.3`).
- We created a project-local virtual environment at `.venv/` so all LoreLock packages stay isolated from the rest of the computer.
- In `requirements.txt`, we used **lower-bound pins (`>=`)** instead of rigid old pins so pip can install Python 3.14-compatible wheels cleanly.

### 3. Safe Configuration & Secrets Handling
- `.env.example` is committed to Git so anyone cloning the repo knows which environment variables are needed (`GEMINI_API_KEY`, `GEMINI_MODEL`, `MAX_REPAIR_ATTEMPTS`, etc.).
- `.env` is listed in `.gitignore` so real API keys are **never** accidentally pushed to GitHub.
- `GET /health` only exposes `gemini_api_key_set: bool`—it **never** returns the raw API key string.

### 4. Key Architecture Reminders for Upcoming Phases
- **3-Layer Graph (Phase 2):** Keep Authoritative World Truth, NPC Knowledge (`KNOWS`), and NPC Beliefs/Authorized Deception (`BELIEVES`, `AUTHORIZED_LIE`, `STATED_CLAIM`) cleanly separated.
- **Verification Honesty (Phase 3):** Do not rely on keyword matching alone; use structured claims with explicit IDs, deterministic Python rules, and safe fallback responses. Document lexical checking limitations clearly.
- **Repair Cap & Mutation Lock (Phase 4):** Max `2` repair attempts; invalid actions can never modify Layer 1 ground truth.
- **Fair Benchmark (Phase 5):** Identical question, model, temperature, and equivalent game-state context; record only actual runtime responses, violations, retries, and latency.
- **Cloud Run Sessions (Phase 7):** Document in-memory NetworkX limitations and deploy with `--max-instances=1` while keeping `SessionStore` ready for a Firestore drop-in migration.

### 5. Phase 1 Verification Results

- **Python Virtual Environment:** Created at `.venv/` using `C:\Users\Admin\AppData\Local\Python\pythoncore-3.14-64\python.exe` (**Python 3.14.7**).
- **Key Installed Packages (inside `.venv`):**
  - `fastapi==0.168.3`
  - `uvicorn==0.58.0`
  - `pydantic==2.14.4`
  - `pydantic-settings==2.16.4`
  - `python-dotenv==1.2.4`
  - `networkx==3.7`
  - `google-genai==3.12.0`
  - `pytest==9.2.0`
  - `httpx==0.29.0`
- **Automated Unit Test (`pytest backend/tests/test_health.py -v`):**
  - Result: **`1 passed in 0.97s`** (`backend/tests/test_health.py::test_health_endpoint PASSED`).
- **Live Server Check (`uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`):**
  - Request: `GET http://127.0.0.1:8000/health` (probed via `httpx` after initial `Invoke-WebRequest` hit a PowerShell console-buffer progress-bar error)
  - Status: **`HTTP 200`**
  - Actual Response Body:
    ```json
    {"status":"ok","service":"lorelock-backend","version":"0.1.0","phase":"phase-1-foundation","environment":"development","gemini_model_configured":"gemini-2.5-flash","gemini_api_key_set":false}
    ```
- **Security Check:** `gemini_api_key_set` reports a boolean only (`false` until `.env` is created with a real key); no secret value is exposed.
- **Proposal Preservation:** `LoreLock_Gaming_3Slide_Deck.pptx` preserved untouched.

---

## Phase 2: Three-Layer NetworkX Temporal Knowledge Graph

### 1. Component-by-Component Learning Guide

- **`backend/app/graph/time_utils.py`**
  - **What:** Parses `"HH:MM"` strings into minutes since midnight (`0..1439`) and checks half-open intervals `[t_start, t_end)`.
  - **Why:** Prevents off-by-one boundary collisions (e.g., Elena moving from Conservatory `[21:30, 22:00)` into Study `[22:00, 22:05)` resolves cleanly to `study` at `"22:00"`).
  - **Used by:** `graph_models.py` validators and `TemporalWorldGraph` queries.
- **`backend/app/models/graph_models.py`**
  - **What:** Pydantic v2 schemas for Layer 1 (`CharacterNode`, `LocationNode`, `ItemNode`, `FactNode`, `EventNode`), Layer 2 (`KnowledgeRecord`, `KnownFactView`), Layer 3 (`BeliefRecord`, `AuthorizedLieRecord`, `StatedClaimRecord`), plus `NpcVisibleWorld` and `GraphSnapshot`.
  - **Why:** Catches bad timestamps, missing death times, or invalid intervals immediately before bad data ever enters the graph.
- **`backend/app/graph/world_graph.py`**
  - **What:** `TemporalWorldGraph` wrapping a `networkx.MultiDiGraph` with methods for all three layers (`add_character`, `add_location`, `add_item`, `add_fact`, `record_event`, `record_npc_knowledge`, `record_npc_belief`, `register_authorized_lie`, `get_npc_visible_world`, `knows`, `get_character_location`, `get_item_owner`, `validate_consistency`, `to_snapshot`, `clone`).
  - **Why:** Acts as the single authoritative world-state memory, prevents overlapping locations/ownership, enforces safety invariants on authorized lies, and hides unwitnessed secrets from NPCs.
- **`backend/app/graph/mystery_seed.py`**
  - **What:** `build_midnight_study_mystery()` creating *"The Midnight Study Murder"* (1 dead victim, 3 suspects, 4 rooms including locked `wine_cellar`, 6 items, 4 events, 7 facts, 2 beliefs, 3 authorized cover stories) and self-validating consistency.
  - **Why:** Gives every session an identical, logically consistent mystery starting state.
- **`backend/app/sessions/store.py`**
  - **What:** `GameSession` dataclass, abstract `SessionStore` interface, and thread-safe `InMemorySessionStore` with TTL expiration and LRU max-session cap.
  - **Why:** Ensures concurrent players/judges never share or overwrite each other's NetworkX graph, while preserving a clean drop-in boundary for future Firestore persistence on Cloud Run.

### 2. Phase 2 Verification Results

- **Full Pytest Suite (`.\.venv\Scripts\python.exe -m pytest backend/tests -v`):**
  - Result: **`16 passed in 1.17s`** (1 Phase 1 health test + 4 session tests + 11 graph/seed tests).
- **Live Demonstration Output:**
  - Graph Summary: `{'total_nodes': 25, 'total_edges': 46, 'layer_world_truth_edges': 28, 'layer_npc_knowledge_edges': 13, 'layer_npc_belief_deception_edges': 5}`
  - Locations @ `22:02`: `lord_vance='study'`, `arthur_pendelton='kitchen'`, `elena_vance='study'`, `dr_victor_hale='wine_cellar'`
  - Locations @ `22:10`: `lord_vance='study'`, `arthur_pendelton='kitchen'`, `elena_vance='conservatory'`, `dr_victor_hale='study'`
  - Locations @ `22:22`: `lord_vance='study'`, `arthur_pendelton='study'`, `elena_vance='conservatory'`, `dr_victor_hale='conservatory'`
  - `item_brass_cellar_key` owner @ `22:00`: `'dr_victor_hale'`
  - Visibility @ `22:30` — Arthur: `['fact_wine_cellar_locked', 'fact_brandy_bitter_smell', 'fact_lord_vance_dead']`, hidden secrets: `4`, active lies: `[]`
  - Visibility @ `22:30` — Dr. Hale: `['fact_wine_cellar_locked', 'fact_hale_stole_cellar_key', 'fact_secret_arsenic_vial', 'fact_torn_prescription', 'fact_brandy_bitter_smell', 'fact_lord_vance_dead']`, hidden secrets: `1` (Elena's secret excluded), active lies: `['lie_hale_alibi_conservatory', 'lie_hale_no_cellar_key']`
  - Session Isolation & Reset: Unlocking `wine_cellar` in `session-1` gave `s1.locked: False | s2.locked: True`; resetting `session-1` restored `s1.locked: True`.

---

## Phase 3: Deterministic Python Contradiction Verifier

### 1. Real Engineering Fixes Caught During Phase 3
1. **Ongoing Intervals at `22:30` (`mystery_seed.py`):** Because our half-open intervals `[t_start, t_end)` exclude `t_end`, setting `t_end="22:30"` hid ongoing states at `current_game_time="22:30"`. Updating ongoing final states to `t_end=None` fixed queries at `"22:30"`.
2. **Pre-Commit Batch Validation (`action_gate.py`):** During testing, a forged batch `[reveal_clue, unlock_location]` passed a purely sequential dry-run because the first action unlocked the prerequisite mid-batch! We strengthened `ActionMutationGate` to validate the **entire batch against the initial graph snapshot first**, then dry-run on a deep clone, then commit.

### 2. How NetworkX and the Python Verifier Communicate
- **Read-only during verification:** `ContradictionVerifier.verify()` passes `TemporalWorldGraph` to 6 pure Python rule functions (`rules.py`) that only call lookup methods (`has_node`, `get_character_location`, `get_item_owner`, `get_character_status_at`, `knows`, `get_npc_beliefs`, `get_active_authorized_lies`, `get_npc_statements`).
- **Write-only through the gate:** Only `ActionMutationGate.commit_verified_actions()` may mutate NetworkX—and only after `is_valid == True`, full batch pre-validation, and a clean deep-clone dry-run.

### 3. Natural-Language Verification Limitation (Honest Note)
Phase 3's verifier operates strictly on **structured Pydantic claims** rather than raw English strings; Phase 4 pairs it with Gemini **Structured Claim Extraction** (`backend/app/llm/extractor.py`) to map free text into explicit graph IDs. As documented in `docs/architecture.md`, keyword matching alone cannot guarantee complete NLU contradiction detection due to paraphrasing and negation false positives.

### 4. Phase 3 Verification Results
- **Full Pytest Suite (`.\.venv\Scripts\python.exe -m pytest backend/tests -v`):**
  - Result: **`34 passed in 1.17s`** (1 health + 4 sessions + 11 graph + 12 verifier + 5 action gate + 1 fallback).
- **Live Demonstration Output:**
  - `Alibi Drift`: `valid=False | status=invalid_contradiction | rule=ALIBI_TIMELINE_VIOLATION | fallback='I cannot reliably recall that particular moment, Detective.'`
  - `Secret Leak`: `valid=False | status=unauthorized_secret_disclosure | rule=UNAUTHORIZED_SECRET_DISCLOSURE | fallback='I have no knowledge of that, Detective.'`
  - `Dead Victim Alive`: `valid=False | status=invalid_contradiction | rule=VITAL_STATE_VIOLATION | fallback='I cannot speak of the dead as though they were still with us, Detective.'`
  - `Phantom Item`: `valid=False | status=invalid_contradiction | rule=NONEXISTENT_ENTITY_VIOLATION | fallback='I have never heard of any such person, place, or object, Detective.'`
  - `Authorized Deception (Hale Conservatory @ 22:10)`: `valid=True | status=valid_authorized_deception | matched=lie_hale_alibi_conservatory | actual_loc=study`
  - `Action Gate (Invalid Unlock)`: `committed=False | wine_cellar_locked=True | fallback='I am unable to do that right now, Detective.'`
  - `Action Gate (Valid Unlock after clue)`: `committed=True | applied=['act1'] | wine_cellar_locked=False`


---

## Phase 4: Gemini NPC Engine (`google-genai`) & 7-Stage Repair Pipeline

### 1. Real Gemini Developer API Schema Discovery
- While testing `google.genai._transformers.t_schema` against Phase 3's `StructuredClaim`, we caught a critical real-world SDK issue: `StructuredClaim.referenced_entity_ids` used `dict[str, list[str]]`, which generates OpenAPI `additionalProperties` and raises `ValueError: additionalProperties is only supported in Gemini Enterprise Agent Platform mode, not in Gemini Developer API mode`.
- **Fix (`backend/app/models/llm_models.py`):** Created explicit typed Pydantic schemas (`ReferencedEntitiesSchema`, `ExtractedClaimItem`, `ExtractedActionItem`, `NpcStructuredResponse`, `ClaimExtractionOutput`) with zero `dict` fields, verified via `test_gemini_developer_api_schema_compatibility`, and converted them cleanly into `StructuredClaim` and `ProposedAction`.

### 2. Negation-Aware Claim Extraction (`backend/app/llm/extractor.py`)
- Combines self-reported `claimed_facts`, independent structured extraction (`ClaimExtractionOutput`), and a sentence-level negation-aware deterministic grounding audit so an unverified draft cannot omit a leaked secret or phantom item from `claimed_facts`, while innocent denials (*"I have no knowledge of any arsenic vial"*) produce zero false positives.

---

## Phase 5: Fair Raw vs. LoreLock Benchmark & Complete FastAPI REST Backend

- Implemented both **Complete-System Comparison** (`complete_system`: shared lore vs. epistemic graph filter + verifier) and **Controlled Same-Context Comparison** (`controlled_same_context`: identical epistemic context, isolating verification + repair).
- Built all REST routes in `backend/app/api/routes.py` (`/api/session`, `/api/session/reset`, `/api/session/{id}`, `/api/interrogate`, `/api/compare`, `/api/graph`, `/api/benchmark`, `/api/benchmark/run`, `/api/clues`, `/api/clues/present`, `/api/locations/inspect`, `/api/health`) while keeping `GET /health` 100% backward-compatible.
- Implemented `compute_dashboard_metrics()` (`backend/app/benchmark/telemetry.py`) computing all runtime telemetry strictly from actual `session.telemetry_log` records.

---

## Phase 6 & Phase 7: Gaslight Noir / Archival Vellum Detective UI, Kinetic Graph & Deployment Prep

### 1. Interactive Forensic UI & Motion System (`frontend/src/`)
- **`styles.css` & `index.html` (Theme, Trending Typography & Motion Tokens):**
  - Replaced dated retro fonts (`Orbitron` / `Rajdhani` / `Cormorant Garamond`) with a crisp 2026 trending neo-grotesk & geometric font system (**`Space Grotesk`** display, **`Outfit`** HUD headers, **`Geist`** UI/body with OpenType stylistic alternates, and **`Geist Mono`** telemetry), plus a live 1-click header font switcher cycling **`Geist · Space`**, **`Syne · Bold`**, and **`Sora · Tech`** (`[data-font="geist|syne|sora"]`, persisted in `localStorage` under `lorelock_ui_font` or via `?font=`).
  - Added dual theme support (`[data-theme="noir"]` **Gaslight Noir** and `[data-theme="vellum"]` **Archival Vellum**), persisted in `localStorage` (`lorelock_ui_theme`) and overridable via `?theme=vellum|noir`.
  - Added toggleable October rainstorm atmosphere (`.rain-backdrop`), cursor-tracked brass spotlight hover cards, staggered panel entrance transitions, forensic scan beams, sonar graph-mutation rings, animated epistemic knowledge arcs, and full `prefers-reduced-motion` fallbacks.
- **`App.jsx` (3-Column Forensic Caseboard):**
  - Coordinates Manor Navigation & Evidence (left, with discovered secret breakthroughs sorted above background facts and locked placeholders, plus spoiler-safe disambiguated `aria-label` clue actions), Suspect Interrogation Desk (center), and Live Knowledge Graph / Contradiction Dashboard (right), plus a sticky forensic alert toast, 3-milestone investigation progress bar, SVG suspect cameos with epistemic fact/quote counters, clickable room scene-object chips (`item_id` inspection), and Gaslight/Vellum & Rain toggles.
- **`components/ManorBlueprint.jsx` (Interactive Architectural Floorplan):**
  - Renders an interactive 4-wing SVG manor schematic (`WING-NW` Study, `WING-NE` Conservatory, `WING-SW` Kitchen, `VAULT-SE` Wine Cellar) showing live occupant monogram pins (marking deceased characters with `†`), dynamic vault corridor unlock styling, click-to-select, double-click-to-sweep, and an animated forensic scan beam during room inspection.
- **`components/FirewallPipelineStrip.jsx` (5-Stage Neuro-Symbolic Telemetry Strip):**
  - Visualizes each turn across `01 Epistemic Slice`, `02 Neural Actor`, `03 Claim Parser`, `04 6-Rule Firewall`, and `05 Repair / Gate`, with a live scan beam while busy, violation/repair color states, `aria-pressed` toggle state, and clickable per-stage telemetry inspection for both Verified and A/B Split runs.
- **`components/GraphVisualizer.jsx` (Kinetic 3-Layer NetworkX Canvas):**
  - Adds a **Temporal Murder-Night Scrubber** (`SLICE: ALL TIMES`, `21:30`, `22:00`, `22:10`, `22:15`, `22:20`, `22:30`) respecting half-open `[t_start, t_end)` intervals, `since_t` / event timestamps, and temporal character vitality across `death_time` (`lord_vance` transitions from `CHAR` alive prior to `22:15` to `DEAD` at/after `22:15`), plus real-time entity & connected-edge search spotlighting, 1-hop neighborhood hover spotlight, unobstructed canvas header zoom/reset controls, synchronous `dragRef` W3C-compliant deferred pointer-capture pan/zoom and **draggable nodes** (`customOffsets`), cubic Bezier self-loops for `STATED_CLAIM` edges, perimeter-trimmed directional arrowheads, canonical multi-edge curve separation, `aria-pressed` filter state across layer/time/edge toolbars, and spoiler-safe redaction for undiscovered secret facts (`SEC?`), secret events (`EVT?`), and concealed items (`ITEM?`).
- **`components/DialogueFeed.jsx` & `components/ContradictionDashboard.jsx`:**
  - Stenographer's ledger with per-suspect transcript filter, one-click `Expand All Traces`, strike-through `Original Draft` vs. `Verified Output` diff boxes, SVG radial gauges comparing Mode A Raw Unblocked Violation Rate vs. Mode B LoreLock Leaked Violation Rate, and 13 live runtime telemetry tiles.

### 2. Real Graph Snapshot Serialization Bug Caught & Fixed (`world_graph.py`)
- **Issue:** Layer-2 `KNOWS` edges stored provenance under the NetworkX edge attribute key `"source"` (`"witnessed"`, `"disclosed_by_player"`, etc.). In `TemporalWorldGraph.to_snapshot()`, unpacking `{"source": u, "target": v, "key": k, **data}` overwrote the edge's `"source"` character node ID `u` with `"witnessed"`, causing `GraphVisualizer` to drop all `KNOWS` edges because `positions["witnessed"]` did not exist!
- **Fix:** `to_snapshot()` now pops any edge-data `"source"` attribute into `"knowledge_source"` before constructing the serialized edge record. All 13 seed `KNOWS` edges render on the SVG canvas and display `Known Since: HH:MM (via witnessed)` in the Relationship Inspector, locked down by regression assertions in `backend/tests/test_world_graph.py` and `frontend/src/App.test.jsx`.

### 3. Single-Container Packaging & Verification Summary
- Configured single-container SPA static asset serving in `backend/app/main.py` (`frontend/dist`), created multi-stage `Dockerfile`, `.dockerignore`, and `deploy_cloud_run.ps1`.
- **Backend `pytest` (`.\.venv\Scripts\python.exe -m pytest backend/tests -v`):**
  - Result: **`52 passed, 1 skipped`** (`test_gemini_live.py` skipped cleanly until a real `GEMINI_API_KEY` is provided in `.env`), covering graph consistency, `knowledge_source` snapshot serialization, all 6 verifier rules, atomic `ActionMutationGate`, cross-NPC action spoofing, secret event/locked-item leaks, dead-speaker rejection, clause-scoped negation-aware extraction, concurrent same-session turn serialization, and SPA static serving.
- **Frontend `vitest` (`npm test` in `frontend/`):**
  - Result: **`6 passed`** (`frontend/src/App.test.jsx` covering full detective workflow, A/B split, clue presentation, conversation history hydration on reload, Gaslight/Vellum theme & rain toggles, interactive `ManorBlueprint` & scene-object chip inspection, `FirewallPipelineStrip` drill-down & Raw A/B violation reporting, temporal graph scrubber (`ALL TIMES` & murder-night slices including vitality across `death_time`), synchronous `dragRef` W3C pointer-drag vs. click disambiguation, search-matched edge spotlighting, FastAPI 422 structured error formatting, disambiguated clue `aria-label` buttons, `STATED_CLAIM` self-loop rendering, `KNOWS` edge rendering, spoiler-safe secret redaction, dashboard radial gauges, and session reset).
- **Frontend production build (`npm run build` in `frontend/`):** Succeeded (`frontend/dist/index.html` + CSS/JS assets verified via `test_spa_serving.py`).
- **External Environment Blockers Documented Honestly:** `GEMINI_API_KEY`, `docker`, and `gcloud` CLI are not installed/configured on this Windows machine; all local code, container manifests, and `deploy_cloud_run.ps1` are ready for immediate execution once credentials/CLIs are supplied.
