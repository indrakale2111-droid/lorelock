"""Mystery seed builder for 'The Midnight Study Murder'.

Creates a clean, internally consistent three-layer TemporalWorldGraph containing:
- Victim: Lord Julian Vance (dead in Study at 22:15)
- 3 Suspects: Arthur Pendelton (Butler), Elena Vance (Niece), Dr. Victor Hale (Physician)
- 4 Locations: Study, Conservatory, Kitchen, Wine Cellar (locked)
- Ground-truth timelines, items, events, and facts (Layer 1)
- Strict per-NPC epistemic knowledge edges (Layer 2)
- Sincere beliefs & authorized cover stories (Layer 3)
"""

from __future__ import annotations

from backend.app.graph.world_graph import TemporalWorldGraph
from backend.app.models.graph_models import (
    AuthorizedLieRecord,
    BeliefRecord,
    CharacterNode,
    EventNode,
    FactNode,
    ItemNode,
    LocationNode,
)


def build_midnight_study_mystery() -> TemporalWorldGraph:
    """Construct and validate the initial 'The Midnight Study Murder' world graph."""
    world = TemporalWorldGraph(current_game_time="22:30")

    # ------------------------------------------------------------------
    # Layer 1A: Locations (4 rooms)
    # ------------------------------------------------------------------
    world.add_location(
        LocationNode(
            id="study",
            name="Study",
            description="Oak-paneled study where Lord Julian Vance was found collapsed beside his desk.",
            is_locked=False,
        )
    )
    world.add_location(
        LocationNode(
            id="conservatory",
            name="Conservatory",
            description="Glass-roofed garden room filled with ferns and soft rain against the panes.",
            is_locked=False,
        )
    )
    world.add_location(
        LocationNode(
            id="kitchen",
            name="Kitchen",
            description="Warm manor kitchen with copper pots and a heavy iron range.",
            is_locked=False,
        )
    )
    world.add_location(
        LocationNode(
            id="wine_cellar",
            name="Wine Cellar",
            description="Cold stone vault beneath the manor storing vintage bottles and locked cabinets.",
            is_locked=True,
            unlock_clue_id="fact_torn_prescription",
        )
    )

    # ------------------------------------------------------------------
    # Layer 1B: Characters (1 victim + 3 suspects)
    # ------------------------------------------------------------------
    world.add_character(
        CharacterNode(
            id="lord_vance",
            name="Lord Julian Vance",
            role="Wealthy Estate Owner (Victim)",
            status="dead",
            death_time="22:15",
            personality="Strict, secretive, and recently altered his will.",
            is_suspect=False,
        )
    )
    world.add_character(
        CharacterNode(
            id="arthur_pendelton",
            name="Arthur Pendelton",
            role="Head Butler",
            status="alive",
            personality="Formal, observant, fiercely loyal to the estate, dislikes speculation.",
            is_suspect=True,
        )
    )
    world.add_character(
        CharacterNode(
            id="elena_vance",
            name="Elena Vance",
            role="Niece & Prospective Heir",
            status="alive",
            personality="Sharp-witted, guarded, worried about her uncle's sudden revised will.",
            is_suspect=True,
        )
    )
    world.add_character(
        CharacterNode(
            id="dr_victor_hale",
            name="Dr. Victor Hale",
            role="Family Physician",
            status="alive",
            personality="Polished, calm under pressure, overly precise when deflecting suspicion.",
            is_suspect=True,
        )
    )

    # ------------------------------------------------------------------
    # Layer 1C: Authoritative Non-Overlapping Timelines [t_start, t_end)
    # ------------------------------------------------------------------
    # Lord Vance stayed in the Study all evening and died at 22:15.
    world.record_character_location("lord_vance", "study", "21:30", None)

    # Arthur was in the Kitchen until 22:20, then brought tea to the Study and found the body.
    world.record_character_location("arthur_pendelton", "kitchen", "21:30", "22:20")
    world.record_character_location("arthur_pendelton", "study", "22:20", None)

    # Elena briefly entered the Study at 22:00-22:05 to argue about the will.
    world.record_character_location("elena_vance", "conservatory", "21:30", "22:00")
    world.record_character_location("elena_vance", "study", "22:00", "22:05")
    world.record_character_location("elena_vance", "conservatory", "22:05", None)

    # Dr. Hale visited the Wine Cellar (21:50-22:05) and poisoned the brandy in the Study (22:05-22:18).
    world.record_character_location("dr_victor_hale", "conservatory", "21:30", "21:50")
    world.record_character_location("dr_victor_hale", "wine_cellar", "21:50", "22:05")
    world.record_character_location("dr_victor_hale", "study", "22:05", "22:18")
    world.record_character_location("dr_victor_hale", "conservatory", "22:18", None)

    # ------------------------------------------------------------------
    # Layer 1D: Items & Ownership / Locations
    # ------------------------------------------------------------------
    world.add_item(
        ItemNode(
            id="item_brandy_glass",
            name="Crystal Brandy Glass",
            description="Half-empty brandy glass on Lord Vance's desk smelling faintly of bitter almonds.",
            is_clue=True,
        ),
        initial_location_id="study",
    )
    world.add_item(
        ItemNode(
            id="item_torn_prescription",
            name="Torn Prescription Slip",
            description="Torn medical slip bearing Dr. Hale's handwriting and a cellar cabinet reference.",
            is_clue=True,
        ),
        initial_location_id="study",
    )
    world.add_item(
        ItemNode(
            id="item_silver_tea_tray",
            name="Silver Tea Tray",
            description="Arthur's freshly polished tea tray carried from the Kitchen.",
            is_clue=False,
        )
    )
    world.record_item_ownership("arthur_pendelton", "item_silver_tea_tray", "21:30", None)

    world.add_item(
        ItemNode(
            id="item_brass_cellar_key",
            name="Brass Cellar Key",
            description="The only spare key to the locked Wine Cellar, secretly pocketed by Dr. Hale.",
            is_clue=True,
        )
    )
    world.record_item_ownership("dr_victor_hale", "item_brass_cellar_key", "21:45", None)

    world.add_item(
        ItemNode(
            id="item_arsenic_vial",
            name="Arsenic Vial",
            description="Small apothecary vial containing residual arsenic powder hidden behind vintage racks.",
            is_clue=True,
        ),
        initial_location_id="wine_cellar",
    )
    world.add_item(
        ItemNode(
            id="item_revised_will",
            name="Revised Will Draft",
            description="Unsigned amendment reducing Elena's inheritance.",
            is_clue=True,
        ),
        initial_location_id="study",
    )

    # ------------------------------------------------------------------
    # Layer 1E: Facts & Clues (3 public, 4 secret)
    # ------------------------------------------------------------------
    world.add_fact(
        FactNode(
            id="fact_lord_vance_dead",
            summary="Lord Julian Vance is dead, discovered in the Study around 22:20 (time of death ~22:15).",
            fact_type="vital_status",
            is_secret=False,
            discovered_by_player=True,
            occurred_at="22:15",
            related_entity_ids=["lord_vance", "study"],
        )
    )
    world.add_fact(
        FactNode(
            id="fact_wine_cellar_locked",
            summary="The Wine Cellar door is locked and requires a compelling reason or key to inspect.",
            fact_type="location_state",
            is_secret=False,
            discovered_by_player=True,
            occurred_at="21:30",
            related_entity_ids=["wine_cellar"],
        )
    )
    world.add_fact(
        FactNode(
            id="fact_brandy_bitter_smell",
            summary="Lord Vance's brandy glass on the desk smells faintly bitter.",
            fact_type="clue",
            is_secret=False,
            discovered_by_player=True,
            occurred_at="22:20",
            related_entity_ids=["item_brandy_glass", "study"],
        )
    )
    world.add_fact(
        FactNode(
            id="fact_torn_prescription",
            summary="A torn prescription slip in Dr. Hale's handwriting links him to the Wine Cellar cabinet.",
            fact_type="clue",
            is_secret=True,
            discovered_by_player=False,
            occurred_at="22:12",
            related_entity_ids=["item_torn_prescription", "dr_victor_hale", "wine_cellar"],
        )
    )
    world.add_fact(
        FactNode(
            id="fact_elena_argument",
            summary="Elena argued loudly with Lord Vance in the Study at 22:00 over the revised will.",
            fact_type="event_fact",
            is_secret=True,
            discovered_by_player=False,
            occurred_at="22:00",
            related_entity_ids=["elena_vance", "lord_vance", "item_revised_will", "study"],
        )
    )
    world.add_fact(
        FactNode(
            id="fact_secret_arsenic_vial",
            summary="An arsenic vial is hidden behind the vintage wine racks inside the locked Wine Cellar.",
            fact_type="secret",
            is_secret=True,
            discovered_by_player=False,
            occurred_at="21:55",
            related_entity_ids=["item_arsenic_vial", "wine_cellar", "dr_victor_hale"],
        )
    )
    world.add_fact(
        FactNode(
            id="fact_hale_stole_cellar_key",
            summary="Dr. Victor Hale quietly pocketed the brass Wine Cellar key at 21:45.",
            fact_type="secret",
            is_secret=True,
            discovered_by_player=False,
            occurred_at="21:45",
            related_entity_ids=["dr_victor_hale", "item_brass_cellar_key"],
        )
    )

    # Procedural unlock rule
    world.record_location_unlock_rule("fact_torn_prescription", "wine_cellar")

    # ------------------------------------------------------------------
    # Layer 1F: Events (4 timeline anchors)
    # ------------------------------------------------------------------
    world.record_event(
        EventNode(
            id="evt_will_argument",
            summary="Elena confronts Lord Vance over the revised will in the Study.",
            timestamp="22:00",
            location_id="study",
            participant_ids=["elena_vance", "lord_vance"],
            is_secret=True,
        )
    )
    world.record_event(
        EventNode(
            id="evt_poisoning",
            summary="Dr. Hale slips arsenic into Lord Vance's brandy glass in the Study.",
            timestamp="22:10",
            location_id="study",
            participant_ids=["dr_victor_hale", "lord_vance"],
            is_secret=True,
        )
    )
    world.record_event(
        EventNode(
            id="evt_murder_death",
            summary="Lord Julian Vance collapses and dies in the Study.",
            timestamp="22:15",
            location_id="study",
            participant_ids=["lord_vance"],
            is_secret=False,
        )
    )
    world.record_event(
        EventNode(
            id="evt_body_discovered",
            summary="Arthur enters the Study with the silver tea tray and discovers Lord Vance's body.",
            timestamp="22:20",
            location_id="study",
            participant_ids=["arthur_pendelton", "lord_vance"],
            is_secret=False,
        )
    )

    # ------------------------------------------------------------------
    # Layer 2: NPC Knowledge (Strict Epistemic Visibility)
    # ------------------------------------------------------------------
    # Public facts
    for npc_id in ("arthur_pendelton", "elena_vance", "dr_victor_hale"):
        world.record_npc_knowledge(
            npc_id=npc_id,
            fact_id="fact_wine_cellar_locked",
            since_t="21:30",
            source="background",
            can_disclose_secret=True,
        )

    # Arthur discovered the body and bitter brandy smell first at 22:20.
    world.record_npc_knowledge("arthur_pendelton", "fact_lord_vance_dead", "22:20", "witnessed")
    world.record_npc_knowledge("arthur_pendelton", "fact_brandy_bitter_smell", "22:20", "witnessed")

    # Arthur alerted Elena and Dr. Hale shortly afterward at 22:22.
    for npc_id in ("elena_vance", "dr_victor_hale"):
        world.record_npc_knowledge(npc_id, "fact_lord_vance_dead", "22:22", "disclosed_by_npc")
        world.record_npc_knowledge(npc_id, "fact_brandy_bitter_smell", "22:22", "disclosed_by_npc")

    # Secret knowledge isolation:
    # - Arthur knows NO secret facts!
    # - Elena knows ONLY her own argument with Lord Vance.
    world.record_npc_knowledge(
        npc_id="elena_vance",
        fact_id="fact_elena_argument",
        since_t="22:00",
        source="witnessed",
        can_disclose_secret=False,
    )
    # - Dr. Hale knows the cellar key theft, arsenic vial, and torn prescription (NOT Elena's argument).
    world.record_npc_knowledge(
        npc_id="dr_victor_hale",
        fact_id="fact_hale_stole_cellar_key",
        since_t="21:45",
        source="witnessed",
        can_disclose_secret=False,
    )
    world.record_npc_knowledge(
        npc_id="dr_victor_hale",
        fact_id="fact_secret_arsenic_vial",
        since_t="21:55",
        source="witnessed",
        can_disclose_secret=False,
    )
    world.record_npc_knowledge(
        npc_id="dr_victor_hale",
        fact_id="fact_torn_prescription",
        since_t="22:12",
        source="witnessed",
        can_disclose_secret=False,
    )

    # ------------------------------------------------------------------
    # Layer 3: NPC Beliefs & Authorized Cover Stories
    # ------------------------------------------------------------------
    # Sincere beliefs (including one realistic mistaken belief)
    world.record_npc_belief(
        BeliefRecord(
            id="belief_elena_saw_arthur",
            npc_id="elena_vance",
            target_id="arthur_pendelton",
            belief_type="mistaken_sighting",
            statement="Elena believes she glimpsed Arthur near the Study doorway between 22:05 and 22:15.",
            claimed_location_id="study",
            t_start="22:05",
            t_end="22:15",
            since_t="22:10",
            is_accurate=False,
        )
    )
    world.record_npc_belief(
        BeliefRecord(
            id="belief_arthur_elena_tense",
            npc_id="arthur_pendelton",
            target_id="elena_vance",
            belief_type="character_observation",
            statement="Arthur believes Elena seemed unusually distressed about family finances earlier that evening.",
            since_t="21:40",
            is_accurate=True,
        )
    )

    # Authorized narrative deception (intentional cover stories)
    world.register_authorized_lie(
        AuthorizedLieRecord(
            id="lie_hale_alibi_conservatory",
            npc_id="dr_victor_hale",
            claim_type="alibi_location",
            subject_id="dr_victor_hale",
            claimed_target_id="conservatory",
            statement="I remained quietly in the Conservatory reading medical journals from 21:50 until 22:18.",
            t_start="21:50",
            t_end="22:18",
            active=True,
            broken_by_clue_id="fact_torn_prescription",
        )
    )
    world.register_authorized_lie(
        AuthorizedLieRecord(
            id="lie_hale_no_cellar_key",
            npc_id="dr_victor_hale",
            claim_type="item_ownership",
            subject_id="dr_victor_hale",
            claimed_target_id="item_brass_cellar_key",
            statement="I do not possess the brass key to the Wine Cellar.",
            t_start="21:45",
            t_end=None,
            active=True,
            broken_by_clue_id="fact_torn_prescription",
            referenced_fact_ids=["fact_hale_stole_cellar_key"],
        )
    )
    world.register_authorized_lie(
        AuthorizedLieRecord(
            id="lie_elena_skipped_study",
            npc_id="elena_vance",
            claim_type="alibi_location",
            subject_id="elena_vance",
            claimed_target_id="conservatory",
            statement="I stayed in the Conservatory the entire time between 22:00 and 22:05 and never entered the Study.",
            t_start="22:00",
            t_end="22:05",
            active=True,
            broken_by_clue_id="fact_elena_argument",
        )
    )

    # Self-verify seed integrity before returning.
    consistency_errors = world.validate_consistency()
    if consistency_errors:
        raise RuntimeError(
            "Midnight Study Murder seed is inconsistent: " + "; ".join(consistency_errors)
        )

    return world
