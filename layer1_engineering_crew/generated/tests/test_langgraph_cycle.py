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
def test_full_cycle_vetoed_path_still_runs_reflection(temp_db, monkeypatch):
    # Force veto by mocking risk manager
    def mock_risk(state):
        return {'risk_manager_output': Mock(decision="VETOED")}
    
    monkeypatch.setattr("equity_trader.graph.nodes.risk_manager_node", mock_risk)
    
    graph = TradingGraph('TEST', demo_mode=True)
    result = graph.run_cycle()

    # Vetoed but reflection still runs
    assert result['risk_manager_output'].decision == "VETOED"
    assert 'execution_result' not in result  # Skipped
    assert 'reflection_output' in result  # CRITICAL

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
