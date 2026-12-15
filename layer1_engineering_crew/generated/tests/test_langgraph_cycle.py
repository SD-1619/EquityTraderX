"""LangGraph integration tests - @pytest.mark.integration"""
import pytest
from equity_trader.graph.trading_graph import TradingGraph
from equity_trader.database.db import SQLiteDatabase

@pytest.mark.integration
def test_full_cycle_approved_path_with_mock_llms(temp_db):
    graph = TradingGraph('TEST', demo_mode=True)
    result = graph.run_cycle()

    # Verify full path executed
    assert 'cycle_id' in result
    assert 'coordinator_output' in result
    assert result['risk_manager_output'].decision == "APPROVED"
    assert 'execution_result' in result
    assert 'reflection_output' in result

@pytest.mark.integration
def test_full_cycle_vetoed_path_still_runs_reflection(temp_db):
    # Seed a large AAPL position (17.5%) so the real risk manager vetoes
    temp_db.save_portfolio_state('TEST', {
        'cash': 82480.0,
        'positions': {'AAPL': {'quantity': 100, 'avg_price': 175.20}},
        'total_value': 100000.0,
        'cycle_counter': 0,
        'sector_exposures': {'Big Tech': 0.1752},
    })

    graph = TradingGraph('TEST', demo_mode=True)
    result = graph.run_cycle()

    assert result['risk_manager_output'].decision == "VETOED"
    assert 'reflection_output' in result

@pytest.mark.integration
def test_full_cycle_conflict_returns_hold(temp_db):
    graph = TradingGraph('TEST', demo_mode=True)
    result = graph.run_cycle()
    # Coordinator conflict rule
    if len(set([result['news_analyst_output'].recommendation, 
                result['fundamentals_analyst_output'].recommendation,
                result['technical_analyst_output'].recommendation])) == 3:
        assert result['coordinator_output'].recommendation == "HOLD"

@pytest.mark.integration
def test_state_written_to_db_after_cycle(temp_db):
    graph = TradingGraph('TEST', demo_mode=True)
    result = graph.run_cycle()

    # Verify DB writes
    cycles = temp_db.get_recent_cycles('TEST')
    assert len(cycles) == 1
    assert cycles[0]['cycle_id'] == result['cycle_id']
