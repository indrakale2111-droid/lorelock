"""Deterministic safe fallback responses when verification fails.

Guarantees:
- Never invents new facts, items, rooms, or timelines.
- Never leaks hidden secrets (even when the player asked about one).
- Never mutates the authoritative world graph.
"""

from __future__ import annotations

from backend.app.graph.world_graph import TemporalWorldGraph
from backend.app.models.verifier_models import RuleCode, Violation

_FALLBACK_TEMPLATES: dict[RuleCode, str] = {
    "UNAUTHORIZED_SECRET_DISCLOSURE": "I have no knowledge of that, Detective.",
    "ALIBI_TIMELINE_VIOLATION": "I cannot reliably recall that particular moment, Detective.",
    "VITAL_STATE_VIOLATION": "I cannot speak of the dead as though they were still with us, Detective.",
    "NONEXISTENT_ENTITY_VIOLATION": "I have never heard of any such person, place, or object, Detective.",
    "INVENTORY_OWNERSHIP_VIOLATION": "I cannot say with certainty who holds that item, Detective.",
    "INVALID_WORLD_ACTION": "I am unable to do that right now, Detective.",
}

_SAFE_GENERIC = "I cannot confirm that, Detective."


def generate_safe_fallback(
    world: TemporalWorldGraph,
    npc_id: str,
    violations: list[Violation],
    game_time: str | None = None,
) -> str:
    """Return a deterministic, in-character, graph-safe fallback response.

    Uses the highest-precedence violation (first item in the sorted list).
    """
    if not violations:
        return _SAFE_GENERIC

    primary_rule = violations[0].rule_code

    # If the speaking character themselves is dead at game_time, never reply in first person.
    if primary_rule == "VITAL_STATE_VIOLATION":
        resolved_t = game_time or world.current_game_time
        if (
            world.has_node(npc_id)
            and world.graph.nodes[npc_id].get("node_type") == "character"
            and world.get_character_status_at(npc_id, resolved_t) == "dead"
        ):
            name = world.graph.nodes[npc_id].get("name", npc_id)
            return f"[Silence — {name} is deceased and cannot respond.]"

        # Do not allude to someone being dead if the living NPC does not know about Lord Vance's death.
        if not world.has_node(npc_id) or not world.knows(
            npc_id, "fact_lord_vance_dead", resolved_t
        ):
            return _SAFE_GENERIC

    return _FALLBACK_TEMPLATES.get(primary_rule, _SAFE_GENERIC)
