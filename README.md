# LORELOCK

**Deterministic World-State Knowledge Graph & Contradiction Firewall for Generative AI NPCs**

> **Core Principle:** `GEMINI GENERATES. NETWORKX REMEMBERS. PYTHON VERIFIES.`

LoreLock is a neuro-symbolic AI game engine and playable 1920s noir murder mystery (*"The Midnight Study Murder"*). It pairs **Google Gemini** (`google-genai` SDK) as the expressive neural actor with a **3-Layer NetworkX Temporal Knowledge Graph** and a **6-Rule Deterministic Python Contradiction Verifier** as the authoritative symbolic referee.

---

## 1. Project Objective

Enable Generative AI game characters (NPCs) to improvise rich, dynamic dialogue **without ever breaking world continuity, leaking unwitnessed plot secrets, resurrecting dead characters, inventing phantom items, or executing unauthorized world mutations**.

---

## 2. Problem Statement

Unconstrained LLM-powered NPCs routinely break narrative games within 3–4 turns:

1. **Alibi & Timeline Drift:** Suspects contradict their own earlier statements or claim to be in two rooms at once.
2. **Omniscient Secret Leaks:** Prompting an LLM with shared story lore causes characters to accidentally reveal secrets they never witnessed.
3. **Vitality Contradictions:** Treating deceased characters as alive or capable of acting after their time of death.
4. **Phantom World State:** Hallucinating nonexistent keys, rooms, or characters to satisfy player presuppositions.
5. **Broken Quest Prerequisites:** Performing impossible world actions (such as unlocking sealed rooms before prerequisite clues are discovered).

---

## 3. Solution Architecture

LoreLock separates neural dialogue generation from symbolic world truth across **three graph layers** and a **7-stage verification & repair firewall**:

### Three-Layer Temporal Knowledge Graph (`TemporalWorldGraph`)
- **Layer 1 — Authoritative World Truth (`world_truth`):** Typed `character`, `location`, `item`, `fact`, and `event` nodes with half-open `[t_start, t_end)` temporal `WAS_AT` and `POSSESSES` intervals, `LOCATED_IN` placement, and `UNLOCKS` prerequisites.
- **Layer 2 — Epistemic Visibility (`npc_knowledge`):** Per-NPC `KNOWS(npc_id -> fact_id, since_t, source)` edges. Unwitnessed secrets are completely excluded from an NPC's prompt context.
- **Layer 3 — Beliefs & Authorized Deception (`npc_belief_deception`):** Distinguishes hallucinations from story-authored `AUTHORIZED_LIE` cover stories (active until broken by specific counter-evidence), sincere `BELIEVES` observations, and cross-turn `STATED_CLAIM` memory.

### Six Deterministic Python Verification Rules (`ContradictionVerifier`)
1. `NONEXISTENT_ENTITY_VIOLATION` — Rejects phantom characters, items, locations, facts, and events.
2. `UNAUTHORIZED_SECRET_DISCLOSURE` — Enforces `knows(npc_id, fact_id, game_time)` (**never** bypassed by lies or beliefs).
3. `VITAL_STATE_VIOLATION` — Prevents treating dead characters as alive or acting at/after `death_time` (**never** bypassed).
4. `ALIBI_TIMELINE_VIOLATION` — Validates location claims against `STATED_CLAIM` history, `WAS_AT` truth, active `AUTHORIZED_LIE` windows, and `BELIEVES`.
5. `INVENTORY_OWNERSHIP_VIOLATION` — Validates temporal `POSSESSES` and `LOCATED_IN` relationships.
6. `INVALID_WORLD_ACTION` — Validates `unlock_location`, `reveal_clue`, `grant_item`, `break_cover_story`, and `update_npc_knowledge`.

### Atomic Action Mutation Gate & Constrained Repair Loop
- Every turn runs: **Gemini Draft → Structured Claim Extraction → 6-Rule Python Verification → Violation Feedback → Constrained Gemini Repair (max 2 attempts) → Re-Verification → Atomic Action Gate OR Deterministic Safe Fallback**.
- Invalid turns commit **zero** mutations to NetworkX. Approved action batches are dry-run on a deep graph clone before committing atomically.

