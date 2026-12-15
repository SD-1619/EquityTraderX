"""Demo mode tests per blueprint"""
import pytest
from equity_trader.tools.market_data_fetcher import MarketDataFetcher
from unittest.mock import patch, mock_open

def test_demo_mode_reads_json_not_api(demo_mode_fixture):
    fetcher = MarketDataFetcher(demo_data_dir=demo_mode_fixture)
    indicators = fetcher.get_technical_indicators('AAPL', demo_mode=True)
    assert indicators.current_price == 100.0  # From demo JSON default

def test_demo_mode_raises_if_file_missing(demo_mode_fixture):
    fetcher = MarketDataFetcher(demo_data_dir=demo_mode_fixture)
    with pytest.raises(FileNotFoundError):
        fetcher.get_demo_data('NONEXISTENT', '20250317')

@patch('yfinance.Ticker')
def test_live_mode_calls_yfinance(mock_yf, demo_mode_fixture):
    fetcher = MarketDataFetcher()
    fetcher.get_technical_indicators('AAPL', demo_mode=False)
    mock_yf.assert_called_once()
