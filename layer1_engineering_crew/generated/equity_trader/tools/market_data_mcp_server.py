"""Market Data MCP Server"""
from typing import Dict, Any
from ..tools.market_data_fetcher import MarketDataFetcher

class MarketDataMCPServer:
    def __init__(self, fetcher: MarketDataFetcher):
        self.fetcher = MarketDataFetcher()
    
    def get_technical_indicators(self, ticker: str, demo_mode: bool = False) -> Dict[str, Any]:
        indicators = self.fetcher.get_technical_indicators(ticker, demo_mode)
        return indicators.dict()
    
    def get_current_price(self, ticker: str, demo_mode: bool = False) -> float:
        indicators = self.fetcher.get_technical_indicators(ticker, demo_mode)
        return indicators.current_price
    
    def get_ohlcv(self, ticker: str, period: str = "5d", demo_mode: bool = False) -> Dict[str, Any]:
        df = self.fetcher.get_ohlcv(ticker, period, demo_mode)
        return df.to_dict() if df is not None else {}