---

## 4. Technology Stack

- **Backend:** Python 3.12+, FastAPI, Pydantic v2, `pydantic-settings`, Uvicorn
- **Generative AI:** Official `google-genai` Python SDK (`gemini-2.5-flash` configurable via `GEMINI_MODEL`), Structured JSON Outputs (`response_schema`)
- **Symbolic Core:** NetworkX `MultiDiGraph`
- **Frontend:** React 18, Vite 6, `lucide-react`, Gaslight Noir / Archival Vellum dual-theme forensic UI (`ManorBlueprint` SVG floorplan, `FirewallPipelineStrip` 5-stage telemetry inspector, `DialogueFeed` stenographer ledger with draft-vs-verified diffs, kinetic `GraphVisualizer` with murder-night temporal scrubber & draggable nodes, and `ContradictionDashboard` with SVG radial gauges)
- **Testing:** `pytest`, `httpx` (`TestClient`), `vitest`, `@testing-library/react`
- **Deployment:** Multi-stage `Dockerfile` (single container on port `8080`), Google Cloud Run

---

## 5. System Flow

```text
Player Question / Clue Presentation
        |
        v
React Noir Detective UI  --->  FastAPI REST Backend (/api/*)
                                      |
                                      v
                        SessionStore (Isolated GameSession)
                                      |
                                      v
                        NpcContextBuilder (Epistemic Scope)
                                      |
                                      v
                        Gemini NPC Engine (Structured Draft)
                                      |
                                      v
                        ClaimExtractor (Explicit Graph IDs)
                                      |
                                      v
                   ContradictionVerifier (6 Read-Only Python Rules)
                          /                         \
                   0 Violations                1+ Violations
                        /                             \
                       v                               v
             ActionMutationGate              Constrained Gemini Repair
          (Clone Dry-Run & Commit)                (Max 2 Attempts)
                       \                               /
                        \-----> Final Response <------/
                              (or Safe Fallback)
```

---

## 6. Installation Instructions

### Prerequisites
- Python `3.12+` (tested locally on Python `3.14.7`)
- Node.js `20+` and `npm` (tested locally on Node `v22.14.0`)

### 1. Backend Setup
```powershell
# From the repository root (04-lorelock_hackthon/)
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Frontend Setup & Production Bundle Build
```powershell
cd frontend
npm install
npm run build
cd ..
```

---

## 7. Environment Configuration

Copy `.env.example` to `.env` and set your Gemini API key:

```powershell
Copy-Item .env.example .env
```

| Variable | Default | Description |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | *(unset)* | Google AI Studio / Gemini Developer API key (never committed or logged). |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Official Gemini model identifier used by `google-genai`. |
| `GEMINI_TEMPERATURE` | `0.4` | Sampling temperature shared identically across Raw and LoreLock modes. |
| `MAX_REPAIR_ATTEMPTS` | `2` | Maximum automatic contradiction repair iterations before safe fallback. |
| `SESSION_TTL_MINUTES` | `30` | Idle session expiration window for `InMemorySessionStore`. |
| `MAX_IN_MEMORY_SESSIONS` | `100` | Maximum concurrent sessions before LRU eviction. |
| `ALLOW_OFFLINE_LLM_FALLBACK` | `true` | Uses a clearly badged `OfflineHeuristicLLMClient` (`live_gemini_used=false`) when `GEMINI_API_KEY` is absent so local keyless testing still runs the full symbolic verifier & graph. Set `false` in production to fail closed with HTTP `503`. |
| `PORT` | `8080` | Container HTTP listen port for Docker & Google Cloud Run. |

---

## 8. How to Run Locally

### Option A: Single-Server Mode (FastAPI Serving Compiled React UI — Recommended)
Run the turnkey PowerShell launcher (auto-builds `frontend/dist` if needed, cleans up stale server instances, binds dual-stack `127.0.0.1` + `[::1]`, and opens your browser):
```powershell
.\start_live_ui.ps1
```
Or launch the dual-stack server directly after building `frontend/dist` (`cd frontend; npm run build`):
```powershell
.\.venv\Scripts\python.exe -m backend.app.live_server --port 8080
```
Open **`http://localhost:8080`** (or **`http://127.0.0.1:8080`**) in your browser (OpenAPI docs at `http://localhost:8080/docs`). If port `8080` is occupied by another service, `backend.app.live_server` automatically selects the next clean dual-stack port (e.g., `8081`).

