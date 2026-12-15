"""Dashboard state tests - verifies control.json integration"""
import pytest
import json
from pathlib import Path
from dashboard.state import read_simulation_status, get_recent_activity

def test_read_simulation_status_reads_control_json(tmp_path, monkeypatch):
    # state.py resolves control.json relative to its own __file__; redirect that
    import dashboard.state as _ds
    control_file = tmp_path / "data" / "control.json"
    control_file.parent.mkdir()
    control_data = {'A': {'status': 'running', 'last_cycle': 'cycle_A_0001', 'timestamp': '2023-01-01'}}
    control_file.write_text(json.dumps(control_data))
    monkeypatch.setattr(_ds, '__file__', str(tmp_path / 'dashboard' / 'state.py'))

    # Verify reads JSON, not DB
    status = read_simulation_status('A')
    assert status['status'] == 'running'
    assert status['last_cycle'] == 'cycle_A_0001'

def test_get_recent_activity_returns_dataframe(temp_db):
    temp_db.log_agent_activity('A', 'test', 'news', 'analyzing', '2023-01-01')
    activities = get_recent_activity('A')
    assert len(activities) == 1
    assert isinstance(activities, list)

def test_get_portfolio_snapshots_returns_dataframe(temp_db):
    snapshots = get_recent_portfolio_snapshots('A')
    assert isinstance(snapshots, list)

def test_get_recent_trades_returns_dataframe(temp_db):
    trades = get_recent_trades('A')
    assert isinstance(trades, list)

def test_get_cycle_detail_returns_all_sections(temp_db):
    temp_db.save_cycle({'config_name': 'A', 'cycle_id': 'detail_test', 'cycle_counter': 1, 'ticker': 'AAPL', 'timestamp': '2023-01-01'})
    details = get_cycle_details('detail_test')
    assert 'cycle' in details
