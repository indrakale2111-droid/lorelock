"""Three-layer NetworkX Temporal Knowledge Graph for LoreLock.

Architecture:
    Backed by a ``networkx.MultiDiGraph`` where every node and edge is tagged
    with its semantic ``layer``:
    - ``world_truth``          — Authoritative ground truth (entities, WAS_AT, POSSESSES, LOCATED_IN, UNLOCKS, events)
    - ``npc_knowledge``        — Per-NPC epistemic scope (KNOWS edges with ``since_t`` & ``source``)
    - ``npc_belief_deception`` — Sincere beliefs (BELIEVES), intentional cover stories (AUTHORIZED_LIE),
                                 and session statement memory (STATED_CLAIM)

All temporal intervals use half-open ``[t_start, t_end)`` semantics.
Point-in-time knowledge acquisition uses inclusive ``since_t <= query_time``.
"""

from __future__ import annotations

import copy
from typing import Any

import networkx as nx

from backend.app.graph.time_utils import (
    intervals_overlap,
    is_time_in_interval,
    normalize_game_time_str,
    parse_game_time,
)
from backend.app.models.graph_models import (
    AuthorizedLieRecord,
    BeliefRecord,
    CharacterNode,
    CharacterSummary,
    EventNode,
    FactNode,
    GraphSnapshot,
    ItemNode,
    KnowledgeRecord,
    KnowledgeSource,
    KnownFactView,
    LocationNode,
    NpcVisibleWorld,
    StatedClaimRecord,
    TimelineEntry,
    VitalStatus,
)


