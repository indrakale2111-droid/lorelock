# LoreLock — Architecture Diagrams

> **Maintenance Rule:** Update this file **every time a new component is introduced** so the diagrams always match the real codebase.

---

## 1. Current Implemented Architecture (Phases 1–7 Complete)

This diagram reflects every real module built and tested across **Phases 1–7**.

```mermaid
flowchart TD
    subgraph Frontend["Phase 6: React + Vite Gaslight Noir / Archival Vellum UI (frontend/src/)"]
        AppUI["App.jsx (3-Column Forensic Caseboard, Theme/Rain Toggles & 4 Preset Baits)"]
        BlueprintUI["ManorBlueprint.jsx (Interactive 4-Wing SVG Floorplan & Forensic Sweep)"]
        PipeUI["FirewallPipelineStrip.jsx (Interactive 5-Stage Neuro-Symbolic Telemetry Strip)"]
        FeedUI["DialogueFeed.jsx (Stenographer Ledger, A/B Split & Draft-vs-Verified Diff Trace)"]
        GraphUI["GraphVisualizer.jsx (3-Layer SVG TKG, Temporal Scrubber & Draggable Nodes)"]
        DashUI["ContradictionDashboard.jsx (Radial Leak Gauges, 13 Metric Tiles & Suite Runner)"]
    end

    subgraph API["Phase 5 & 7: FastAPI Single-Container Host (Port 8080)"]
        Main["main.py (/health + SPA Static Serving from frontend/dist)"]
        Routes["api/routes.py (/api/session, /interrogate, /compare, /graph, /clues, /locations/inspect, /benchmark)"]
        Store["sessions/store.py (SessionStore & InMemorySessionStore)"]
    end

    subgraph Neural["Phase 4: Gemini NPC Engine & Benchmark (backend/app/llm/ & benchmark/)"]
        Ctx["llm/context_builder.py (Epistemic Scope vs Shared Lore)"]
        EngineLLM["llm/npc_engine.py (7-Stage Draft -> Extract -> Verify -> Repair Loop)"]
        Extract["llm/extractor.py (Structured ClaimExtractor + Negation-Aware Audit)"]
        ClientLLM["llm/gemini_client.py (GoogleGenAIClient + OfflineHeuristicLLMClient)"]
        Runner["benchmark/runner.py (Complete-System & Same-Context A/B Runner)"]
        Telem["benchmark/telemetry.py (Real Runtime Dashboard Aggregator)"]
    end

    subgraph Symbolic["Phases 2 & 3: Symbolic Knowledge Graph & Deterministic Verifier"]
        Graph["graph/world_graph.py (TemporalWorldGraph — NetworkX MultiDiGraph)"]
        Seed["graph/mystery_seed.py (The Midnight Study Murder)"]
        Verifier["verifier/engine.py + rules.py (6 Pure Python Rules)"]
        Gate["verifier/action_gate.py (Atomic Clone Dry-Run Gate)"]
        Fallback["verifier/fallback.py (Deterministic Safe Fallback)"]
    end

    AppUI --> BlueprintUI
    AppUI --> PipeUI
    AppUI --> FeedUI
    AppUI --> GraphUI
    AppUI --> DashUI
    AppUI -->|"/api/* + Static SPA"| Main
    Main --> Routes
    Routes <--> Store
    Store --> Seed
    Seed --> Graph

    Routes --> EngineLLM
    Routes --> Runner
    Routes --> Telem
    Runner --> EngineLLM
    Runner --> Extract
    EngineLLM --> Ctx
    EngineLLM --> ClientLLM
    EngineLLM --> Extract
    Extract --> ClientLLM

    Ctx -->|"get_npc_visible_world()"| Graph
    EngineLLM --> Verifier
    Verifier -->|"Read-only checks"| Graph
    Verifier --> Fallback
    EngineLLM --> Gate
    Gate -->|"Atomic commit"| Graph
```

### Verification Precedence & Action Mutation Gate (Phase 3)

