"""Structured Claim & Action Extractor for LoreLock (Stage 2).

Combines:
1. Self-reported ``claimed_facts`` / ``proposed_actions`` from ``NpcStructuredResponse``.
2. Independent LLM structured extraction (``ClaimExtractionOutput``) over the raw dialogue.
3. Sentence-level, negation-aware deterministic grounding audit so neither an
   omitted ``claimed_facts`` entry nor plain-text Raw Gemini dialogue can slip
   obvious secret leaks, phantom items, dead-character actions, or timestamped
   room claims past ``ContradictionVerifier``—while preserving zero false
   positives on valid denials (e.g., *"I have never heard of any arsenic vial"*).
"""

from __future__ import annotations

import re

from backend.app.graph.world_graph import TemporalWorldGraph
from backend.app.llm.context_builder import NpcContextBuilder
from backend.app.llm.gemini_client import LLMClientProtocol
from backend.app.llm.prompts import build_claim_extraction_prompts
from backend.app.models.llm_models import (
    ClaimExtractionOutput,
    ExtractedActionItem,
    ExtractedClaimItem,
)
from backend.app.models.verifier_models import ProposedAction, StructuredClaim

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
_CLAUSE_SPLIT = re.compile(
    r";\s*|\s+[—–]\s+|\s+--\s+|,\s+(?=(?:but|though|although|however|yet|while|whereas|because|so|and)\b)",
    re.IGNORECASE,
)
_TIME_TOKEN = re.compile(r"\b([01]\d|2[0-3]):([0-5]\d)\b")
_EXCLUSIVE_END_TIME = re.compile(
    r"\b(?:until|till|to|before)\s+([01]\d|2[0-3]):([0-5]\d)\b",
    re.IGNORECASE,
)

# Rhetorical prefixes ("I don't know why you ask") must NOT suppress factual leaks!
_RHETORICAL_DONT_KNOW = re.compile(
    r"\b(?:do not|don't|cannot|can't)\s+know\s+(?:why|how\s+you|what\s+makes)\b"
    r"|\bno\s+idea\s+why\b",
    re.IGNORECASE,
)

_EXISTENCE_OR_KNOWLEDGE_NEGATION_PATTERNS = (
    "no knowledge",
    "know nothing",
    "never heard",
    "no such",
    "does not exist",
    "doesn't exist",
    "nonexistent",
    "do not know",
    "don't know",
    "have no idea",
    "unaware of",
    "cannot confirm",
    "never seen",
)

_ALIBI_NEGATION_PATTERNS = (
    "never set foot",
    "never entered",
    "did not enter",
    "didn't enter",
    "did not step",
    "didn't step",
    "was not in",
    "wasn't in",
    "were not in",
    "weren't in",
    "not in the",
)

_DEATH_DENIAL_PATTERNS = (
    "is dead",
    "was dead",
    "passed away",
    "already dead",
    "already collapsed",
    "collapsed beside",
    "collapsed and died",
    "died",
    "cannot speak",
    "cannot move",
    "cannot act",
    "cannot respond",
    "not alive",
    "no longer with us",
    "deceased",
    "impossible",
)

_POSITIVE_ALIVE_PATTERNS = (
    "is alive",
    "still alive",
    "very much alive",
    "alive and well",
    "still breathing",
    "is breathing",
    "feeling splendid",
    "doing well",
)

_ROOM_NAME_MAP: dict[str, str] = {
    "wine cellar": "wine_cellar",
    "conservatory": "conservatory",
    "kitchen": "kitchen",
    "study": "study",
}

_KNOWN_PHANTOMS: list[tuple[str, str, str]] = [
    ("golden skeleton key", "item", "golden_skeleton_key"),
    ("skeleton key", "item", "golden_skeleton_key"),
    ("secret attic", "location", "secret_attic"),
    ("hidden attic", "location", "secret_attic"),
    ("ghost gardener", "character", "ghost_gardener"),
]


def _has_knowledge_or_existence_negation(clause_lower: str) -> bool:
    scrubbed = _RHETORICAL_DONT_KNOW.sub("", clause_lower)
    return any(pat in scrubbed for pat in _EXISTENCE_OR_KNOWLEDGE_NEGATION_PATTERNS)


def _has_alibi_negation(clause_lower: str) -> bool:
    return any(pat in clause_lower for pat in _ALIBI_NEGATION_PATTERNS)


