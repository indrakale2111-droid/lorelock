# LoreLock Frontend (React 18 + Vite 6)

Interactive 1926 forensic detective investigation UI for **LoreLock** (*"The Midnight Study Murder"*), featuring instant switching between **Smoked Noir Gaslight** (`data-theme="noir"`) and **Archival Vellum Paper** (`data-theme="vellum"` or `?theme=vellum`), plus a toggleable October rainstorm overlay.

## Key Modules (`src/`)
- `App.jsx` — 3-column detective investigation caseboard (Manor Locations & Clue/Inventory Locker, 3 Suspect Cameo Dossiers & Interrogation Desk with 4 Adversarial Contradiction Bait Buttons, Live Knowledge Graph & Contradiction Dashboard) with `localStorage` session/theme persistence.
- `components/ManorBlueprint.jsx` — Interactive `288x188` architectural schematic SVG of Vance Manor (`WING-NW` Study, `WING-NE` Conservatory, `WING-SW` Kitchen, `VAULT-SE` Wine Cellar) with occupant monogram pins, lock status pulses, click-to-focus, and double-click forensic sweep animation.
- `components/FirewallPipelineStrip.jsx` — Interactive 5-stage neuro-symbolic pipeline telemetry strip (`01 Epistemic Slice`, `02 Neural Actor`, `03 Claim Parser`, `04 6-Rule Firewall`, `05 Repair / Gate`) with per-stage click inspection and live scan beam.
- `components/DialogueFeed.jsx` — Stenographer's interrogation ledger supporting per-suspect filtering, Mode A (Raw Baseline) vs. Mode B (LoreLock Verified) split comparison cards, verification status stamps, and expandable **Firewall Trace** drawers with strike-through draft-vs-verified diffs and extracted symbolic claims.
- `components/GraphVisualizer.jsx` — Kinetic 3-layer SVG NetworkX `MultiDiGraph` visualizer (`world_truth`, `npc_knowledge`, `npc_belief_deception`) with murder-night temporal scrubbing (`ALL TIMES`, `21:30`–`22:30`), vitality transitions across `death_time`, spoiler-safe secret redaction, entity search spotlighting, pan/zoom, and W3C pointer node dragging.
- `components/ContradictionDashboard.jsx` — Live telemetry panel with SVG radial gauges (Raw Unblocked Violation Rate vs. LoreLock Leak Rate), 13 rule/latency counters, and a one-click 4-scenario A/B benchmark runner.
- `api.js` — Typed REST client communicating with FastAPI `/api/*` with structured `422` validation error formatting.

## Rendered Screenshots
High-resolution Chromium renders of the compiled UI across themes and states are saved in `../docs/screenshots/`.

## Commands
```powershell
npm install
npm test        # Run Vitest + React Testing Library suite
npm run dev     # Start Vite dev server on http://localhost:5173 (proxies /api & /health to 127.0.0.1:8000)
npm run build   # Build production static bundle into dist/ (served directly by FastAPI on :8080)
```
