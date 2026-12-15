"""MarketDataFetcher per blueprint - ta library indicators + demo fallback"""
import logging
import json
import math
import pandas as pd
import ta
import yfinance as yf
from pathlib import Path
from typing import Dict, Any, Optional
from ..graph.state import TechnicalIndicators

logger = logging.getLogger(__name__)

def _safe_float(val, default: float = 0.0) -> float:
    """Convert to float, returning default for NaN/None."""
    try:
        f = float(val)
        return default if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return default

class MarketDataFetcher:
    def __init__(self, demo_data_dir: str = "demo_data"):
        self.demo_data_dir = Path(demo_data_dir)
        self.demo_data_dir.mkdir(exist_ok=True)

    def get_ohlcv(self, ticker: str, period: str = "3mo", demo_mode: bool = False) -> Optional[pd.DataFrame]:
        """Fetch OHLCV with demo fallback"""
        try:
            if demo_mode:
                return self._load_demo_ohlcv(ticker)

            ticker_obj = yf.Ticker(ticker)
            df = ticker_obj.history(period=period)
            if df.empty:
                logger.warning(f"No OHLCV data for {ticker}")
                return None
            return df
        except Exception as e:
            logger.error(f"Failed to fetch OHLCV for {ticker}: {e}")
            return None

    def _load_demo_ohlcv(self, ticker: str) -> Optional[pd.DataFrame]:
        """Load from demo_data/{ticker}_{YYYYMMDD}.json"""
        try:
            demo_file = self.demo_data_dir / f"{ticker}_20250317.json"  # Fixed demo date
            if demo_file.exists():
                data = json.loads(demo_file.read_text())
                return pd.DataFrame(data['ohlcv'])
            logger.warning(f"Demo data not found: {demo_file}")
            return None
        except Exception as e:
            logger.error(f"Failed to load demo OHLCV: {e}")
            return None

    def get_technical_indicators(self, ticker: str, demo_mode: bool = False) -> TechnicalIndicators:
        """ta library computes EXACTLY these indicators per blueprint"""
        df = self.get_ohlcv(ticker, demo_mode=demo_mode)
        if df is None or df.empty:
            logger.warning(f"No data for technical indicators: {ticker}")
            return TechnicalIndicators(
                rsi_14=50.0, macd=0.0, macd_signal=0.0, macd_histogram=0.0,
                sma_20=100.0, sma_50=100.0, bb_upper=105.0, bb_lower=95.0, bb_middle=100.0,
                atr_14=2.0, price_change_pct=0.0, current_price=100.0, volume=1000000
            )

        try:
            close = df['Close']
            high = df['High']
            low = df['Low']

            # RSI(14)
            rsi_14 = ta.momentum.RSIIndicator(close, window=14).rsi().iloc[-1]

            # MACD(12,26,9)
            macd_obj = ta.trend.MACD(close, window_slow=26, window_fast=12, window_sign=9)
            macd_val = macd_obj.macd().iloc[-1]
            macd_signal = macd_obj.macd_signal().iloc[-1]
            macd_histogram = macd_obj.macd_diff().iloc[-1]

            # SMA(20) and SMA(50)
            sma_20 = ta.trend.SMAIndicator(close, window=20).sma_indicator().iloc[-1]
            sma_50 = ta.trend.SMAIndicator(close, window=50).sma_indicator().iloc[-1]

            # Bollinger Bands (window=20, std=2)
            bb_obj = ta.volatility.BollingerBands(close, window=20, window_dev=2)
            bb_upper = bb_obj.bollinger_hband().iloc[-1]
            bb_lower = bb_obj.bollinger_lband().iloc[-1]
            bb_middle = bb_obj.bollinger_mavg().iloc[-1]

            # ATR(14)
            atr_14 = ta.volatility.AverageTrueRange(high, low, close, window=14).average_true_range().iloc[-1]

            # Price change and current price
            current_price = float(close.iloc[-1])
            prev_price = float(close.iloc[-2]) if len(close) > 1 else current_price
            price_change_pct = ((current_price - prev_price) / prev_price) * 100 if prev_price != 0 else 0.0

            return TechnicalIndicators(
                rsi_14=_safe_float(rsi_14, 50.0),
                macd=_safe_float(macd_val), macd_signal=_safe_float(macd_signal),
                macd_histogram=_safe_float(macd_histogram),
                sma_20=_safe_float(sma_20, current_price), sma_50=_safe_float(sma_50, current_price),
                bb_upper=_safe_float(bb_upper, current_price * 1.05),
                bb_lower=_safe_float(bb_lower, current_price * 0.95),
                bb_middle=_safe_float(bb_middle, current_price),
                atr_14=_safe_float(atr_14, 2.0),
                price_change_pct=_safe_float(price_change_pct),
                current_price=current_price,
                volume=int(df['Volume'].iloc[-1])
            )
        except Exception as e:
            logger.error(f"Failed to compute technical indicators for {ticker}: {e}")
            return TechnicalIndicators(
                rsi_14=50.0, macd=0.0, macd_signal=0.0, macd_histogram=0.0,
                sma_20=100.0, sma_50=100.0, bb_upper=105.0, bb_lower=95.0, bb_middle=100.0,
                atr_14=2.0, price_change_pct=0.0, current_price=100.0, volume=1000000
            )
    
    def get_demo_data(self, ticker: str, date: str) -> Dict[str, Any]:
        """Full demo data package - raises FileNotFoundError if file missing."""
        demo_file = self.demo_data_dir / f"{ticker}_{date}.json"
        if not demo_file.exists():
            raise FileNotFoundError(f"Demo data not found: {demo_file}")
        try:
            return json.loads(demo_file.read_text())
        except Exception as e:
            logger.error(f"Failed to load demo data: {e}")
            raise