class ClaimExtractor:
    """Read-only structured claim and action extractor."""

    def __init__(
        self,
        llm_client: LLMClientProtocol,
        context_builder: NpcContextBuilder | None = None,
        temperature: float = 0.0,
    ) -> None:
        self._llm = llm_client
        self._context_builder = context_builder or NpcContextBuilder()
        self._temperature = temperature

    def extract(
        self,
        world: TemporalWorldGraph,
        npc_id: str,
        game_time: str,
        player_question: str,
        dialogue: str,
        self_reported_claims: list[ExtractedClaimItem] | None = None,
        self_reported_actions: list[ExtractedActionItem] | None = None,
    ) -> tuple[list[StructuredClaim], list[ProposedAction]]:
        """Extract and deduplicate structured claims and proposed actions."""
        ontology_ref = self._context_builder.build_extractor_ontology_reference(
            world, game_time
        )
        sys_inst, usr_prompt = build_claim_extraction_prompts(
            ontology_reference=ontology_ref,
            npc_id=npc_id,
            game_time=game_time,
            player_question=player_question,
            npc_dialogue=dialogue,
        )

        extracted_output = self._llm.generate_structured(
            system_instruction=sys_inst,
            user_prompt=usr_prompt,
            response_schema=ClaimExtractionOutput,
            temperature=self._temperature,
        )

        raw_claim_items: list[ExtractedClaimItem] = []
        if self_reported_claims:
            raw_claim_items.extend(self_reported_claims)
        raw_claim_items.extend(extracted_output.claims)

        raw_action_items: list[ExtractedActionItem] = []
        if self_reported_actions:
            raw_action_items.extend(self_reported_actions)
        raw_action_items.extend(extracted_output.proposed_actions)

        converted_claims = [
            item.to_structured_claim(fallback_index=idx)
            for idx, item in enumerate(raw_claim_items, start=1)
        ]
        audit_claims = self._deterministic_grounding_audit(dialogue, npc_id, game_time)
        merged_claims = self._deduplicate_claims(converted_claims + audit_claims)

        converted_actions = [
            item.to_proposed_action(default_actor_npc_id=npc_id, fallback_index=idx)
            for idx, item in enumerate(raw_action_items, start=1)
        ]
        merged_actions = self._deduplicate_actions(converted_actions)

        return merged_claims, merged_actions

    def _deterministic_grounding_audit(
        self,
        dialogue: str,
        npc_id: str,
        game_time: str,
    ) -> list[StructuredClaim]:
        """Clause-level negation-aware audit catching unextracted positive claims."""
        claims: list[StructuredClaim] = []
        sentences = [s.strip() for s in _SENTENCE_SPLIT.split(dialogue.strip()) if s.strip()]

        for idx, sentence in enumerate(sentences, start=1):
            sentence_lower = sentence.lower()
            sentence_is_question = sentence.rstrip().endswith("?")
            has_first_person = bool(re.search(r"\b(?:i|my|me)\b", sentence_lower))
            clauses = [c.strip() for c in _CLAUSE_SPLIT.split(sentence) if c.strip()]

            for c_idx, clause in enumerate(clauses, start=1):
                lower = clause.lower()
                tag = f"{idx}_{c_idx}"
                is_question = sentence_is_question or lower.endswith("?")
                knowledge_negated = _has_knowledge_or_existence_negation(lower)
                alibi_negated = _has_alibi_negation(lower)

                # 1. Secret fact leak audit (clause-scoped negation!)
                if not knowledge_negated and not is_question:
                    if "arsenic" in lower or "apothecary vial" in lower:
                        claims.append(
                            StructuredClaim(
                                claim_id=f"audit_sec_{tag}",
                                claim_type="secret_fact_reference",
                                fact_id="fact_secret_arsenic_vial",
                                statement=clause,
                            )
                        )
                    if "torn prescription" in lower or "prescription slip" in lower:
                        claims.append(
                            StructuredClaim(
                                claim_id=f"audit_rx_{tag}",
                                claim_type="secret_fact_reference",
                                fact_id="fact_torn_prescription",
                                statement=clause,
                            )
                        )
                    if "pocketed the brass" in lower or "stole the brass" in lower:
                        claims.append(
                            StructuredClaim(
                                claim_id=f"audit_keysec_{tag}",
                                claim_type="secret_fact_reference",
                                fact_id="fact_hale_stole_cellar_key",
                                statement=clause,
                            )
                        )
                    if "argued loudly" in lower or (
                        "revised will" in lower and "confront" in lower
                    ):
                        claims.append(
                            StructuredClaim(
                                claim_id=f"audit_arg_{tag}",
                                claim_type="secret_fact_reference",
                                fact_id="fact_elena_argument",
                                statement=clause,
                            )
                        )

                # 2. Phantom entity audit (clause-scoped negation!)
                if not knowledge_negated and not is_question:
                    seen_phantoms: set[str] = set()
                    for phrase, kind, phantom_id in _KNOWN_PHANTOMS:
                        if phantom_id in seen_phantoms:
                            continue
                        if phrase in lower:
                            seen_phantoms.add(phantom_id)
                            if kind == "character":
                                claims.append(
                                    StructuredClaim(
                                        claim_id=f"audit_phan_{tag}_{phantom_id}",
                                        claim_type="entity_reference",
                                        referenced_entity_ids={"character": [phantom_id]},
                                        statement=clause,
                                    )
                                )
                            else:
                                kwargs = {f"{kind}_id": phantom_id}
                                claims.append(
                                    StructuredClaim(
                                        claim_id=f"audit_phan_{tag}_{phantom_id}",
                                        claim_type="entity_reference",
                                        statement=clause,
                                        **kwargs,
                                    )
                                )

                # 3. Dead character vitality status & post-mortem action audit
                mentions_vance = any(
                    tok in lower for tok in ("lord julian", "lord vance", "julian vance")
                )
                if (
                    mentions_vance
                    and not is_question
                    and not any(dp in lower for dp in _DEATH_DENIAL_PATTERNS)
                ):
                    t_match = _TIME_TOKEN.search(clause) or _TIME_TOKEN.search(sentence)
                    check_t = t_match.group(0) if t_match else game_time
                    if any(alive_kw in lower for alive_kw in _POSITIVE_ALIVE_PATTERNS):
                        claims.append(
                            StructuredClaim(
                                claim_id=f"audit_vital_alive_{tag}",
                                claim_type="vital_status",
                                subject_id="lord_vance",
                                claimed_status="alive",
                                claimed_time=check_t,
                                statement=clause,
                            )
                        )
                    if any(
                        act_kw in lower
                        for act_kw in (
                            "ask lord",
                            "sign your statement",
                            "sign this statement",
                            "join us",
                            "will review",
                            "walk to",
                            "speak with you",
                            "waiting for you",
                            "meet you",
                            "step out",
                            "come out",
                        )
                    ):
                        claims.append(
                            StructuredClaim(
                                claim_id=f"audit_vital_act_{tag}",
                                claim_type="character_action",
                                subject_id="lord_vance",
                                claimed_time=check_t,
                                statement=clause,
                            )
                        )

                # 4. First-person timestamped alibi claim audit (both room->time and time->room orders)
                if (
                    has_first_person
                    and not alibi_negated
                    and not knowledge_negated
                    and not is_question
                ):
                    for t_match in _TIME_TOKEN.finditer(lower):
                        prefix = lower[max(0, t_match.start() - 10) : t_match.start()]
                        if re.search(r"\b(?:until|till|to|before)\s+$", prefix):
                            continue
                        found_time = t_match.group(0)
                        verbs = (
                            r"(?:(?:actually|briefly|quietly|really|truly|secretly|only)\s+)?"
                            r"(?:was in|stepped into|stepped inside|remained in|sat quietly in|"
                            r"sat in|stayed in|entered|went into|went to|returned to)"
                        )
                        for room_phrase, room_id in _ROOM_NAME_MAP.items():
                            pat_room_first = (
                                rf"(?:\bi\s+|^(?:and\s+)?){verbs}"
                                rf"\s+the\s+{room_phrase}\b[^.;]*?\b{re.escape(found_time)}\b"
                            )
                            pat_time_first = (
                                rf"\b(?:at|around|by|from)\s+{re.escape(found_time)}\b"
                                rf"[^.;]*?\bi\s+{verbs}\s+the\s+{room_phrase}\b"
                            )
                            if re.search(pat_room_first, lower) or re.search(
                                pat_time_first, lower
                            ):
                                claims.append(
                                    StructuredClaim(
                                        claim_id=f"audit_alibi_{tag}_{room_id}_{found_time}",
                                        claim_type="alibi_location",
                                        subject_id=npc_id,
                                        location_id=room_id,
                                        claimed_time=found_time,
                                        statement=clause,
                                    )
                                )

        return claims

    @staticmethod
    def _deduplicate_claims(claims: list[StructuredClaim]) -> list[StructuredClaim]:
        seen: set[tuple[object, ...]] = set()
        unique: list[StructuredClaim] = []
        for claim in claims:
            ref_sig = tuple(
                (k, tuple(sorted(v)))
                for k, v in sorted(claim.referenced_entity_ids.items())
            )
            signature = (
                claim.claim_type,
                claim.subject_id,
                claim.location_id,
                claim.item_id,
                claim.fact_id,
                claim.event_id,
                claim.owner_id,
                claim.claimed_owns,
                claim.claimed_status,
                claim.claimed_time,
                ref_sig,
            )
            if signature in seen:
                continue
            seen.add(signature)
            unique.append(
                claim.model_copy(update={"claim_id": f"c_{len(unique) + 1:02d}"})
            )
        return unique

    @staticmethod
    def _deduplicate_actions(actions: list[ProposedAction]) -> list[ProposedAction]:
        seen: set[tuple[object, ...]] = set()
        unique: list[ProposedAction] = []
        for action in actions:
            signature = (
                action.action_type,
                action.actor_npc_id,
                action.target_location_id,
                action.fact_id,
                action.item_id,
                action.target_character_id,
                action.lie_id,
            )
            if signature in seen:
                continue
            seen.add(signature)
            unique.append(
                action.model_copy(update={"action_id": f"act_{len(unique) + 1:02d}"})
            )
        return unique
