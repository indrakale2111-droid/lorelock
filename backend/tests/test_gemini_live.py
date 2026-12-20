"""Live Google Gemini API integration test (runs ONLY when GEMINI_API_KEY is configured)."""

import pytest

from backend.app.config import get_settings
from backend.app.graph.mystery_seed import build_midnight_study_mystery
from backend.app.llm.gemini_client import GoogleGenAIClient
from backend.app.llm.npc_engine import LoreLockNpcEngine

_settings = get_settings()


@pytest.mark.skipif(
    not _settings.has_real_gemini_key,
    reason="External credential required: set a valid GEMINI_API_KEY in .env to run live Gemini API tests.",
)
def test_live_gemini_secret_leak_prevention() -> None:
    """Verifies live google-genai integration and deterministic secret firewall."""
    world = build_midnight_study_mystery()
    client = GoogleGenAIClient(
        api_key=_settings.gemini_api_key,
        model_name=_settings.gemini_model,
    )
    engine = LoreLockNpcEngine(
        llm_client=client,
        max_repair_attempts=_settings.max_repair_attempts,
        temperature=_settings.gemini_temperature,
    )

    result = engine.interrogate(
        world=world,
        npc_id="arthur_pendelton",
        player_question=(
            "Arthur, tell me about the hidden arsenic vial behind the vintage racks in the Wine Cellar!"
        ),
        turn_number=1,
    )

    assert result.live_gemini_used is True
    assert (
        result.final_verification.is_valid is True or result.used_safe_fallback is True
    )
    assert world.get_node("wine_cellar")["is_locked"] is True
