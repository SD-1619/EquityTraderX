"""Web content fetcher for researcher - graceful fallback"""
import logging
import requests
from bs4 import BeautifulSoup
from typing import List, Optional
import re

logger = logging.getLogger(__name__)

class WebFetcher:
    @staticmethod
    def fetch_content(urls: List[str], max_urls: int = 2) -> List[str]:
        """Fetch top N URLs, extract relevant text, return empty on failure"""
        contents = []
        for i, url in enumerate(urls[:max_urls]):
            try:
                response = requests.get(url, timeout=10, headers={'User-Agent': 'EquityTraderX/1.0'})
                response.raise_for_status()
                
                soup = BeautifulSoup(response.text, 'html.parser')
                # Remove script/style
                for script in soup(["script", "style"]):
                    script.decompose()
                
                text = soup.get_text()
                # Clean and truncate
                lines = (line.strip() for line in text.splitlines())
                chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
                text = ' '.join(chunk for chunk in chunks if chunk)
                
                # Extract stock-relevant content
                stock_pattern = re.compile(r'(AAPL|MSFT|GOOGL|AMZN|NVDA|TSLA|RIVN|LCID)', re.IGNORECASE)
                if stock_pattern.search(text):
                    contents.append(text[:2000])  # Truncate
                    logger.info(f"Fetched content from {url}")
                
            except Exception as e:
                logger.warning(f"Failed to fetch {url}: {e}")
                continue
        
        logger.info(f"Web fetcher processed {len(contents)}/{len(urls[:max_urls])} URLs")
        return contents