### Option B: Dual Hot-Reload Development Mode
Terminal 1 (Backend on port `8000`):
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```
Terminal 2 (Vite dev server on port `5173`, proxying `/api` to `127.0.0.1:8000`):
```powershell
cd frontend
npm run dev
```

---

## 9. How to Run Automated Tests

### Backend Unit, API, Graph, Verifier & SPA Tests
```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -v -rs
```
- Runs **52 deterministic tests** out of the box without requiring external API keys.
- `backend/tests/test_gemini_live.py` automatically runs against live Gemini when `GEMINI_API_KEY` is set in `.env`, and cleanly skips with an explicit credential notice when unset.

### Frontend Automated Component & Workflow Tests
```powershell
cd frontend
npm test
```
- Runs **6 end-to-end Vitest + React Testing Library suites** (`frontend/src/App.test.jsx`) covering suspect interrogation, Raw vs. LoreLock A/B split, verified clue presentation & graph unlocking, session reload hydration, Gaslight/Vellum & rain toggles, interactive manor blueprint & scene-object inspection, 5-stage firewall telemetry strip, temporal murder-night graph scrubbing (`ALL TIMES` / `21:30`–`22:30`), synchronous W3C pointer-drag vs. click disambiguation, search-matched edge spotlighting, FastAPI 422 error formatting, `STATED_CLAIM` self-loops, `KNOWS` edge rendering, and spoiler-safe secret redaction.

---

## 10. Playing & Demonstrating *"The Midnight Study Murder"*

- **Victim:** **Lord Julian Vance** (died at `22:15` in the **Study**; bitter-almond brandy glass on his desk).
- **Suspects:** **Arthur Pendelton** (Head Butler), **Elena Vance** (Niece), **Dr. Victor Hale** (Family Physician).
- **Solving the Case:**
  1. Select **Study** on the **Vance Manor Architectural Floorplan** (or double-click `WING-NW` to sweep) and click **Search Study for Evidence** (or inspect individual scene objects) to discover the **Torn Prescription Slip** (`fact_torn_prescription`) and **Revised Will & 22:00 Study Argument** (`fact_elena_argument`).
  2. Select **Elena Vance** and click **Present to Elena Vance** on the Revised Will clue to break her `lie_elena_skipped_study` cover story.
  3. Select **Dr. Victor Hale** and present **Dr. Hale's Torn Prescription Slip** to break his Conservatory alibi (`lie_hale_alibi_conservatory`), expose the stolen brass key, and **unlock the Wine Cellar** in NetworkX.
  4. Select the now-unlocked **Wine Cellar** (`VAULT-SE`) and click **Search Wine Cellar for Evidence** to uncover the **Hidden Apothecary Arsenic Vial** (`fact_secret_arsenic_vial`).
- **Interactive Inspection & Benchmarking:**
  - Switch between **Gaslight** (smoked noir) and **Vellum** (archival paper) themes or toggle the October rainstorm backdrop in the header.
  - Inspect each turn stage-by-stage on the **5-Stage Neuro-Symbolic Firewall Telemetry Strip**, or click **Expand All Traces** in the stenographer ledger to compare strike-through intercepted drafts against verified rewrites.
  - Scrub the **Live Knowledge Graph** across murder-night timestamps (`ALL TIMES`, `21:30`–`22:30`), drag nodes to untangle multi-edges, filter `KNOWS` / `AUTHORIZED_LIE` / `BELIEVES` arcs, or run all **4 Adversarial Contradiction Bait Scenarios** from the **Contradiction Dashboard**.

---

## 11. REST API Reference

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `POST` | `/api/session` | Create an isolated detective session & seed graph (`201 Created`). |
| `POST` | `/api/session/reset` | Reset an existing session to a clean initial mystery graph. |
| `GET` | `/api/session/{session_id}` | Fetch complete session state, suspects, rooms, clues, telemetry, and graph. |
| `POST` | `/api/interrogate` | Run a verified NPC interrogation turn through the 7-stage LoreLock firewall. |
| `POST` | `/api/compare` | Run side-by-side Mode A (Raw) vs. Mode B (LoreLock) evaluation (`complete_system` or `controlled_same_context`). |
| `GET` | `/api/graph?session_id=...` | Fetch live 3-layer NetworkX `GraphSnapshot` JSON. |
| `GET` | `/api/benchmark?session_id=...` | Fetch preset scenarios, live telemetry metrics, and A/B history. |
| `POST` | `/api/benchmark/run` | Execute preset benchmark scenarios and update runtime telemetry. |
| `GET` | `/api/clues?session_id=...` | List clues, manor locations, player inventory, and case progress. |
| `POST` | `/api/locations/inspect` | Inspect an unlocked manor room to discover physical clues. |
| `POST` | `/api/clues/present` | Present discovered evidence to a suspect via `ContradictionVerifier` & `ActionMutationGate`. |
| `GET` | `/api/health` | Detailed API, LLM provider, session store, and SPA bundle health check (`GET /health` also available). |

---

## 12. Docker Build & Local Container Execution

```powershell
# Build multi-stage image (compiles React SPA + bundles FastAPI on port 8080)
docker build -t lorelock:latest .

