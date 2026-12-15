"""Tests for the risk manager projected-position check fix (D2)."""
import pytest
from equity_trader.agents.risk_manager import RiskManager, MAX_POSITION_PCT
from equity_trader.graph.state import TradingCycleState


def _make_state(ticker='AAPL'):
    return {
        'config_name': 'TEST',
        'cycle_id': 'test_risk',
        'cycle_counter': 0,
        'ticker': ticker,
        'timestamp': '2026-01-01T00:00:00',
        'demo_mode': False,
        'research_context': {'headlines': [], 'earnings_context': 'none'},
        'market_data': {},
        'errors': [],
    }


def test_zero_existing_plus_10pct_trade_approved(temp_db):
    """0% existing + 10% proposed = 10% projected → APPROVED (under 15%)."""
    rm = RiskManager('TEST')
    review = rm.review(_make_state())
    assert review.decision == "APPROVED"
    assert review.position_check is True


def test_10pct_existing_plus_10pct_trade_vetoed(temp_db):
    """10% existing + 10% proposed = 20% projected → VETOED (over 15%)."""
    # Seed a 10% AAPL position: 57 shares * $175.20 = $9,986 ≈ 10% of $100,000
    temp_db.save_portfolio_state('TEST', {
        'cash': 90014.0,
        'positions': {'AAPL': {'quantity': 57, 'avg_price': 175.20}},
        'total_value': 100000.0,
        'cycle_counter': 0,
        'sector_exposures': {},
    })
    rm = RiskManager('TEST')
    review = rm.review(_make_state())
    assert review.decision == "VETOED"
    assert review.position_check is False


def test_4pct_existing_plus_10pct_trade_approved(temp_db):
    """4% existing + 10% proposed = 14% projected → APPROVED (under 15%)."""
    # Seed a ~4% AAPL position: 23 shares * $175.20 = $4,030 ≈ 4% of $100,000
    temp_db.save_portfolio_state('TEST', {
        'cash': 95970.0,
        'positions': {'AAPL': {'quantity': 23, 'avg_price': 175.20}},
        'total_value': 100000.0,
        'cycle_counter': 0,
        'sector_exposures': {},
    })
    rm = RiskManager('TEST')
    review = rm.review(_make_state())
    assert review.decision == "APPROVED"
    assert review.position_check is True