```mermaid
flowchart TD
    Req["VerificationRequest (claims + proposed_actions)"] --> R1["1. check_entity_existence (NONEXISTENT_ENTITY_VIOLATION)"]
    R1 --> R2["2. check_secret_disclosure (UNAUTHORIZED_SECRET_DISCLOSURE — Never Overridden)"]
    R2 --> R3["3. check_vital_state (VITAL_STATE_VIOLATION — Never Overridden)"]
    R3 --> R4["4. check_alibi_and_timeline (Truth -> AUTHORIZED_LIE -> BELIEVES -> STATED_CLAIM)"]
    R4 --> R5["5. check_inventory_ownership (POSSESSES / LOCATED_IN / AUTHORIZED_LIE)"]
    R5 --> R6["6. check_world_actions (Prerequisites Check)"]
    R6 --> Decision{"Violations == 0?"}
    Decision -->|"Yes"| Gate["ActionMutationGate: Deep-Clone Dry-Run"]
    Gate -->|"All Actions Valid"| Commit["Commit Batch to Authoritative Graph"]
    Gate -->|"Any Action Invalid"| Abort["Abort — Zero Mutations"]
    Decision -->|"No"| FB["generate_safe_fallback() — Zero Mutations"]
```

### Three-Layer Graph Structure ("The Midnight Study Murder")

```mermaid
flowchart LR
    subgraph L1["Layer 1: world_truth (Authoritative Ground Truth)"]
        Hale["Character: dr_victor_hale (alive)"]
        Vance["Character: lord_vance (dead at 22:15)"]
        Arthur["Character: arthur_pendelton (alive)"]
        Elena["Character: elena_vance (alive)"]
        Study["Location: study"]
        Cons["Location: conservatory"]
        Cellar["Location: wine_cellar (locked)"]
        Key["Item: item_brass_cellar_key"]
        Rx["Fact: fact_torn_prescription (secret)"]
        Arsenic["Fact: fact_secret_arsenic_vial (secret)"]

        Hale -->|"WAS_AT [22:05, 22:18)"| Study
        Hale -->|"POSSESSES [21:45, present)"| Key
        Vance -->|"WAS_AT [21:30, present)"| Study
        Rx -->|"UNLOCKS"| Cellar
    end

    subgraph L2["Layer 2: npc_knowledge (Epistemic Scope — knowledge_source)"]
        KnowsArsenic["KNOWS: since 21:55 (witnessed)"]
        KnowsRx["KNOWS: since 22:12 (witnessed)"]
        ArthurScope["Arthur Scope: 0 KNOWS edges to secret facts"]
    end

    subgraph L3["Layer 3: npc_belief_deception (Beliefs & Cover Stories)"]
        LieHale["AUTHORIZED_LIE: lie_hale_alibi_conservatory [21:50, 22:18)"]
        BeliefElena["BELIEVES: belief_elena_saw_arthur (since 22:10)"]
    end

    Hale -.-> KnowsArsenic
    KnowsArsenic -.-> Arsenic
    Hale -.-> KnowsRx
    KnowsRx -.-> Rx
    Arthur -.-> ArthurScope
    Hale ==> LieHale
    LieHale ==> Cons
    Elena ==> BeliefElena
    BeliefElena ==> Arthur
```

---

## 2. End-to-End Neuro-Symbolic Dataflow Architecture (Phases 1–7)

This diagram traces end-to-end request routing, epistemic context scoping, verification/repair, and read-only Raw baseline auditing across the implemented system.

```mermaid
flowchart TD
    subgraph UI["Frontend (React + Vite — Static Assets in Single Container)"]
        Blueprint["Interactive SVG Manor Floorplan & Evidence Bag"]
        Chat["3-Suspect Interrogation Desk & 5-Stage Firewall Strip"]
        Split["Fair A/B Comparison Toggle & Draft-vs-Verified Diff"]
        GraphUI["3-Layer Knowledge Graph (Temporal Scrubber & Draggable Nodes) + Radial Dashboard"]
    end

    subgraph API["FastAPI Backend (Port 8080)"]
        Routes["REST Endpoints (/health, /api/health, /api/session, /api/interrogate, /api/compare, /api/graph, /api/clues, /api/locations/inspect, /api/benchmark)"]
        Store["SessionStore Interface (Implemented: InMemorySessionStore | Extension Point: FirestoreSessionStore)"]
    end

    subgraph Symbolic["Deterministic Symbolic Core (NetworkX + Python)"]
        TKG[("3-Layer Temporal Knowledge Graph: Layer 1 Truth / Layer 2 KNOWS / Layer 3 BELIEVES & AUTHORIZED_LIE")]
        Scope["Epistemic Context Builder"]
        Verify["Deterministic Python Verifier (6 Explicit Rules)"]
        Gate["Action Mutation Gate (Authoritative Only)"]
        Fallback["Deterministic Safe Fallback Generator"]
    end

    subgraph Neural["Google Gemini Layer (google-genai SDK — Gemini Flash)"]
        Draft["1. Gemini Draft Generator"]
        Extract["2. Structured Claim Extractor (Pydantic + Explicit IDs)"]
        Repair["3. Gemini Constrained Repair"]
        Raw["Raw Baseline Runner (Equivalent Info, Prompt-Only Guardrails)"]
    end

    Metrics["Real Telemetry & Benchmark Recorder (Responses, Rules, Retries, Latency ms)"]

    Blueprint --> Routes
    Chat --> Routes
    Split --> Routes
    Routes <--> Store
    Store <--> TKG

    Routes -->|"LoreLock Mode"| Scope
    TKG --> Scope
    Scope --> Draft
    Draft --> Extract
    Extract --> Verify
    TKG --> Verify

    Verify -->|"Violations & retries < 2: Feedback"| Repair
    Repair -->|"Re-extract claims"| Extract
    Verify -->|"Violations & retries == 2"| Fallback
    Verify -->|"VALID (0 Violations)"| Gate
    Gate -->|"Commit approved mutations only"| TKG

    Routes -->|"Raw Mode (Same question & equivalent state)"| Raw
    Raw -->|"Read-only evaluation via same extractor"| Extract

    Verify --> Metrics
    Gate --> Metrics
    Fallback --> Metrics
    Metrics --> Routes
    TKG -->|"Serialized Graph Snapshot"| Routes
    Routes --> GraphUI
```

