"""Brave Search client per blueprint - graceful empty fallback"""
import logging
import os
from typing import List
import requests

logger = logging.getLogger(__name__)

class BraveSearchClient:
    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.getenv('BRAVE_SEARCH_API_KEY')
        self.base_url = "https://api.search.brave.com/res/v1/web/search"
        if not self.api_key:
            logger.warning("BRAVE_SEARCH_API_KEY not set - searches will return empty")
    
    def search(self, query: str, count: int = 5) -> List[str]:
        """Return top URLs, empty list on any failure"""
        if not self.api_key:
            logger.warning(f"Brave Search unavailable - query: {query}")
            return []
        
        try:
            headers = {"X-Subscription-Token": self.api_key}
            params = {"q": query, "count": count}
            
            response = requests.get(self.base_url, headers=headers, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            urls = [result['url'] for result in data.get('web', {}).get('results', [])[:count]]
            logger.info(f"Brave Search '{query}': found {len(urls)} URLs")
            return urls
            
        except Exception as e:
            logger.error(f"Brave Search failed for '{query}': {e}")
            return []
