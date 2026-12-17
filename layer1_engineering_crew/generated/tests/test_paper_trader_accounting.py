"""Accounting regression tests: average price, market valuation, no placeholder prices"""
import pytest
from equity_trader.tools.paper_trader import PaperTrader


def test_add_on_buy_averages_from_old_quantity(temp_db):
    trader = PaperTrader('TEST', temp_db)
    trader.buy('AAPL', 100, 10.0, 'c1')
    trader.buy('AAPL', 100, 20.0, 'c2')
    pos = trader.state['positions']['AAPL']
    assert pos['quantity'] == 200
    assert pos['avg_price'] == pytest.approx(15.0)


def test_total_value_follows_mark_to_market(temp_db):
    trader = PaperTrader('TEST', temp_db)
    trader.buy('AAPL', 100, 10.0, 'c1')
    trader.buy('AAPL', 100, 20.0, 'c2')
    trader.mark_to_market({'AAPL': 25.0})
    assert trader.get_portfolio_value() == pytest.approx(trader.state['cash'] + 200 * 25.0)


def test_add_on_buy_without_price_move_keeps_total_value(temp_db):
    trader = PaperTrader('TEST', temp_db)
    trader.buy('AAPL', 100, 10.0, 'c1')
    before = trader.get_portfolio_value()
    trader.buy('AAPL', 100, 10.0, 'c2')
    assert trader.get_portfolio_value() == pytest.approx(before)


def test_no_placeholder_prices_fallback_is_avg_price(temp_db):
    trader = PaperTrader('TEST', temp_db)
    trader.buy('RIVN', 100, 16.0, 'c1')
    trader.state['last_prices'].clear()
    assert trader._get_current_price('RIVN') == 16.0
    assert trader.get_portfolio_value() == pytest.approx(100000.0)


def test_old_state_without_last_prices_loads(temp_db):
    temp_db.save_portfolio_state('OLD', {
        'cash': 90000.0, 'positions': {'AAPL': {'quantity': 100, 'avg_price': 100.0}},
        'total_value': 100000.0, 'cycle_counter': 0, 'sector_exposures': {},
    })
    trader = PaperTrader('OLD', temp_db)
    assert trader.get_portfolio_value() == pytest.approx(100000.0)