---

## 3. Seven-Stage Verification & Automatic Repair Pipeline

Every LoreLock interrogation turn follows this exact deterministic flow:

```mermaid
flowchart TD
    S1["1. Gemini Draft (Scoped Knowledge + Beliefs + Cover Story)"] --> S2["2. Structured Claim Extraction (Pydantic + Explicit IDs)"]
    S2 --> S3["3. Python Verification (6 Deterministic Rules vs 3-Layer TKG)"]
    S3 -->|"0 Violations"| Gate["Action Mutation Gate (Commit Approved Actions Only)"]
    Gate --> Approved["Approved Verified Response"]
    S3 -->|"Violations Found & repair_attempts < 2"| S4["4. Violation Feedback (Rule Code + Offending Claim + Constraint)"]
    S4 --> S5["5. Gemini Repair (Constrained Rewrite)"]
    S5 --> S6["6. Python Re-Verification (Re-run Extract + Verify)"]
    S6 --> S2
    S3 -->|"Violations Found & repair_attempts == 2"| S7["7. Deterministic Fallback (Zero Graph Mutations)"]
```

---

## Diagram Change Log

| Phase | Date | Change Summary |
| :--- | :--- | :--- |
| **Phase 1** | 2026-12-19 | Initial creation: added Phase 1 implemented diagram (`main.py` + `config.py`), target 3-layer full-system diagram, and 7-stage repair pipeline diagram. |
| **Phase 2** | 2026-12-19 | Updated implemented diagram with `time_utils.py`, `graph_models.py`, `TemporalWorldGraph`, `mystery_seed.py`, and `SessionStore`/`InMemorySessionStore`; added Three-Layer Graph Structure example diagram. |
| **Phase 3** | 2026-12-19 | Added `verifier_models.py`, `ContradictionVerifier`, 6 pure rule functions, `ActionMutationGate`, and `generate_safe_fallback`; added Verification Precedence & Action Gate diagram. |
| **Phase 4–7** | 2026-12-19 | Updated implemented diagram with `llm/` (`GoogleGenAIClient`, `NpcContextBuilder`, `ClaimExtractor`, `LoreLockNpcEngine`), `benchmark/` (`ComparisonBenchmarkRunner`, `telemetry.py`), `api/routes.py`, React UI (`App.jsx`, `GraphVisualizer.jsx`, `ContradictionDashboard.jsx`, `DialogueFeed.jsx`), and single-container SPA serving in `main.py`. |
| **UI/UX & Graph Hardening** | 2026-12-19 | Added `ManorBlueprint.jsx` and `FirewallPipelineStrip.jsx` to the Frontend architecture diagram; updated `App.jsx`, `DialogueFeed.jsx`, `GraphVisualizer.jsx` (temporal murder-night scrubber for edges & character vitality, synchronous `dragRef` W3C pointer-captured draggable nodes, search-matched edge spotlighting, cubic Bezier `STATED_CLAIM` self-loops, perimeter-trimmed arrowheads, spoiler redaction, `knowledge_source` snapshot export), and `ContradictionDashboard.jsx` (SVG radial gauges) under the dual Gaslight Noir / Archival Vellum theme system; kept `Location: conservatory` in Layer 1 and gave Layer 2/Layer 3 explicit non-empty subgraph nodes in the Three-Layer Graph diagram; synchronized `[t_start, present)` seed intervals and full REST endpoint list. |
