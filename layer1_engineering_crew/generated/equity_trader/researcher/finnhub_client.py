"""Finnhub client per blueprint - graceful empty fallback"""
import logging
import os
from typing import List, Dict, Any
from datetime import datetime, timedelta
import requests

logger = logging.getLogger(__name__)

class FinnhubClient:
    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.getenv('FINNHUB_API_KEY')
        self.base_url = "https://finnhub.io/api/v1"
        if not self.api_key:
            logger.warning("FINNHUB_API_KEY not set - earnings/news will use fallbacks")
    
    def get_earnings_calendar(self, ticker: str, from_date: str, to_date: str) -> bool:
        """Primary earnings detection - returns True if earnings day"""
        if not self.api_key:
            logger.warning("Finnhub unavailable for earnings calendar")
            return False
        
        try:
            url = f"{self.base_url}/calendar/earnings"
            params = {"symbol": ticker, "from": from_date, "to": to_date, "token": self.api_key}
            
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            earnings_today = any(
                event.get('date') == datetime.now().strftime('%Y-%m-%d')
                for event in data.get('earningsCalendar', [])
            )
            
            logger.info(f"Finnhub earnings check {ticker}: {'YES' if earnings_today else 'NO'}")
            return earnings_today
            
        except Exception as e:
            logger.error(f"Finnhub earnings calendar failed for {ticker}: {e}")
            return False
    
    def get_company_news(self, ticker: str, from_date: str, to_date: str) -> List[Dict[str, Any]]:
        """Company news fallback"""
        if not self.api_key:
            return []
        
        try:
            url = f"{self.base_url}/company-news"
            params = {"symbol": ticker, "from": from_date, "to": to_date, "token": self.api_key}
            
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            news = response.json()
            logger.info(f"Finnhub news for {ticker}: {len(news)} articles")
            return news
            
        except Exception as e:
            logger.error(f"Finnhub news failed for {ticker}: {e}")
            return []
