"""Coordinator logic tests per blueprint"""
import pytest
from unittest.mock import Mock
from equity_trader.agents.coordinator import Coordinator
from equity_trader.graph.state import TradingCycleState, AnalystOutput

@pytest.fixture
def mock_state_full_agreement():
    return {
        'news_analyst_output': AnalystOutput(recommendation="BUY", confidence=0.8, reasoning="test", key_evidence=[]),
        'fundamentals_analyst_output': AnalystOutput(recommendation="BUY", confidence=0.7, reasoning="test", key_evidence=[]),
        'technical_analyst_output': AnalystOutput(recommendation="BUY", confidence=0.9, reasoning="test", key_evidence=[]),
        'research_context': Mock(earnings_context="none"),
        'market_data': Mock(technical_indicators=Mock(price_change_pct=1.0))
    }

def test_full_agreement_returns_that_recommendation(mock_state_full_agreement):
    coord = Coordinator()
    result = coord.synthesize(mock_state_full_agreement)
    assert result.recommendation == "BUY"
    assert result.confidence > 0.7

def test_three_way_conflict_always_returns_hold():
    state = {
        'news_analyst_output': AnalystOutput(recommendation="BUY", confidence=1.0, reasoning="test", key_evidence=[]),
        'fundamentals_analyst_output': AnalystOutput(recommendation="SELL", confidence=1.0, reasoning="test", key_evidence=[]),
        'technical_analyst_output': AnalystOutput(recommendation="HOLD", confidence=1.0, reasoning="test", key_evidence=[])
    }
    coord = Coordinator()
    result = coord.synthesize(state)
    assert result.recommendation == "HOLD"
    assert "conflict rule" in result.reasoning.lower()

def test_two_way_majority_returns_majority_rec():
    state = {
        'news_analyst_output': AnalystOutput(recommendation="BUY", confidence=0.8, reasoning="test", key_evidence=[]),
        'fundamentals_analyst_output': AnalystOutput(recommendation="BUY", confidence=0.7, reasoning="test", key_evidence=[]),
        'technical_analyst_output': AnalystOutput(recommendation="SELL", confidence=0.6, reasoning="test", key_evidence=[])
    }
    coord = Coordinator()
    result = coord.synthesize(state)
    assert result.recommendation == "BUY"

def test_earnings_day_weights_news_at_50pct(mock_state_full_agreement):
    mock_state_full_agreement['research_context'].earnings_context = "calendar"
    coord = Coordinator()
    result = coord.synthesize(mock_state_full_agreement)
    weights = result.weights
    assert weights['news'] == 0.50
    assert weights['fundamentals'] == 0.30

def test_high_volatility_weights_technical_at_50pct(mock_state_full_agreement):
    mock_state_full_agreement['market_data'].technical_indicators.price_change_pct = 4.0
    coord = Coordinator()
    result = coord.synthesize(mock_state_full_agreement)
    weights = result.weights
    assert weights['technical'] == 0.50

def test_missing_one_analyst_output_returns_hold():
    state = {
        'news_analyst_output': AnalystOutput(recommendation="BUY", confidence=0.8, reasoning="test", key_evidence=[]),
        'fundamentals_analyst_output': AnalystOutput(recommendation="BUY", confidence=0.7, reasoning="test", key_evidence=[]),
        # Missing technical
    }
    coord = Coordinator()
    result = coord.synthesize(state)
    assert result.recommendation == "HOLD"  # Conservative
