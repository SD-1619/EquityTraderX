"""PaperTrader tests per blueprint - NO position limits here"""
import pytest
from equity_trader.tools.paper_trader import PaperTrader
from equity_trader.database.db import SQLiteDatabase
from equity_trader.graph.state import ExecutionResult

def test_initial_balance_from_starting_capital(temp_db):
    trader = PaperTrader('TEST', temp_db)
    assert trader.get_portfolio_value() == 100000.0
    assert trader.state['cash'] == 100000.0

def test_buy_updates_cash_and_positions(temp_db):
    trader = PaperTrader('TEST', temp_db)
    result = trader.buy('AAPL', 10, 100.0, 'test_cycle')
    assert result.action == 'BUY'
    assert result.quantity == 10
    assert trader.state['cash'] == 99000.0
    assert trader.state['positions']['AAPL']['quantity'] == 10

def test_sell_reduces_positions(temp_db):
    trader = PaperTrader('TEST', temp_db)
    trader.buy('AAPL', 20, 100.0, 'cycle1')  # Pre-populate
    result = trader.sell('AAPL', 10, 105.0, 'test_cycle')
    assert result.action == 'SELL'
    assert trader.state['positions']['AAPL']['quantity'] == 10

def test_insufficient_funds_raises(temp_db):
    trader = PaperTrader('TEST', temp_db)
    trader.buy('AAPL', 900, 100.0, 'cycle1')  # Spend 90k
    with pytest.raises(ValueError, match="Insufficient cash"):
        trader.buy('AAPL', 200, 100.0, 'test_cycle')

def test_insufficient_position_raises(temp_db):
    trader = PaperTrader('TEST', temp_db)
    with pytest.raises(ValueError, match="Insufficient"):
        trader.sell('AAPL', 10, 100.0, 'test_cycle')

def test_portfolio_value_calculation(temp_db):
    trader = PaperTrader('TEST', temp_db)
    trader.buy('AAPL', 10, 100.0, 'cycle1')
    assert trader.get_portfolio_value() == 100000.0  # Mock price keeps constant

def test_persistence_saves_state_to_db(temp_db):
    trader = PaperTrader('TEST', temp_db)
    trader.buy('AAPL', 5, 100.0, 'cycle1')
    restored = temp_db.load_portfolio_state('TEST')
    assert restored['cash'] == 99500.0
    assert 'AAPL' in restored['positions']

def test_persistence_restores_state_on_reinit(temp_db):
    # First trader
    trader1 = PaperTrader('TEST', temp_db)
    trader1.buy('AAPL', 10, 100.0, 'cycle1')
    
    # Second trader restores
    trader2 = PaperTrader('TEST', temp_db)
    assert trader2.state['positions']['AAPL']['quantity'] == 10
