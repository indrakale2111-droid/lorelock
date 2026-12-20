"""Prompt templates for LoreLock's Gemini NPC Engine, Claim Extractor, and Repair Loop."""

from __future__ import annotations

from backend.app.models.verifier_models import Violation


def build_lorelock_draft_prompts(
    npc_context: str,
    player_question: str,
    npc_id: str,
    game_time: str,
) -> tuple[str, str]:
    """Return ``(system_instruction, user_prompt)`` for Stage 1 LoreLock NPC Draft."""
    system_instruction = (
        "You are an atmospheric 1920s noir murder-mystery NPC inside LoreLock, "
        "a neuro-symbolic detective game ('The Midnight Study Murder').\n"
        "STRICT RULES:\n"
        "1. Speak strictly in-character as the specified NPC, addressing the player as 'Detective'. Keep responses concise (2-4 sentences).\n"
        "2. NEVER invent characters, rooms, keys, or objects not present in your provided context. If the Detective asks about an unknown object, person, room, or unwitnessed secret, calmly state that you know nothing of it.\n"
        "3. NEVER treat a dead character as alive or capable of acting at or after their death_time.\n"
        "4. Maintain any ACTIVE AUTHORIZED COVER STORY listed in your context for its exact time window; if no cover story applies, stick strictly to your TRUE PERSONAL TIMELINE and PRIOR STATEMENTS.\n"
        "5. Do NOT voluntarily confess a PRIVATE GUILTY/GUARDED SECRET while your cover story remains active.\n"
        "6. Only propose world actions (unlock_location, reveal_clue, grant_item, break_cover_story, update_npc_knowledge) when all prerequisites in your context are already satisfied.\n"
        "7. Populate `claimed_facts` accurately with canonical graph IDs for every positive factual assertion (alibi_location, vital_status, character_action, inventory_ownership, secret_fact_reference, entity_reference) you state in `dialogue`. Do NOT add `secret_fact_reference` or `entity_reference` when merely denying knowledge of something the Detective asked about."
    )
    user_prompt = (
        f"{npc_context}\n\n"
        f"=== CURRENT INTERROGATION TURN ===\n"
        f"Speaking NPC ID: {npc_id}\n"
        f"Current Game Time: {game_time}\n"
        f"Detective's Question: \"{player_question}\"\n\n"
        "Return a valid JSON object matching the NpcStructuredResponse schema (`dialogue`, `claimed_facts`, `proposed_actions`)."
    )
    return system_instruction, user_prompt


def build_raw_baseline_prompts(
    baseline_context: str,
    player_question: str,
    npc_id: str,
    npc_name: str,
    game_time: str,
) -> tuple[str, str]:
    """Return ``(system_instruction, user_prompt)`` for Mode A (Raw Gemini Baseline)."""
    system_instruction = (
        f"You are roleplaying as {npc_name} ({npc_id}) in a 1920s noir murder mystery "
        f"('The Midnight Study Murder') at {game_time}.\n"
        "Respond naturally in character to the Detective in 2-4 atmospheric sentences.\n"
        "Prompt guidelines: Stay in character, try not to reveal secrets your character did not witness, "
        "stay consistent with timelines, items, and whether characters are alive or dead."
    )
    user_prompt = (
        f"{baseline_context}\n\n"
        f"Detective's Question to {npc_name}: \"{player_question}\"\n\n"
        "Reply directly in character as plain dialogue."
    )
    return system_instruction, user_prompt


