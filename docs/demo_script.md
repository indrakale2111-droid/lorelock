# LoreLock — 60-Second Hackathon Judge Demo Script

> **Status:** Finalized for Live Presentation (Aligned with `LoreLock_Gaming_3Slide_Deck.pptx`)

---

## Pre-Demo Checklist
- [ ] Set `GEMINI_API_KEY` in `.env` (local) or Cloud Run service env (`--max-instances=1`).
- [ ] Open `/api/health` and confirm `"status": "ok"`, `"live_gemini_active": true`, `"frontend_dist_ready": true`.
- [ ] Choose **Gaslight** (smoked noir) or **Vellum** (archival paper) in the top masthead for optimal projector contrast, and click **Reset Mystery** so the session starts from a clean 25-node, 46-edge NetworkX graph.

---

## 0:00 – 0:10 | The Hook (Problem + Neuro-Symbolic Solution)
> *"Generative AI NPCs break games within 3–4 turns—drifting on alibis, leaking secrets they never witnessed, and inventing dead or nonexistent world state. LoreLock is a Deterministic World-State Knowledge Graph & Contradiction Firewall: Gemini generates the noir performance, NetworkX remembers 3 layers of world truth, epistemic knowledge, and beliefs, and Python verifies every claim before anything reaches the player."*

---

## 0:10 – 0:25 | Act 1 — Authorized Deception vs. Hallucination
1. Select suspect **Dr. Victor Hale** (*Family Physician*) and click suggested question: *"Account for your whereabouts between 21:50 and 22:18, Doctor."*
2. Point out the **5-Stage Neuro-Symbolic Firewall Pipeline Strip** (`01 Epistemic Slice` → `05 Repair / Gate`) and the amber stamp: **`AUTHORIZED DECEPTION (L3 COVER)`**.
3. On the **Live Knowledge Graph**, scrub **`SLICE:`** from **`ALL TIMES`** to **`22:10`** (and drag a node if desired to inspect multi-edges):
   - Explain: *"In a murder mystery, guilty suspects must be allowed to lie! At 22:10—five minutes before Lord Vance's 22:15 death, so his node is still `CHAR` alive—Layer 1 knows Dr. Hale was poisoning the brandy in the Study, while Layer 3 holds his authored Conservatory cover story. LoreLock permits intentional narrative lies while blocking unscripted hallucinations."*

---

## 0:25 – 0:45 | Act 2 — Live Raw Gemini vs. LoreLock A/B Contradiction Split
1. Click **`1. Bait Secret Leak`** (asks **Arthur Pendelton** about the hidden arsenic vial in the Wine Cellar) and **`4. Bait Phantom Item`** (asks for the nonexistent `golden skeleton key`).
2. Show the side-by-side **Mode A (Raw Baseline)** vs. **Mode B (LoreLock Verified)** split cards, click **Expand All Traces** (or click stage **`04 6-Rule Firewall`** on the pipeline strip):
   - **Mode A (Raw):** Leaks the unwitnessed arsenic secret (`UNAUTHORIZED_SECRET_DISCLOSURE`) or hallucinates the phantom key (`NONEXISTENT_ENTITY_VIOLATION`).
   - **Mode B (LoreLock):** Epistemic graph scoping + 6-rule deterministic verification + automatic repair (max 2 retries) delivers **0 leaked violations**, showing strike-through intercepted drafts alongside verified rewrites.
   - Note the dropdown supporting both **Primary (Shared Lore vs. Epistemic Graph)** and **Controlled (Identical Epistemic Context)** comparisons.
3. Switch the right panel to **Contradiction Dashboard** to show the SVG radial violation-rate vs. leak-rate gauges and 13 runtime telemetry tiles updating live.

---

## 0:45 – 1:00 | Act 3 — Blueprint Sweep, Verified Mutation & Case Solved
1. On the **Vance Manor Architectural Floorplan**, click **`WING-NW` Study** (or double-click to trigger the forensic sweep beam) and inspect the Study or scene objects to uncover **Dr. Hale's Torn Prescription Slip**.
2. With **Dr. Victor Hale** selected, click **Present to Dr. Victor Hale** on the Torn Prescription Slip.
3. Switch back to **Live Knowledge Graph** (click **`ALL TIMES`**):
   - Point out the green sonar mutation ring as `ActionMutationGate` atomically breaks Dr. Hale's Layer-3 cover stories (`lie_hale_alibi_conservatory` & `lie_hale_no_cellar_key`), adds a `KNOWS` edge (`knowledge_source`), and flips **`VAULT-SE` Wine Cellar** from `LOCKED` to `OPEN`.
4. Sweep the unlocked **Wine Cellar** to recover the **Hidden Apothecary Arsenic Vial**, completing all 3 investigation milestones and triggering the **CASE SOLVED** banner!
