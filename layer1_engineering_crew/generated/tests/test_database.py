"""Database tests - ALL :memory: SQLite per blueprint"""
import pytest
import json
import sqlite3
from equity_trader.database.db import SQLiteDatabase
from equity_trader.database.schema import SCHEMA_SQL

def test_create_all_10_tables(temp_db):
    # Verify all 10 tables exist
    tables = ['cycles', 'analyst_outputs', 'coordinator_outputs', 'risk_reviews', 
              'trades', 'portfolio_snapshots', 'reflection_outputs', 'portfolio_state', 
              'agent_activity_logs', 'heartbeats']
    conn = sqlite3.connect(temp_db.db_path)
    result = conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
    table_names = [r[0] for r in result]
    assert set(tables).issubset(set(table_names))

def test_insert_and_retrieve_cycle(temp_db):
    cycle_data = {'config_name': 'A', 'cycle_id': 'test_cycle', 'cycle_counter': 1, 'ticker': 'AAPL', 'timestamp': '2023-01-01'}
    cycle_id = temp_db.save_cycle(cycle_data)
    retrieved = temp_db.get_recent_cycles('A', 10)
    assert len(retrieved) == 1
    assert retrieved[0]['cycle_id'] == 'test_cycle'

def test_insert_analyst_output_three_per_cycle(temp_db):
    temp_db.save_cycle({'config_name': 'A', 'cycle_id': 'test_cycle', 'cycle_counter': 1, 'ticker': 'AAPL', 'timestamp': '2023-01-01'})
    analysts = ['news', 'fundamentals', 'technical']
    for analyst in analysts:
        temp_db.save_analyst_output('A', 'test_cycle', analyst, {'recommendation': 'BUY'})
    
    conn = sqlite3.connect(temp_db.db_path)
    count = conn.execute("SELECT COUNT(*) FROM analyst_outputs WHERE cycle_id = 'test_cycle'").fetchone()[0]
    assert count == 3

def test_insert_trade_hold_action(temp_db):
    temp_db.save_cycle({'config_name': 'A', 'cycle_id': 'hold_cycle', 'cycle_counter': 1, 'ticker': 'AAPL', 'timestamp': '2023-01-01'})
    trade = {'action': 'HOLD', 'ticker': 'AAPL', 'quantity': 0, 'price': 100.0, 'total_value': 0.0, 'new_portfolio_value': 100000.0}
    temp_db.save_trade('A', 'hold_cycle', trade)
    
    conn = sqlite3.connect(temp_db.db_path)
    saved = conn.execute("SELECT * FROM trades WHERE cycle_id = 'hold_cycle'").fetchone()
    assert saved[3] == 'HOLD'  # action column

def test_portfolio_snapshot_roundtrip(temp_db):
    snapshot = {'cash': 50000, 'positions': {'AAPL': {'qty': 100}}, 'total_value': 100000}
    temp_db.save_portfolio_snapshot('A', 'test_cycle', snapshot)
    
    conn = sqlite3.connect(temp_db.db_path)
    saved = conn.execute("SELECT cash, positions FROM portfolio_snapshots WHERE config_name = 'A'").fetchone()
    assert saved[0] == 50000
    assert json.loads(saved[1]) == snapshot['positions']

def test_get_cycle_detail_joins_all_tables(temp_db):
    # Create test data
    temp_db.save_cycle({'config_name': 'A', 'cycle_id': 'detail_test', 'cycle_counter': 1, 'ticker': 'AAPL', 'timestamp': '2023-01-01'})
    temp_db.save_analyst_output('A', 'detail_test', 'news', {'recommendation': 'BUY'})
    temp_db.save_coordinator_output('A', 'detail_test', {'recommendation': 'HOLD'})
    
    # Test dashboard query
    from dashboard.state import get_cycle_details
    details = get_cycle_details('detail_test')
    assert 'analysts' in details
    assert len(details['analysts']) == 1

def test_log_agent_activity_and_retrieve(temp_db):
    temp_db.log_agent_activity('A', 'activity_test', 'news_analyst', 'analyzing', '2023-01-01T12:00:00')
    
    from dashboard.state import get_recent_activity
    activities = get_recent_activity('A')
    assert len(activities) == 1
    assert activities[0]['agent'] == 'news_analyst'

def test_save_and_load_portfolio_state(temp_db):
    state = {'cash': 75000, 'positions': {'AAPL': {'quantity': 50}}, 'total_value': 100000, 'cycle_counter': 5}
    temp_db.save_portfolio_state('A', state)
    
    loaded = temp_db.load_portfolio_state('A')
    assert loaded['cash'] == 75000
    assert loaded['cycle_counter'] == 5

def test_cycle_id_uniqueness_across_configs(temp_db):
    temp_db.save_cycle({'config_name': 'A', 'cycle_id': 'shared_id', 'cycle_counter': 1, 'ticker': 'AAPL', 'timestamp': '2023-01-01'})
    temp_db.save_cycle({'config_name': 'B', 'cycle_id': 'shared_id', 'cycle_counter': 1, 'ticker': 'MSFT', 'timestamp': '2023-01-01'})
    
    # Both succeed - cycle_id scoped by config_name
    cycles_a = temp_db.get_recent_cycles('A')
    cycles_b = temp_db.get_recent_cycles('B')
    assert len(cycles_a) == 1
    assert len(cycles_b) == 1