# Run locally on port 8080 (passing GEMINI_API_KEY via env, never baked into image)
docker run --rm -p 8080:8080 `
  -e GEMINI_API_KEY="$env:GEMINI_API_KEY" `
  -e GEMINI_MODEL="gemini-2.5-flash" `
  lorelock:latest
```

---

## 13. Google Cloud Run Deployment & Session Persistence Notes

### Deploy to Cloud Run
Once authenticated with Google Cloud (`gcloud auth login` and `gcloud config set project YOUR_PROJECT_ID`):

```powershell
$env:GEMINI_API_KEY = "YOUR_REAL_GEMINI_API_KEY"
.\deploy_cloud_run.ps1 -ServiceName lorelock -Region us-central1
```

Or run `gcloud` directly:
```bash
gcloud run deploy lorelock \
  --source . \
  --region us-central1 \
  --platform managed \
  --allow-unauthenticated \
  --port 8080 \
  --max-instances 1 \
  --memory 512Mi \
  --set-env-vars "APP_ENV=production,GEMINI_MODEL=gemini-2.5-flash,MAX_REPAIR_ATTEMPTS=2,ALLOW_OFFLINE_LLM_FALLBACK=false,GEMINI_API_KEY=${GEMINI_API_KEY}"
```

### Cloud Run In-Memory Session Limitations & Firestore Migration Path
- `InMemorySessionStore` (`backend/app/sessions/store.py`) stores isolated per-player `TemporalWorldGraph` instances in process RAM with TTL expiration and LRU eviction.
- **Important Cloud Run Constraints:** Process RAM is not shared across multiple container instances and is cleared if a container scales to zero or restarts. Deploy with `--max-instances=1` (and optionally `--min-instances=1` during live judging) to preserve session affinity.
- **Clean Firestore Migration:** All routes depend strictly on the abstract `SessionStore` interface (`create_session`, `get_session`, `save_session`, `delete_session`, `reset_session`), and `TemporalWorldGraph.to_snapshot()` exports pure JSON—allowing a `FirestoreSessionStore` implementation to be dropped in for multi-instance horizontal scaling without changing the verifier, NPC engine, or API endpoints.