class TemporalWorldGraph:
    """Authoritative three-layer temporal knowledge graph backed by NetworkX."""

    def __init__(self, current_game_time: str = "22:30") -> None:
        self.graph: nx.MultiDiGraph = nx.MultiDiGraph()
        self.current_game_time: str = normalize_game_time_str(current_game_time)

    # ------------------------------------------------------------------
    # Internal node lookup / validation helpers
    # ------------------------------------------------------------------

    def has_node(self, node_id: str) -> bool:
        """Return True if ``node_id`` exists in the graph."""
        return node_id in self.graph

    def get_node(self, node_id: str) -> dict[str, Any]:
        """Return raw attribute dict for ``node_id`` or raise KeyError."""
        if node_id not in self.graph:
            raise KeyError(f"Node '{node_id}' does not exist in the world graph.")
        return dict(self.graph.nodes[node_id])

    def _require_node(self, node_id: str, expected_type: str | None = None) -> dict[str, Any]:
        if node_id not in self.graph:
            raise ValueError(f"Node '{node_id}' does not exist in the world graph.")
        data = self.graph.nodes[node_id]
        if expected_type is not None and data.get("node_type") != expected_type:
            raise ValueError(
                f"Expected node '{node_id}' to have type '{expected_type}', "
                f"got '{data.get('node_type')}'."
            )
        return data

    def _resolve_time(self, game_time: str | int | None) -> str:
        return (
            self.current_game_time
            if game_time is None
            else normalize_game_time_str(game_time)
        )

    # ------------------------------------------------------------------
    # Layer 1: Authoritative World Truth
    # ------------------------------------------------------------------

    def add_character(self, character: CharacterNode) -> CharacterNode:
        """Add or update a CharacterNode in Layer 1 (world_truth)."""
        self.graph.add_node(character.id, **character.model_dump())
        return character

    def add_location(self, location: LocationNode) -> LocationNode:
        """Add or update a LocationNode in Layer 1 (world_truth)."""
        self.graph.add_node(location.id, **location.model_dump())
        return location

    def add_item(
        self,
        item: ItemNode,
        initial_location_id: str | None = None,
    ) -> ItemNode:
        """Add or update an ItemNode in Layer 1, optionally placing it in a room."""
        self.graph.add_node(item.id, **item.model_dump())
        if initial_location_id is not None:
            self.record_item_location(item.id, initial_location_id)
        return item

    def add_fact(self, fact: FactNode) -> FactNode:
        """Add or update a FactNode in Layer 1 (world_truth)."""
        self.graph.add_node(fact.id, **fact.model_dump())
        return fact

    def record_character_location(
        self,
        character_id: str,
        location_id: str,
        t_start: str,
        t_end: str | None = None,
    ) -> None:
        """Record authoritative ``WAS_AT`` presence using half-open interval ``[t_start, t_end)``.

        Rejects overlapping location intervals for the same character so no one
        can physically exist in two rooms at once.
        """
        self._require_node(character_id, "character")
        self._require_node(location_id, "location")

        norm_start = normalize_game_time_str(t_start)
        norm_end = None if t_end is None else normalize_game_time_str(t_end)
        if norm_end is not None and parse_game_time(norm_end) <= parse_game_time(norm_start):
            raise ValueError(
                f"Invalid WAS_AT interval [{norm_start}, {norm_end}): t_end must be after t_start."
            )

        for _, existing_loc, data in self.graph.out_edges(character_id, data=True):
            if data.get("edge_type") != "WAS_AT":
                continue
            if intervals_overlap(norm_start, norm_end, data["t_start"], data.get("t_end")):
                raise ValueError(
                    f"Overlapping location interval for '{character_id}': "
                    f"[{norm_start}, {norm_end}) into '{location_id}' conflicts with "
                    f"[{data['t_start']}, {data.get('t_end')}) in '{existing_loc}'."
                )

        edge_key = f"was_at:{location_id}:{norm_start}"
        self.graph.add_edge(
            character_id,
            location_id,
            key=edge_key,
            edge_type="WAS_AT",
            layer="world_truth",
            t_start=norm_start,
            t_end=norm_end,
        )

    def record_item_ownership(
        self,
        character_id: str,
        item_id: str,
        t_start: str,
        t_end: str | None = None,
    ) -> None:
        """Record authoritative ``POSSESSES`` ownership using half-open ``[t_start, t_end)``.

        Rejects overlapping dual ownership of the same item across characters.
        """
        self._require_node(character_id, "character")
        self._require_node(item_id, "item")

        norm_start = normalize_game_time_str(t_start)
        norm_end = None if t_end is None else normalize_game_time_str(t_end)
        if norm_end is not None and parse_game_time(norm_end) <= parse_game_time(norm_start):
            raise ValueError(
                f"Invalid POSSESSES interval [{norm_start}, {norm_end}): t_end must be after t_start."
            )

        for existing_owner, _, data in self.graph.in_edges(item_id, data=True):
            if data.get("edge_type") != "POSSESSES":
                continue
            if intervals_overlap(norm_start, norm_end, data["t_start"], data.get("t_end")):
                raise ValueError(
                    f"Overlapping ownership for item '{item_id}': "
                    f"'{character_id}' [{norm_start}, {norm_end}) conflicts with "
                    f"'{existing_owner}' [{data['t_start']}, {data.get('t_end')})."
                )

        edge_key = f"possesses:{item_id}:{norm_start}"
        self.graph.add_edge(
            character_id,
            item_id,
            key=edge_key,
            edge_type="POSSESSES",
            layer="world_truth",
            t_start=norm_start,
            t_end=norm_end,
        )

    def record_item_location(self, item_id: str, location_id: str) -> None:
        """Record that an item is physically located inside a location."""
        self._require_node(item_id, "item")
        self._require_node(location_id, "location")
        self.graph.add_edge(
            item_id,
            location_id,
            key=f"located_in:{location_id}",
            edge_type="LOCATED_IN",
            layer="world_truth",
        )

    def record_location_unlock_rule(self, clue_id: str, location_id: str) -> None:
        """Record that a clue (fact or item) unlocks a locked location."""
        clue_data = self._require_node(clue_id)
        if clue_data.get("node_type") not in ("fact", "item"):
            raise ValueError(
                f"Unlock prerequisite '{clue_id}' must be a 'fact' or 'item', "
                f"got '{clue_data.get('node_type')}'."
            )
        self._require_node(location_id, "location")
        self.graph.add_edge(
            clue_id,
            location_id,
            key=f"unlocks:{location_id}",
            edge_type="UNLOCKS",
            layer="world_truth",
        )

    def record_event(self, event: EventNode) -> EventNode:
        """Add an EventNode and link it to its location and participants in Layer 1."""
        self._require_node(event.location_id, "location")
        for participant_id in event.participant_ids:
            self._require_node(participant_id, "character")

        self.graph.add_node(event.id, **event.model_dump())
        self.graph.add_edge(
            event.id,
            event.location_id,
            key=f"occurred_at:{event.location_id}",
            edge_type="OCCURRED_AT",
            layer="world_truth",
            timestamp=event.timestamp,
        )
        for participant_id in event.participant_ids:
            self.graph.add_edge(
                participant_id,
                event.id,
                key=f"participated_in:{event.id}",
                edge_type="PARTICIPATED_IN",
                layer="world_truth",
                timestamp=event.timestamp,
            )
        return event

    def mark_fact_discovered_by_player(self, fact_id: str) -> None:
        """Mark a FactNode as discovered by the detective/player."""
        self._require_node(fact_id, "fact")
        self.graph.nodes[fact_id]["discovered_by_player"] = True

    def unlock_location(self, location_id: str) -> None:
        """Set a LocationNode's ``is_locked`` flag to False."""
        self._require_node(location_id, "location")
        self.graph.nodes[location_id]["is_locked"] = False

    def get_character_location(self, character_id: str, game_time: str | int) -> str | None:
        """Return the location_id where ``character_id`` actually was at ``game_time``."""
        self._require_node(character_id, "character")
        norm_time = normalize_game_time_str(game_time)
        for _, loc_id, data in self.graph.out_edges(character_id, data=True):
            if data.get("edge_type") != "WAS_AT":
                continue
            if is_time_in_interval(norm_time, data["t_start"], data.get("t_end")):
                return str(loc_id)
        return None

    def get_item_owner(self, item_id: str, game_time: str | int) -> str | None:
        """Return the character_id possessing ``item_id`` at ``game_time``, or None."""
        self._require_node(item_id, "item")
        norm_time = normalize_game_time_str(game_time)
        for owner_id, _, data in self.graph.in_edges(item_id, data=True):
            if data.get("edge_type") != "POSSESSES":
                continue
            if is_time_in_interval(norm_time, data["t_start"], data.get("t_end")):
                return str(owner_id)
        return None

    def get_character_status_at(
        self,
        character_id: str,
        game_time: str | int,
    ) -> VitalStatus:
        """Return ``'dead'`` if the character died at or before ``game_time``, else ``'alive'``."""
        node = self._require_node(character_id, "character")
        if node.get("status") == "dead" and node.get("death_time") is not None:
            if parse_game_time(node["death_time"]) <= parse_game_time(game_time):
                return "dead"
        return "alive"

    # ------------------------------------------------------------------
    # Layer 2: NPC Knowledge (Epistemic Visibility)
    # ------------------------------------------------------------------

    def record_npc_knowledge(
        self,
        npc_id: str,
        fact_id: str,
        since_t: str,
        source: KnowledgeSource = "witnessed",
        can_disclose_secret: bool = True,
    ) -> KnowledgeRecord:
        """Record that ``npc_id`` acquired ``fact_id`` at ``since_t`` (Layer 2)."""
        self._require_node(npc_id, "character")
        self._require_node(fact_id, "fact")

        record = KnowledgeRecord(
            npc_id=npc_id,
            fact_id=fact_id,
            since_t=since_t,
            source=source,
            can_disclose_secret=can_disclose_secret,
        )
        edge_key = f"knows:{fact_id}"
        existing_bundle = self.graph.get_edge_data(npc_id, fact_id) or {}
        existing_edge = existing_bundle.get(edge_key)
        if existing_edge and existing_edge.get("edge_type") == "KNOWS":
            if parse_game_time(existing_edge["since_t"]) <= parse_game_time(record.since_t):
                merged_disclose = bool(
                    existing_edge.get("can_disclose_secret", False)
                    or record.can_disclose_secret
                )
                record = KnowledgeRecord(
                    npc_id=npc_id,
                    fact_id=fact_id,
                    since_t=existing_edge["since_t"],
                    source=existing_edge["source"],
                    can_disclose_secret=merged_disclose,
                )

        self.graph.add_edge(
            npc_id,
            fact_id,
            key=edge_key,
            edge_type="KNOWS",
            layer="npc_knowledge",
            since_t=record.since_t,
            source=record.source,
            can_disclose_secret=record.can_disclose_secret,
        )
        return record

    def knows(
        self,
        npc_id: str,
        fact_id: str,
        game_time: str | int | None = None,
    ) -> bool:
        """Return True iff ``npc_id`` knows ``fact_id`` at ``game_time`` (``since_t <= t``)."""
        if npc_id not in self.graph or fact_id not in self.graph:
            return False
        query_min = parse_game_time(self._resolve_time(game_time))
        edge_dict = self.graph.get_edge_data(npc_id, fact_id)
        if not edge_dict:
            return False
        for data in edge_dict.values():
            if data.get("edge_type") != "KNOWS":
                continue
            if parse_game_time(data["since_t"]) <= query_min:
                return True
        return False

    # ------------------------------------------------------------------
    # Layer 3: NPC Beliefs & Authorized Deception
    # ------------------------------------------------------------------

    def record_npc_belief(self, belief: BeliefRecord) -> BeliefRecord:
        """Record a sincere (possibly mistaken) NPC belief in Layer 3."""
        self._require_node(belief.npc_id, "character")
        self._require_node(belief.target_id)
        if belief.claimed_location_id is not None:
            self._require_node(belief.claimed_location_id, "location")

        self.graph.add_edge(
            belief.npc_id,
            belief.target_id,
            key=belief.id,
            edge_type="BELIEVES",
            **belief.model_dump(),
        )
        return belief

    def register_authorized_lie(self, lie: AuthorizedLieRecord) -> AuthorizedLieRecord:
        """Register an intentional cover story in Layer 3 with strict safety checks.

        Authorized deception MUST NEVER bypass:
        1. Entity existence (cannot invent nonexistent subjects or targets).
        2. Physical vitality rules (cannot claim a dead character was elsewhere after death_time).
        3. Secret-disclosure rules (cannot reference an unwitnessed secret fact).
        """
        self._require_node(lie.npc_id, "character")
        subject = self._require_node(lie.subject_id)
        self._require_node(lie.claimed_target_id)

        if lie.broken_by_clue_id is not None:
            self._require_node(lie.broken_by_clue_id)

        # Vitality safety rule
        if (
            subject.get("node_type") == "character"
            and subject.get("status") == "dead"
            and subject.get("death_time") is not None
            and lie.claim_type == "alibi_location"
        ):
            death_min = parse_game_time(subject["death_time"])
            death_loc = self.get_character_location(lie.subject_id, subject["death_time"])
            end_extends_past_death = (
                lie.t_end is None or parse_game_time(lie.t_end) > death_min
            )
            if end_extends_past_death and lie.claimed_target_id != death_loc:
                raise ValueError(
                    f"Authorized lie '{lie.id}' violates vitality safety: dead character "
                    f"'{lie.subject_id}' (died at {subject['death_time']}) cannot have a "
                    f"cover-story alibi at '{lie.claimed_target_id}' extending past death."
                )

        # Secret-disclosure safety rule
        for fact_id in lie.referenced_fact_ids:
            fact_node = self._require_node(fact_id, "fact")
            if fact_node.get("is_secret") and not self.knows(lie.npc_id, fact_id, lie.t_start):
                raise ValueError(
                    f"Authorized lie '{lie.id}' violates secret-disclosure safety: "
                    f"NPC '{lie.npc_id}' does not know secret fact '{fact_id}' at {lie.t_start}."
                )

        self.graph.add_edge(
            lie.npc_id,
            lie.claimed_target_id,
            key=lie.id,
            edge_type="AUTHORIZED_LIE",
            **lie.model_dump(),
        )
        return lie

    def deactivate_authorized_lie(self, npc_id: str, lie_id: str) -> bool:
        """Mark an active cover story as broken/inactive (e.g., after counter-evidence)."""
        self._require_node(npc_id, "character")
        for _, target_id, key, data in self.graph.out_edges(npc_id, keys=True, data=True):
            if data.get("edge_type") == "AUTHORIZED_LIE" and key == lie_id:
                self.graph[npc_id][target_id][key]["active"] = False
                return True
        return False

    def record_npc_statement(self, statement: StatedClaimRecord) -> StatedClaimRecord:
        """Log a previously stated claim by an NPC to preserve cross-turn consistency."""
        self._require_node(statement.npc_id, "character")
        self._require_node(statement.subject_id)
        self.graph.add_edge(
            statement.npc_id,
            statement.subject_id,
            key=statement.id,
            edge_type="STATED_CLAIM",
            **statement.model_dump(),
        )
        return statement

    def get_npc_beliefs(
        self,
        npc_id: str,
        game_time: str | int | None = None,
    ) -> list[BeliefRecord]:
        """Return all Layer 3 beliefs held by ``npc_id`` at ``game_time``."""
        self._require_node(npc_id, "character")
        query_min = parse_game_time(self._resolve_time(game_time))
        beliefs: list[BeliefRecord] = []
        for _, _, data in self.graph.out_edges(npc_id, data=True):
            if data.get("edge_type") != "BELIEVES":
                continue
            if parse_game_time(data.get("since_t", "00:00")) <= query_min:
                payload = {k: v for k, v in data.items() if k != "edge_type"}
                beliefs.append(BeliefRecord(**payload))
        return beliefs

    def get_active_authorized_lies(
        self,
        npc_id: str,
        about_time: str | int | None = None,
    ) -> list[AuthorizedLieRecord]:
        """Return active cover stories for ``npc_id`` (optionally covering ``about_time``)."""
        self._require_node(npc_id, "character")
        lies: list[AuthorizedLieRecord] = []
        for _, _, data in self.graph.out_edges(npc_id, data=True):
            if data.get("edge_type") != "AUTHORIZED_LIE" or not data.get("active", False):
                continue
            if about_time is not None:
                if not is_time_in_interval(about_time, data["t_start"], data.get("t_end")):
                    continue
            payload = {k: v for k, v in data.items() if k != "edge_type"}
            lies.append(AuthorizedLieRecord(**payload))
        return lies

    def get_npc_statements(self, npc_id: str) -> list[StatedClaimRecord]:
        """Return all prior ``STATED_CLAIM`` records made by ``npc_id``."""
        self._require_node(npc_id, "character")
        statements: list[StatedClaimRecord] = []
        for _, _, data in self.graph.out_edges(npc_id, data=True):
            if data.get("edge_type") != "STATED_CLAIM":
                continue
            payload = {k: v for k, v in data.items() if k != "edge_type"}
            statements.append(StatedClaimRecord(**payload))
        return sorted(statements, key=lambda s: (s.turn_number, s.game_time, s.id))

    # ------------------------------------------------------------------
    # Epistemic Visibility Projection, Consistency, Snapshot & Cloning
    # ------------------------------------------------------------------

    def get_npc_visible_world(
        self,
        npc_id: str,
        game_time: str | int | None = None,
    ) -> NpcVisibleWorld:
        """Build the strictly filtered world slice visible to ``npc_id`` at ``game_time``.

        Unwitnessed secret facts are completely excluded (neither IDs nor text
        are returned); only their count appears in ``hidden_secret_count``.
        """
        npc_raw = self._require_node(npc_id, "character")
        query_time = self._resolve_time(game_time)
        npc = CharacterNode(**npc_raw)

        known_facts: list[KnownFactView] = []
        hidden_secret_count = 0

        for node_id, data in self.graph.nodes(data=True):
            if data.get("node_type") != "fact":
                continue
            fact = FactNode(**data)
            if self.knows(npc_id, node_id, query_time):
                edge_dict = self.graph.get_edge_data(npc_id, node_id) or {}
                knows_edges = [
                    ed for ed in edge_dict.values() if ed.get("edge_type") == "KNOWS"
                ]
                earliest = min(knows_edges, key=lambda ed: parse_game_time(ed["since_t"]))
                known_facts.append(
                    KnownFactView(
                        fact=fact,
                        since_t=earliest["since_t"],
                        source=earliest["source"],
                        can_disclose_secret=earliest.get("can_disclose_secret", True),
                    )
                )
            elif fact.is_secret:
                hidden_secret_count += 1

        known_facts.sort(key=lambda kf: (parse_game_time(kf.since_t), kf.fact.id))

        # Own authoritative timeline up to query_time
        own_timeline: list[TimelineEntry] = []
        for _, loc_id, data in self.graph.out_edges(npc_id, data=True):
            if data.get("edge_type") != "WAS_AT":
                continue
            if parse_game_time(data["t_start"]) <= parse_game_time(query_time):
                loc_data = self.graph.nodes[loc_id]
                own_timeline.append(
                    TimelineEntry(
                        location_id=str(loc_id),
                        location_name=loc_data["name"],
                        t_start=data["t_start"],
                        t_end=data.get("t_end"),
                    )
                )
        own_timeline.sort(key=lambda e: parse_game_time(e.t_start))

        # Own authoritative inventory at query_time
        own_inventory: list[ItemNode] = []
        for _, item_id, data in self.graph.out_edges(npc_id, data=True):
            if data.get("edge_type") != "POSSESSES":
                continue
            if is_time_in_interval(query_time, data["t_start"], data.get("t_end")):
                own_inventory.append(ItemNode(**self.graph.nodes[item_id]))
        own_inventory.sort(key=lambda i: i.id)

        # Public character summaries and location directory
        known_characters = [
            CharacterSummary(
                id=data["id"],
                name=data["name"],
                role=data["role"],
                status_at_time=self.get_character_status_at(data["id"], query_time),
                is_suspect=data.get("is_suspect", False),
            )
            for _, data in self.graph.nodes(data=True)
            if data.get("node_type") == "character"
        ]
        known_characters.sort(key=lambda c: c.id)

        known_locations = [
            LocationNode(**data)
            for _, data in self.graph.nodes(data=True)
            if data.get("node_type") == "location"
        ]
        known_locations.sort(key=lambda loc: loc.id)

        return NpcVisibleWorld(
            npc=npc,
            game_time=query_time,
            known_facts=known_facts,
            hidden_secret_count=hidden_secret_count,
            own_true_timeline=own_timeline,
            own_inventory=own_inventory,
            beliefs=self.get_npc_beliefs(npc_id, query_time),
            active_cover_stories=self.get_active_authorized_lies(npc_id),
            prior_statements=self.get_npc_statements(npc_id),
            known_characters=known_characters,
            known_locations=known_locations,
        )

    def validate_consistency(self) -> list[str]:
        """Run structural and temporal sanity checks across all three layers.

        Returns an empty list when the graph is completely consistent.
        """
        errors: list[str] = []

        # 1. Non-overlapping WAS_AT intervals per character & dead movement check
        for node_id, data in self.graph.nodes(data=True):
            if data.get("node_type") == "character":
                was_at = [
                    (loc_id, ed)
                    for _, loc_id, ed in self.graph.out_edges(node_id, data=True)
                    if ed.get("edge_type") == "WAS_AT"
                ]
                for i in range(len(was_at)):
                    for j in range(i + 1, len(was_at)):
                        loc_a, ed_a = was_at[i]
                        loc_b, ed_b = was_at[j]
                        if intervals_overlap(
                            ed_a["t_start"],
                            ed_a.get("t_end"),
                            ed_b["t_start"],
                            ed_b.get("t_end"),
                        ):
                            errors.append(
                                f"Character '{node_id}' has overlapping WAS_AT intervals: "
                                f"'{loc_a}' [{ed_a['t_start']}, {ed_a.get('t_end')}) vs "
                                f"'{loc_b}' [{ed_b['t_start']}, {ed_b.get('t_end')})."
                            )
                if data.get("status") == "dead" and data.get("death_time") is not None:
                    death_min = parse_game_time(data["death_time"])
                    death_loc = self.get_character_location(node_id, data["death_time"])
                    for loc_id, ed in was_at:
                        if parse_game_time(ed["t_start"]) > death_min and loc_id != death_loc:
                            errors.append(
                                f"Dead character '{node_id}' moves to '{loc_id}' at "
                                f"{ed['t_start']} after death at {data['death_time']}."
                            )

            # 2. Non-overlapping POSSESSES intervals per item
            if data.get("node_type") == "item":
                owners = [
                    (owner_id, ed)
                    for owner_id, _, ed in self.graph.in_edges(node_id, data=True)
                    if ed.get("edge_type") == "POSSESSES"
                ]
                for i in range(len(owners)):
                    for j in range(i + 1, len(owners)):
                        o_a, ed_a = owners[i]
                        o_b, ed_b = owners[j]
                        if intervals_overlap(
                            ed_a["t_start"],
                            ed_a.get("t_end"),
                            ed_b["t_start"],
                            ed_b.get("t_end"),
                        ):
                            errors.append(
                                f"Item '{node_id}' has overlapping owners: '{o_a}' vs '{o_b}'."
                            )

            # 3. Locked location prerequisite exists
            if data.get("node_type") == "location" and data.get("is_locked"):
                clue_id = data.get("unlock_clue_id")
                if clue_id is not None and clue_id not in self.graph:
                    errors.append(
                        f"Locked location '{node_id}' references missing unlock_clue_id '{clue_id}'."
                    )

        # 4. Authorized lie safety invariants
        for src, dst, key, ed in self.graph.edges(keys=True, data=True):
            if ed.get("edge_type") != "AUTHORIZED_LIE":
                continue
            subject_id = ed.get("subject_id")
            if subject_id not in self.graph or dst not in self.graph:
                errors.append(f"Authorized lie '{key}' references nonexistent entity.")
                continue
            for fid in ed.get("referenced_fact_ids", []):
                if fid not in self.graph:
                    errors.append(f"Authorized lie '{key}' references missing fact '{fid}'.")
                elif self.graph.nodes[fid].get("is_secret") and not self.knows(
                    src, fid, ed["t_start"]
                ):
                    errors.append(
                        f"Authorized lie '{key}' references secret '{fid}' unknown to '{src}'."
                    )

        return errors

    def to_snapshot(self) -> GraphSnapshot:
        """Export a JSON-serializable snapshot with per-layer node/edge counts."""
        nodes = [
            {"id": node_id, **dict(data)}
            for node_id, data in sorted(self.graph.nodes(data=True))
        ]
        edges: list[dict[str, Any]] = []
        for u, v, k, data in self.graph.edges(keys=True, data=True):
            edge_dict = dict(data)
            if "source" in edge_dict:
                edge_dict["knowledge_source"] = edge_dict.pop("source")
            edges.append({"source": u, "target": v, "key": k, **edge_dict})
        summary = {
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "layer_world_truth_edges": sum(
                1 for e in edges if e.get("layer") == "world_truth"
            ),
            "layer_npc_knowledge_edges": sum(
                1 for e in edges if e.get("layer") == "npc_knowledge"
            ),
            "layer_npc_belief_deception_edges": sum(
                1 for e in edges if e.get("layer") == "npc_belief_deception"
            ),
        }
        return GraphSnapshot(
            current_game_time=self.current_game_time,
            nodes=nodes,
            edges=edges,
            summary=summary,
        )

    def clone(self) -> TemporalWorldGraph:
        """Return a deep independent copy of this graph."""
        return copy.deepcopy(self)
