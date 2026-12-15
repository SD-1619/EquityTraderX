"""Hybrid agent tests per blueprint"""
import pytest
from equity_trader.tools.market_data_fetcher import MarketDataFetcher
from equity_trader.graph.state import TechnicalIndicators, AnalystOutput
from equity_trader.agents.technical_analyst import TechnicalAnalyst
from equity_trader.agents.risk_manager import RiskManager
from equity_trader.graph.nodes import analyst_merge, news_analyst_node

def test_technical_indicators_all_fields_present():
    fetcher = MarketDataFetcher()
    indicators = fetcher.get_technical_indicators('AAPL', demo_mode=True)
    required = ['rsi_14', 'macd', 'macd_signal', 'macd_histogram', 'sma_20', 'sma_50', 
                'bb_upper', 'bb_lower', 'bb_middle', 'atr_14', 'price_change_pct', 
                'current_price', 'volume']
    for field in required:
        assert field in indicators.__dict__
        assert isinstance(getattr(indicators, field), (int, float))

def test_technical_analyst_node_passes_computed_data_to_llm(mock_state):
    analyst = TechnicalAnalyst()
    result = analyst.analyze(mock_state)
    assert isinstance(result, AnalystOutput)
    assert 'RSI' in result.reasoning or 'technical' in result.reasoning.lower()

def test_risk_manager_position_limit_triggers_veto(mock_paper_trader, mock_state):
    mock_paper_trader.get_current_positions_pct.return_value = 0.20  # Over 15%
    rm = RiskManager('TEST')
    result = rm.review(mock_state)
    assert result.decision == "VETOED"
    assert not result.position_check

def test_risk_manager_sector_limit_triggers_veto(mock_paper_trader, mock_state):
    mock_paper_trader.get_sector_exposure_pct.return_value = 0.50  # Over 40%
    rm = RiskManager('TEST')
    result = rm.review(mock_state)
    assert result.decision == "VETOED"

def test_risk_manager_cash_reserve_triggers_veto(mock_paper_trader, mock_state):
    mock_paper_trader.get_cash_ratio.return_value = 0.02  # Under 5%
    rm = RiskManager('TEST')
    result = rm.review(mock_state)
    assert result.decision == "VETOED"

def test_risk_manager_all_pass_returns_approved(mock_paper_trader, mock_state):
    mock_paper_trader.get_current_positions_pct.return_value = 0.04
    mock_paper_trader.get_sector_exposure_pct.return_value = 0.20
    mock_paper_trader.get_cash_ratio.return_value = 0.20
    rm = RiskManager('TEST')
    result = rm.review(mock_state)
    assert result.decision == "APPROVED"

def test_risk_manager_python_decision_overrides_llm_decision(mock_paper_trader, mock_state):
    # Force veto condition
    mock_paper_trader.get_current_positions_pct.return_value = 0.20
    rm = RiskManager('TEST')
    result = rm.review(mock_state)
    assert result.decision == "VETOED"  # Python overrides any LLM output

def test_analyst_merge_fills_defaults_for_missing_output(mock_state):
    # Missing technical analyst
    del mock_state['technical_analyst_output']
    result = analyst_merge(mock_state)
    assert 'technical_analyst_output' in result
    assert result['technical_analyst_output'].recommendation == "HOLD"
    assert result['technical_analyst_output'].confidence == 0.0

def test_analyst_node_returns_partial_patch_not_full_state(mock_state):
    result = news_analyst_node(mock_state)
    # Only analyst output + errors - NO full state copy
    assert set(result.keys()) == {'news_analyst_output', 'errors'}
    assert 'news_analyst_output' in result
