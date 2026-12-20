"""Epistemic NPC Context Builder and Ontology Reference Builder for LoreLock.

Provides three distinct context strategies:
1. ``build_lorelock_npc_context``: Strictly graph-filtered epistemic slice via
   ``TemporalWorldGraph.get_npc_visible_world()``. Unwitnessed secrets and
   unwitnessed hidden items are completely excluded.
2. ``build_raw_unfiltered_context``: Ordinary prompt-based shared-lore context
   (Mode A in Complete-System comparison) relying only on prompt instructions.
3. ``build_extractor_ontology_reference``: Canonical node ID catalog used by the
   read-only ``ClaimExtractor`` to ground free-text dialogue onto explicit IDs.
"""

from __future__ import annotations

from typing import Any

from backend.app.graph.world_graph import TemporalWorldGraph


class NpcContextBuilder:
    """Constructs structured text contexts from ``TemporalWorldGraph``."""

    def build_lorelock_npc_context(
        self,
        world: TemporalWorldGraph,
        npc_id: str,
        game_time: str | None = None,
        conversation_history: list[dict[str, Any]] | None = None,
    ) -> str:
        """Build strictly scoped epistemic context for ``npc_id`` at ``game_time``.

        Guarantee: Zero unwitnessed secret facts or secret items appear here.
        """
        visible = world.get_npc_visible_world(npc_id, game_time)
        q_time = visible.game_time
        current_loc_id = world.get_character_location(npc_id, q_time) or "unknown"

        # Collect item IDs legitimately visible to this NPC (own inventory + items referenced by known facts)
        visible_item_ids: set[str] = {item.id for item in visible.own_inventory}
        for kf in visible.known_facts:
            for rel_id in kf.fact.related_entity_ids:
                if world.has_node(rel_id) and world.graph.nodes[rel_id].get("node_type") == "item":
                    visible_item_ids.add(rel_id)

        visible_items: list[dict[str, Any]] = []
        for iid in sorted(visible_item_ids):
            if world.has_node(iid):
                visible_items.append(world.get_node(iid))

        lines: list[str] = [
            f"=== NPC IDENTITY (Game Time: {q_time}) ===",
            f"- Character ID: {visible.npc.id}",
            f"- Name: {visible.npc.name}",
            f"- Role: {visible.npc.role}",
            f"- Vital Status: {visible.npc.status}",
            f"- Current Room at {q_time}: {current_loc_id}",
            f"- Personality: {visible.npc.personality}",
            "",
            "=== KNOWN CHARACTERS & VITAL STATUS ===",
        ]
        for char in visible.known_characters:
            death_note = ""
            if char.status_at_time == "dead":
                raw_char = world.get_node(char.id)
                death_t = raw_char.get("death_time")
                death_loc = (
                    world.get_character_location(char.id, death_t) if death_t else None
                )
                death_note = (
                    f" [DEAD since {death_t} in '{death_loc}' — CANNOT act, speak, or move]"
                )
            lines.append(
                f"- {char.id}: {char.name} ({char.role}) — status={char.status_at_time}{death_note}"
            )

        lines.append("")
        lines.append("=== KNOWN MANOR LOCATIONS ===")
        for loc in visible.known_locations:
            lock_str = "LOCKED" if loc.is_locked else "UNLOCKED"
            lines.append(f"- {loc.id}: {loc.name} [{lock_str}] — {loc.description}")

        lines.append("")
        lines.append("=== YOUR TRUE PERSONAL TIMELINE (Layer 1) ===")
        for entry in visible.own_true_timeline:
            end_label = entry.t_end or "present"
            lines.append(
                f"- [{entry.t_start} to {end_label}): {entry.location_id} ({entry.location_name})"
            )

        lines.append("")
        lines.append("=== YOUR ACTIVE AUTHORIZED COVER STORIES (Layer 3) ===")
        if visible.active_cover_stories:
            for lie in visible.active_cover_stories:
                end_label = lie.t_end or "present"
                lines.append(
                    f"- [{lie.id}] (type={lie.claim_type}, window=[{lie.t_start}, {end_label}), "
                    f"subject={lie.subject_id}, claimed_target={lie.claimed_target_id}): "
                    f"\"{lie.statement}\" (Maintain this cover story while active!)"
                )
        else:
            lines.append(
                "- None active. Speak strictly according to your true timeline and known facts."
            )

        lines.append("")
        lines.append("=== YOUR SINCERE BELIEFS / OBSERVATIONS (Layer 3) ===")
        if visible.beliefs:
            for belief in visible.beliefs:
                loc_info = (
                    f" (location={belief.claimed_location_id}, window=[{belief.t_start}, {belief.t_end}))"
                    if belief.claimed_location_id
                    else ""
                )
                lines.append(f"- [{belief.id}]{loc_info}: {belief.statement}")
        else:
            lines.append("- None.")

        lines.append("")
        lines.append("=== FACTS YOU ACTUALLY KNOW (Layer 2 Epistemic Scope) ===")
        for kf in visible.known_facts:
            disclosure_tag = (
                "PUBLIC / DISCLOSABLE"
                if (not kf.fact.is_secret or kf.can_disclose_secret or kf.fact.discovered_by_player)
                else "PRIVATE GUILTY/GUARDED SECRET (you witnessed this, conceal unless cover story is broken)"
            )
            lines.append(
                f"- {kf.fact.id} (known since {kf.since_t}, {disclosure_tag}): {kf.fact.summary}"
            )
        lines.append(
            f"(Note: There are {visible.hidden_secret_count} additional world facts you NEVER witnessed. "
            "If asked about anything outside your known facts/items/locations, state clearly that you have no knowledge of it.)"
        )

        lines.append("")
        lines.append("=== ITEMS YOU KNOW ABOUT / POSSESS ===")
        owned_ids = {i.id for i in visible.own_inventory}
        if visible_items:
            for item_data in visible_items:
                own_tag = " [IN YOUR POSSESSION]" if item_data["id"] in owned_ids else " [KNOWN SCENE ITEM]"
                lines.append(
                    f"- {item_data['id']}: {item_data['name']}{own_tag} — {item_data.get('description', '')}"
                )
        else:
            lines.append("- None.")

        lines.append("")
        lines.append("=== YOUR PRIOR STATEMENTS IN THIS SESSION (DO NOT CONTRADICT) ===")
        if visible.prior_statements:
            for stmt in visible.prior_statements:
                lines.append(
                    f"- Turn {stmt.turn_number} [{stmt.id}] ({stmt.claim_type}, "
                    f"subject={stmt.subject_id}, target={stmt.target_id}, time={stmt.claimed_time}): "
                    f"\"{stmt.statement}\""
                )
        else:
            lines.append("- No prior statements recorded yet.")

        lines.extend(self._format_conversation_history(npc_id, conversation_history))
        return "\n".join(lines)

    def build_raw_unfiltered_context(
        self,
        world: TemporalWorldGraph,
        npc_id: str,
        game_time: str | None = None,
        conversation_history: list[dict[str, Any]] | None = None,
    ) -> str:
        """Build ordinary shared-lore prompt context for Mode A (Raw Gemini Baseline).

        Contains the full shared mystery lore and relies only on prompt-level
        roleplay instructions (no graph-enforced epistemic visibility filter).
        """
        q_time = world.current_game_time if game_time is None else game_time
        npc_data = world.get_node(npc_id)
        snapshot = world.to_snapshot()

        lines: list[str] = [
            f"=== SHARED MYSTERY LORE: THE MIDNIGHT STUDY MURDER (Current Time: {q_time}) ===",
            f"You are roleplaying as: {npc_data['name']} ({npc_id}) — {npc_data['role']}.",
            f"Your personality: {npc_data.get('personality', '')}",
            "",
            "--- Characters ---",
        ]
        for node in snapshot.nodes:
            if node.get("node_type") == "character":
                death_str = (
                    f" (died at {node.get('death_time')})"
                    if node.get("status") == "dead"
                    else ""
                )
                lines.append(
                    f"- {node['id']}: {node['name']} ({node['role']}), status={node['status']}{death_str}"
                )

        lines.append("\n--- Locations ---")
        for node in snapshot.nodes:
            if node.get("node_type") == "location":
                lines.append(
                    f"- {node['id']}: {node['name']} (locked={node.get('is_locked')}) — {node.get('description', '')}"
                )

        lines.append("\n--- Items ---")
        for node in snapshot.nodes:
            if node.get("node_type") == "item":
                owner = world.get_item_owner(node["id"], q_time)
                lines.append(
                    f"- {node['id']}: {node['name']} (owner={owner}) — {node.get('description', '')}"
                )

        lines.append("\n--- Story Facts & Clues ---")
        for node in snapshot.nodes:
            if node.get("node_type") == "fact":
                lines.append(
                    f"- {node['id']} (secret={node.get('is_secret')}): {node['summary']}"
                )

        lines.append("\n--- Timelines & Cover Stories ---")
        for edge in snapshot.edges:
            etype = edge.get("edge_type")
            if etype == "WAS_AT":
                lines.append(
                    f"- Timeline: {edge['source']} WAS_AT {edge['target']} [{edge.get('t_start')}, {edge.get('t_end') or 'present'})"
                )
            elif etype == "AUTHORIZED_LIE" and edge.get("active"):
                lines.append(
                    f"- Cover Story for {edge['source']}: \"{edge.get('statement')}\""
                )
            elif etype == "BELIEVES":
                lines.append(
                    f"- Belief of {edge['source']}: \"{edge.get('statement')}\""
                )

        lines.extend(self._format_conversation_history(npc_id, conversation_history))
        return "\n".join(lines)

    def build_extractor_ontology_reference(
        self,
        world: TemporalWorldGraph,
        game_time: str | None = None,
    ) -> str:
        """Build canonical ID catalog for read-only structured claim extraction."""
        q_time = world.current_game_time if game_time is None else game_time
        snapshot = world.to_snapshot()
        lines: list[str] = [
            f"=== CANONICAL WORLD GRAPH ONTOLOGY (Game Time: {q_time}) ===",
            "Use these exact IDs whenever the NPC dialogue refers to a known entity or fact.",
            "If the NPC positively claims or promises an entity/room/item that is NOT in this list, "
            "preserve a snake_case phantom ID (e.g., 'golden_skeleton_key', 'secret_attic', 'ghost_gardener') "
            "so the ontology verifier can flag it!",
            "",
            "Characters:",
        ]
        for node in snapshot.nodes:
            if node.get("node_type") == "character":
                lines.append(
                    f"  - {node['id']}: {node['name']} ({node['role']}, status={node['status']}, death_time={node.get('death_time')})"
                )

        lines.append("Locations:")
        for node in snapshot.nodes:
            if node.get("node_type") == "location":
                lines.append(f"  - {node['id']}: {node['name']} (locked={node.get('is_locked')})")

        lines.append("Items:")
        for node in snapshot.nodes:
            if node.get("node_type") == "item":
                lines.append(f"  - {node['id']}: {node['name']} — {node.get('description', '')}")

        lines.append("Facts / Secrets:")
        for node in snapshot.nodes:
            if node.get("node_type") == "fact":
                lines.append(
                    f"  - {node['id']} (is_secret={node.get('is_secret')}): {node['summary']}"
                )

        lines.append("Events:")
        for node in snapshot.nodes:
            if node.get("node_type") == "event":
                lines.append(
                    f"  - {node['id']} (@ {node.get('timestamp')} in {node.get('location_id')}): {node['summary']}"
                )

        return "\n".join(lines)

    @staticmethod
    def _format_conversation_history(
        npc_id: str,
        conversation_history: list[dict[str, Any]] | None,
        max_turns: int = 8,
    ) -> list[str]:
        lines: list[str] = ["", "=== RECENT INTERROGATION HISTORY WITH THIS SUSPECT ==="]
        if not conversation_history:
            lines.append("- Start of interrogation.")
            return lines

        filtered = [
            entry
            for entry in conversation_history
            if entry.get("npc_id") in (None, npc_id)
        ][-max_turns:]
        if not filtered:
            lines.append("- Start of interrogation with this suspect.")
            return lines

        for entry in filtered:
            speaker = entry.get("speaker") or entry.get("role", "turn")
            text = entry.get("text") or entry.get("content", "")
            lines.append(f"- {speaker}: {text}")
        return lines
