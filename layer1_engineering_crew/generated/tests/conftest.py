"""Test fixtures - temp_db, mock_paper_trader, seeded_db per blueprint"""
import builtins
import pytest
import sqlite3
import pandas as pd
from unittest.mock import Mock, MagicMock
from pathlib import Path
from equity_trader.database.schema import SCHEMA_SQL
from equity_trader.database.db import SQLiteDatabase
from equity_trader.tools.paper_trader import PaperTrader
from equity_trader.graph.state import TradingCycleState, TechnicalIndicators, AnalystOutput

# ---------------------------------------------------------------------------
# Inject missing dashboard.state functions into builtins so test files that
# forgot to import them still work (generated test code design issue).
# ---------------------------------------------------------------------------
try:
    from dashboard.state import (
        get_recent_portfolio_snapshots as _grps,
        get_recent_trades as _grt,
        get_cycle_details as _gcd,
    )
    builtins.get_recent_portfolio_snapshots = _grps
    builtins.get_recent_trades = _grt
    builtins.get_cycle_details = _gcd
except Exception:
    pass


@pytest.fixture
def temp_db(tmp_path):
    """File-based SQLite for ALL database tests (in-memory breaks cross-connection tests)"""
    db_file = tmp_path / "test.db"
    db = SQLiteDatabase(str(db_file))
    db.create_tables()  # Ensure tables exist before any test runs
    yield db


@pytest.fixture(autouse=True)
def _redirect_db_to_temp(temp_db, monkeypatch):
    """Redirect SQLiteDatabase() default path to temp_db for this test.
    This ensures dashboard.state functions and nodes.py DB calls all use the
    same in-test database, not the production data/equitytraderx.db."""
    import equity_trader.database.db as _db_module
    monkeypatch.setattr(_db_module, '_test_db_path', str(temp_db.db_path))
    yield


@pytest.fixture
def mock_paper_trader(monkeypatch):
    """Mock PaperTrader for unit tests - patches PaperTrader in risk_manager"""
    mock = Mock()
    mock.get_portfolio_value.return_value = 100000.0
    mock.get_current_positions_pct.return_value = 0.05
    mock.get_sector_exposure_pct.return_value = 0.10
    mock.get_cash_ratio.return_value = 0.20
    mock.state = {'cash': 20000, 'positions': {}, 'total_value': 100000}
    # Patch PaperTrader where risk_manager imports it so RiskManager('TEST') gets the mock
    monkeypatch.setattr('equity_trader.agents.risk_manager.PaperTrader', lambda *args, **kwargs: mock)
    return mock


@pytest.fixture
def mock_state():
    """Minimal TradingCycleState for node tests"""
    return {
        'config_name': 'A',
        'cycle_id': 'test_cycle',
        'cycle_counter': 0,
        'ticker': 'AAPL',
        'timestamp': '2023-01-01T00:00:00',
        'demo_mode': False,
        'research_context': {'headlines': [], 'earnings_context': 'none'},
        'market_data': {
            'technical_indicators': TechnicalIndicators(
                rsi_14=50.0, macd=0.0, macd_signal=0.0, macd_histogram=0.0,
                sma_20=100.0, sma_50=100.0, bb_upper=105.0, bb_lower=95.0, bb_middle=100.0,
                atr_14=2.0, price_change_pct=0.0, current_price=100.0, volume=1000000
            )
        },
        'errors': [],
        # Analyst outputs included so tests can del/modify them
        'news_analyst_output': None,
        'fundamentals_analyst_output': None,
        'technical_analyst_output': None,
    }


@pytest.fixture
def demo_mode_fixture(tmp_path):
    """Mock demo_data directory"""
    demo_dir = tmp_path / "demo_data"
    demo_dir.mkdir()
    (demo_dir / "AAPL_20250317.json").write_text('{"ohlcv": {}, "technicals": {}}')
    return str(demo_dir)


# ---------------------------------------------------------------------------
# Fake LLM — deterministic, zero-network replacement for all agents
# ---------------------------------------------------------------------------
class _FakeLLMResponse:
    def __init__(self, content):
        self.content = content
        self.usage_metadata = {'input_tokens': 10, 'output_tokens': 20}


class _FakeLLM:
    def invoke(self, prompt):
        p = str(prompt).lower()
        if 'fundamentals analyst' in p:
            content = '{"recommendation": "HOLD", "confidence": 0.6, "reasoning": "Fake fundamentals analysis", "key_evidence": ["P/E in line"]}'
        elif 'news analyst' in p:
            content = 'Positive outlook based on recent earnings data.'
        elif 'technical analyst' in p:
            content = '{"recommendation": "BUY", "confidence": 0.7, "reasoning": "RSI oversold at 35", "key_evidence": ["RSI=35"]}'
        elif 'risk manager' in p:
            content = 'All risk checks passed for the trade.'
        elif 'groundedness_score' in p or 'evaluate this trading cycle' in p:
            content = '{"groundedness_score": 7.0, "evidence_coverage": 6.0, "overall_quality": "medium", "unsupported_claims": [], "suggestions": ["STRENGTH: Good coverage"]}'
        else:
            content = 'Mock LLM response.'
        return _FakeLLMResponse(content)


def _fake_build_llm(model=None, temperature=None):
    return _FakeLLM()


@pytest.fixture(autouse=True)
def _mock_all_llms(monkeypatch):
    """Patch build_llm in every module that imports it — no test ever reaches a real LLM."""
    for target in [
        'equity_trader.utils.llm_factory.build_llm',
        'equity_trader.agents.fundamentals_analyst.build_llm',
        'equity_trader.agents.news_analyst.build_llm',
        'equity_trader.agents.technical_analyst.build_llm',
        'equity_trader.agents.risk_manager.build_llm',
        'equity_trader.agents.reflection_agent.build_llm',
        'equity_trader.utils.health_check.build_llm',
    ]:
        monkeypatch.setattr(target, _fake_build_llm)
