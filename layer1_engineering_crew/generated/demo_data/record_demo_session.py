"""Record live session for DEMO mode replay"""
import argparse
import json
import yfinance as yf
from datetime import datetime
from pathlib import Path
from equity_trader.tools.market_data_fetcher import MarketDataFetcher
from equity_trader.researcher.brave_search import BraveSearchClient
from equity_trader.researcher.finnhub_client import FinnhubClient

def record_session(ticker: str, date: str = None):
    """Record OHLCV + technicals + research to demo_data/{ticker}_{YYYYMMDD}.json"""
    if date is None:
        date = datetime.now().strftime('%Y%m%d')
    
    output_file = Path(f"demo_data/{ticker}_{date}.json")
    output_file.parent.mkdir(exist_ok=True)
    
    # Market data
    fetcher = MarketDataFetcher()
    ohlcv = fetcher.get_ohlcv(ticker, period="5d", demo_mode=False)
    technicals = fetcher.get_technical_indicators(ticker, demo_mode=False)
    
    # Research (empty for demo consistency)
    brave = BraveSearchClient()
    finnhub = FinnhubClient()
    research = {
        'headlines': [],
        'urls': brave.search(f"{ticker} demo"),
        'earnings_context': 'none'
    }
    
    demo_data = {
        'ticker': ticker,
        'date': date,
        'ohlcv': ohlcv.to_dict() if ohlcv is not None else {},
        'technicals': technicals.dict(),
        'research': research,
        'recorded_at': datetime.now().isoformat()
    }
    
    output_file.write_text(json.dumps(demo_data, indent=2))
    print(f"Demo data recorded: {output_file}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser("Record Demo Session")
    parser.add_argument("ticker", help="Ticker symbol")
    parser.add_argument("--date", help="YYYYMMDD override")
    args = parser.parse_args()
    record_session(args.ticker, args.date)
