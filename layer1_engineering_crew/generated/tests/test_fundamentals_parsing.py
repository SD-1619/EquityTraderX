"""Tests for the fundamentals analyst LLM-response parsing fix (D1)."""
import pytest
from equity_trader.agents.fundamentals_analyst import FundamentalsAnalyst
from equity_trader.graph.state import TradingCycleState, ResearchContext


def _make_state(ticker='AAPL'):
    return {
        'config_name': 'A',
        'cycle_id': 'test_fund',
        'cycle_counter': 0,
        'ticker': ticker,
        'timestamp': '2026-01-01T00:00:00',
        'demo_mode': False,
        'research_context': ResearchContext(
            headlines=['Test headline'],
            earnings_context='none',
        ),
        'market_data': {},
        'errors': [],
    }


def test_valid_buy_response_is_used(monkeypatch, temp_db):
    """A valid BUY JSON from the LLM should propagate through."""
    class FakeLLM:
        def invoke(self, prompt):
            class R:
                content = '{"recommendation": "BUY", "confidence": 0.85, "reasoning": "Strong earnings", "key_evidence": ["EPS beat"]}'
                usage_metadata = {'input_tokens': 5, 'output_tokens': 10}
            return R()

    monkeypatch.setattr('equity_trader.agents.fundamentals_analyst.build_llm', lambda *a, **k: FakeLLM())
    analyst = FundamentalsAnalyst()
    out = analyst.analyze(_make_state())
    assert out.recommendation == "BUY"
    assert out.confidence == 0.85


def test_valid_sell_response_is_used(monkeypatch, temp_db):
    """A valid SELL JSON from the LLM should propagate through."""
    class FakeLLM:
        def invoke(self, prompt):
            class R:
                content = '{"recommendation": "SELL", "confidence": 0.9, "reasoning": "Missed earnings", "key_evidence": ["Revenue down"]}'
                usage_metadata = {'input_tokens': 5, 'output_tokens': 10}
            return R()

    monkeypatch.setattr('equity_trader.agents.fundamentals_analyst.build_llm', lambda *a, **k: FakeLLM())
    analyst = FundamentalsAnalyst()
    out = analyst.analyze(_make_state())
    assert out.recommendation == "SELL"
    assert out.confidence == 0.9


def test_unparseable_response_falls_back_to_hold_zero(monkeypatch, temp_db):
    """An unparseable LLM response should return HOLD with confidence 0.0."""
    class FakeLLM:
        def invoke(self, prompt):
            class R:
                content = 'I think the stock looks interesting but I cannot decide.'
                usage_metadata = {'input_tokens': 5, 'output_tokens': 10}
            return R()

    monkeypatch.setattr('equity_trader.agents.fundamentals_analyst.build_llm', lambda *a, **k: FakeLLM())
    analyst = FundamentalsAnalyst()
    out = analyst.analyze(_make_state())
    assert out.recommendation == "HOLD"
    assert out.confidence == 0.0
    assert "could not be parsed" in out.reasoning.lower()
