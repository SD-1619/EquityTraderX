"""
tests/test_prompt_completeness.py

Verifies MASTER_BUILD_PROMPT contains all critical architectural contracts
so the Engineering Crew has complete instructions when it runs.
"""

import pytest


@pytest.fixture(scope="module")
def prompt() -> str:
    from engineering_crew.prompt import MASTER_BUILD_PROMPT
    return MASTER_BUILD_PROMPT


def test_prompt_length_sufficient(prompt):
    """Basic sanity: prompt must be a substantial specification."""
    assert len(prompt) > 5000, f"Prompt too short: {len(prompt)} chars"


def test_prompt_mentions_11_nodes(prompt):
    assert "11 nodes" in prompt or "11-node" in prompt


def test_prompt_mentions_analyst_merge(prompt):
    assert "analyst_merge" in prompt


def test_prompt_mentions_partial_state_patch(prompt):
    assert "partial state patch" in prompt.lower() or "PARTIAL state patch" in prompt


def test_prompt_mentions_hybrid_technical(prompt):
    assert "HYBRID" in prompt
    assert "pandas-ta" in prompt


def test_prompt_mentions_hybrid_risk(prompt):
    assert "python_decision" in prompt


def test_prompt_mentions_veto_reflection(prompt):
    """Vetoed cycles must route through reflection before cycle_logger."""
    prompt_lower = prompt.lower()
    veto_idx = prompt_lower.find("vetoed")
    reflection_idx = prompt_lower.find("reflection", veto_idx)
    assert veto_idx != -1, "'VETOED' not found in prompt"
    assert reflection_idx != -1, "'reflection' not found after 'VETOED' in prompt"
    # They should be reasonably close (within 500 chars)
    assert reflection_idx - veto_idx < 500, (
        "Expected 'reflection' to appear near 'VETOED' "
        f"but gap was {reflection_idx - veto_idx} chars"
    )


def test_prompt_mentions_control_json(prompt):
    assert "control.json" in prompt


def test_prompt_no_is_simulation_running_in_db(prompt):
    """
    The prompt must instruct that read_simulation_status goes in
    dashboard/state.py and that db.py does NOT get is_simulation_running().
    """
    assert "dashboard/state.py" in prompt
    # The prompt should explicitly state db.py must NOT have it
    assert "is_simulation_running" in prompt
    # Verify the sentence says it does NOT belong in db.py
    idx = prompt.find("is_simulation_running")
    surrounding = prompt[max(0, idx - 200): idx + 200]
    assert "NOT" in surrounding or "must not" in surrounding.lower(), (
        "Expected prompt to say is_simulation_running does NOT belong in db.py"
    )


def test_prompt_mentions_finnhub_primary(prompt):
    """Finnhub must be described as primary earnings source before yfinance fallback."""
    finnhub_idx = prompt.lower().find("finnhub")
    yfinance_fallback_idx = prompt.lower().find("yfinance", finnhub_idx)
    assert finnhub_idx != -1, "'Finnhub' not found"
    assert yfinance_fallback_idx != -1, "'yfinance' not found after Finnhub"
    assert finnhub_idx < yfinance_fallback_idx, (
        "Finnhub should appear before yfinance in earnings priority description"
    )


def test_prompt_mentions_optional_keys(prompt):
    assert "BRAVE_SEARCH_API_KEY" in prompt
    # Must be described as optional / warning only
    idx = prompt.find("BRAVE_SEARCH_API_KEY")
    surrounding = prompt[max(0, idx - 300): idx + 300]
    assert (
        "optional" in surrounding.lower()
        or "WARNING" in surrounding
        or "warning" in surrounding.lower()
    ), "BRAVE_SEARCH_API_KEY should be marked optional or WARNING-only"


def test_prompt_mentions_config_name_in_cycle_id(prompt):
    """cycle_id format must embed config_name to prevent DB collisions."""
    assert "config_name" in prompt
    # The example format should show config_name in cycle_id
    assert "cycle_A_" in prompt or "cycle_{config_name}" in prompt


def test_prompt_mentions_partial_patch_not_full_state(prompt):
    """Analyst nodes must return partial patches, not full state copies."""
    assert "partial" in prompt.lower()
    # Should explicitly say NOT to return full state
    assert "stale" in prompt.lower() or "Do NOT return a full" in prompt


def test_prompt_mentions_finnhub_api_key_optional(prompt):
    assert "FINNHUB_API_KEY" in prompt
    idx = prompt.find("FINNHUB_API_KEY")
    surrounding = prompt[max(0, idx - 300): idx + 300]
    assert (
        "optional" in surrounding.lower()
        or "WARNING" in surrounding
        or "warning" in surrounding.lower()
    ), "FINNHUB_API_KEY should be marked optional or WARNING-only"


def test_prompt_mentions_demo_mode(prompt):
    assert "demo_mode" in prompt or "DEMO mode" in prompt


def test_prompt_mentions_paper_trader_persistence(prompt):
    assert "portfolio_state" in prompt
    assert "restart" in prompt.lower() or "persistence" in prompt.lower()


def test_prompt_mentions_per_config_cycle_counter(prompt):
    """Cycle counter must be per-config, not global."""
    assert "per-config" in prompt.lower() or "per config" in prompt.lower()
    assert "global" in prompt.lower()  # should mention NOT global
