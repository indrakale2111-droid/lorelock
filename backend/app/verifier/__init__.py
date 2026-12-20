"""Deterministic Python contradiction verifier, action mutation gate, and safe fallback."""

from backend.app.verifier.action_gate import ActionMutationGate
from backend.app.verifier.engine import ContradictionVerifier
from backend.app.verifier.fallback import generate_safe_fallback
from backend.app.verifier.rules import (
    RULE_PRECEDENCE,
    check_alibi_and_timeline,
    check_entity_existence,
    check_inventory_ownership,
    check_secret_disclosure,
    check_vital_state,
    check_world_actions,
)

__all__ = [
    "ActionMutationGate",
    "ContradictionVerifier",
    "RULE_PRECEDENCE",
    "check_alibi_and_timeline",
    "check_entity_existence",
    "check_inventory_ownership",
    "check_secret_disclosure",
    "check_vital_state",
    "check_world_actions",
    "generate_safe_fallback",
]
