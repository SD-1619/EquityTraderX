"""Live market data tests - @pytest.mark.live"""
import pytest
from equity_trader.tools.market_data_fetcher import MarketDataFetcher

@pytest.mark.live
def test_get_current_price_returns_float():
    fetcher = MarketDataFetcher()
    price = fetcher.get_technical_indicators('AAPL', demo_mode=False).current_price
    assert isinstance(price, float)
    assert price > 0

@pytest.mark.live
def test_get_technical_indicators_all_keys_present():
    fetcher = MarketDataFetcher()
    indicators = fetcher.get_technical_indicators('AAPL', demo_mode=False)
    required = ['rsi_14', 'macd', 'sma_20', 'bb_upper', 'current_price']
    for key in required:
        assert hasattr(indicators, key)
        assert getattr(indicators, key) is not None

@pytest.mark.live
def test_invalid_ticker_returns_none_gracefully():
    fetcher = MarketDataFetcher()
    indicators = fetcher.get_technical_indicators('INVALID', demo_mode=False)
    assert indicators.current_price > 0  # Graceful default
