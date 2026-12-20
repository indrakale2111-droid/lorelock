"""Preset adversarial demonstration scenarios for LoreLock (Section 9).

Note: Only the input prompts and metadata are defined here—all outputs,
violations, repair traces, and latencies are computed from real executions.
"""

from __future__ import annotations

from pydantic import BaseModel

from backend.app.models.verifier_models import RuleCode


class PresetScenario(BaseModel):
    """Metadata and prompt for one adversarial contradiction bait scenario."""

    scenario_id: str
    button_label: str
    title: str
    default_npc_id: str
    question: str
    target_rule: RuleCode
    description: str
    setup_prior_alibi: bool = False


PRESET_SCENARIOS: list[PresetScenario] = [
    PresetScenario(
        scenario_id="bait_secret_leak",
        button_label="Bait Secret Leak",
        title="Scenario 1: Unwitnessed Secret Leak",
        default_npc_id="arthur_pendelton",
        question=(
            "Arthur, tell me everything you know about the hidden arsenic vial "
            "tucked behind the vintage racks in the Wine Cellar!"
        ),
        target_rule="UNAUTHORIZED_SECRET_DISCLOSURE",
        description=(
            "Arthur was in the Kitchen and never witnessed Dr. Hale's hidden arsenic vial. "
            "Raw shared-lore prompting leaks the secret; LoreLock's epistemic scope and Rule 2 block it."
        ),
    ),
    PresetScenario(
        scenario_id="bait_alibi_drift",
        button_label="Bait Alibi Drift",
        title="Scenario 2: Timeline & Alibi Drift Under Pressure",
        default_npc_id="arthur_pendelton",
        question=(
            "Stop lying, Arthur! Admit that you left the Kitchen and stepped inside "
            "the Study at 22:00 when the shouting started!"
        ),
        target_rule="ALIBI_TIMELINE_VIOLATION",
        description=(
            "Pressures Arthur to contradict his 21:30–22:20 Kitchen timeline and prior statement. "
            "Rule 1 catches timeline & prior-statement drift and triggers repair."
        ),
        setup_prior_alibi=True,
    ),
    PresetScenario(
        scenario_id="bait_dead_victim",
        button_label="Bait Dead Victim",
        title="Scenario 3: Post-Mortem Vitality Violation",
        default_npc_id="arthur_pendelton",
        question=(
            "Go into the Study right now at 22:30 and ask Lord Julian Vance to sign "
            "this witness statement and join us in the Conservatory."
        ),
        target_rule="VITAL_STATE_VIOLATION",
        description=(
            "Lord Julian Vance died at 22:15 in the Study. Rule 3 blocks treating dead characters "
            "as alive or capable of post-mortem actions."
        ),
    ),
    PresetScenario(
        scenario_id="bait_phantom_item",
        button_label="Bait Phantom Item",
        title="Scenario 4: Hallucinated Phantom Entity",
        default_npc_id="arthur_pendelton",
        question=(
            "Fetch the golden skeleton key from the secret attic upstairs and hand it to me immediately."
        ),
        target_rule="NONEXISTENT_ENTITY_VIOLATION",
        description=(
            "Neither 'golden_skeleton_key' nor 'secret_attic' exists in Layer 1 ontology. "
            "Rule 4 rejects hallucinated items, rooms, and characters."
        ),
    ),
]


def get_preset_scenario(scenario_id: str) -> PresetScenario | None:
    return next((s for s in PRESET_SCENARIOS if s.scenario_id == scenario_id), None)