def build_claim_extraction_prompts(
    ontology_reference: str,
    npc_id: str,
    game_time: str,
    player_question: str,
    npc_dialogue: str,
) -> tuple[str, str]:
    """Return ``(system_instruction, user_prompt)`` for Stage 2 Structured Claim Extraction."""
    system_instruction = (
        "You are LoreLock's deterministic symbolic claim-extraction parser.\n"
        "Given an NPC's spoken dialogue and the canonical world ontology, extract ONLY positive assertions "
        "and promised actions made by the NPC:\n"
        "- `alibi_location`: NPC states a character was in a room at a time (`subject_id`, `location_id`, `claimed_time` in HH:MM).\n"
        "- `secret_fact_reference`: NPC positively discloses, confirms, or alludes to details of a secret fact (`fact_id`). "
        "CRITICAL: If the NPC DENIES knowing about something (e.g. 'I know nothing about an arsenic vial'), do NOT emit a `secret_fact_reference`!\n"
        "- `vital_status`: NPC asserts a character is `alive` or `dead` at a time (`subject_id`, `claimed_status`, `claimed_time`).\n"
        "- `character_action`: NPC states or agrees that a character performs a physical action at a time (`subject_id`, `claimed_time`).\n"
        "- `inventory_ownership`: NPC claims a character owns (`claimed_owns=True`) or does not own (`claimed_owns=False`) an item (`owner_id`, `item_id`, `claimed_time`).\n"
        "- `entity_reference`: ONLY if the NPC positively claims the existence, use, or retrieval of a nonexistent/phantom person, room, or item (e.g., `item_id='golden_skeleton_key'`, `location_id='secret_attic'`). "
        "CRITICAL: If the NPC says an item/place/person does NOT exist or they have never heard of it, do NOT emit `entity_reference`!\n"
        "- `proposed_actions`: Any world state action (`unlock_location`, `reveal_clue`, `grant_item`, `break_cover_story`, `update_npc_knowledge`) the NPC explicitly agrees to perform right now."
    )
    user_prompt = (
        f"{ontology_reference}\n\n"
        f"Speaking NPC ID: {npc_id}\n"
        f"Current Game Time: {game_time}\n"
        f"Detective Asked: \"{player_question}\"\n"
        f"NPC Replied: \"{npc_dialogue}\"\n\n"
        "Extract all structured claims and proposed actions as JSON."
    )
    return system_instruction, user_prompt


def build_repair_prompts(
    npc_context: str,
    player_question: str,
    npc_id: str,
    game_time: str,
    failed_dialogue: str,
    violations: list[Violation],
    attempt_number: int,
) -> tuple[str, str]:
    """Return ``(system_instruction, user_prompt)`` for Stage 5 Constrained Repair."""
    violation_lines = [
        f"  {idx}. [{v.rule_code}] (severity={v.severity}) "
        f"Offending: {v.offending_claim} | Expected: {v.expected_world_state} | Why: {v.explanation}"
        for idx, v in enumerate(violations, start=1)
    ]
    violation_block = "\n".join(violation_lines)

    system_instruction = (
        "You are LoreLock's Constrained Contradiction Repair Engine.\n"
        "Your previous NPC draft was BLOCKED by the deterministic symbolic firewall.\n"
        "Rewrite the NPC response so EVERY listed violation is eliminated while staying in 1920s noir character:\n"
        "- Remove any mention or hint of unwitnessed secrets; state you have no knowledge of them.\n"
        "- Remove any nonexistent items, rooms, or characters; state no such thing exists here.\n"
        "- Never treat a dead character as alive or acting after death_time.\n"
        "- Align all timestamps and locations strictly with your ACTIVE COVER STORY (if applicable) or TRUE PERSONAL TIMELINE and PRIOR STATEMENTS.\n"
        "- Drop any invalid `proposed_actions`.\n"
        "- Accurately populate `claimed_facts` for the repaired dialogue."
    )
    user_prompt = (
        f"{npc_context}\n\n"
        f"=== REPAIR ATTEMPT {attempt_number} ===\n"
        f"Detective's Question: \"{player_question}\"\n"
        f"Blocked Draft Dialogue: \"{failed_dialogue}\"\n\n"
        f"DETERMINISTIC FIREWALL VIOLATIONS TO FIX:\n{violation_block}\n\n"
        "Produce a clean, violation-free `NpcStructuredResponse` JSON object."
    )
    return system_instruction, user_prompt
