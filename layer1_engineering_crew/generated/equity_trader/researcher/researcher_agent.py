"""ResearcherAgent - orchestrates BraveSearch, FinnhubClient, WebFetcher for macro + news context"""
import logging
from datetime import datetime, timedelta
from typing import List
from ..graph.state import ResearchContext
from .brave_search import BraveSearchClient
from .finnhub_client import FinnhubClient
from .web_fetcher import WebFetcher

logger = logging.getLogger(__name__)


class ResearcherAgent:
    def __init__(self):
        self.brave = BraveSearchClient()
        self.finnhub = FinnhubClient()
        self.fetcher = WebFetcher()

    def gather_research(self, ticker: str, demo_mode: bool = False) -> ResearchContext:
        """Orchestrate brave_search, finnhub_client, web_fetcher to gather macro context
        and news. Returns ResearchContext with fields matching graph/state.py exactly."""
        if demo_mode:
            return self._demo_context(ticker)

        today = datetime.now().strftime('%Y-%m-%d')
        week_ago = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')

        # --- Step 1: Brave Search for recent news headlines + URLs ---
        headlines: List[str] = []
        urls: List[str] = []
        try:
            search_urls = self.brave.search(f"{ticker} stock news earnings {today}", count=5)
            urls.extend(search_urls)
            macro_urls = self.brave.search(f"market macro outlook {today}", count=3)
            urls.extend(macro_urls)
        except Exception as e:
            logger.warning(f"Brave search failed: {e}")

        # --- Step 2: Web content extraction ---
        macro_overview = ""
        try:
            contents = self.fetcher.fetch_content(urls, max_urls=3)
            for content in contents:
                # Extract headline-like sentences (first 100 chars of each content block)
                first_line = content.split('\n')[0][:150].strip()
                if first_line:
                    headlines.append(first_line)
            if contents:
                macro_overview = ' '.join(contents[:1])[:500]
        except Exception as e:
            logger.warning(f"Web fetcher failed: {e}")

        # --- Step 3: Finnhub earnings calendar ---
        earnings_context = "none"
        try:
            has_earnings = self.finnhub.get_earnings_calendar(ticker, today, today)
            if has_earnings:
                earnings_context = "calendar"
        except Exception as e:
            logger.warning(f"Finnhub earnings check failed: {e}")

        # --- Step 4: Finnhub company news as additional headlines ---
        try:
            news_items = self.finnhub.get_company_news(ticker, week_ago, today)
            for item in news_items[:5]:
                headline = item.get('headline', item.get('summary', ''))[:150]
                if headline and headline not in headlines:
                    headlines.append(headline)
            if news_items and earnings_context == "none":
                earnings_context = "headlines"
            elif news_items and earnings_context == "calendar":
                earnings_context = "both"
        except Exception as e:
            logger.warning(f"Finnhub news failed: {e}")

        logger.info(
            f"Research for {ticker}: {len(headlines)} headlines, "
            f"{len(urls)} urls, earnings={earnings_context}"
        )

        return ResearchContext(
            headlines=headlines[:10],
            urls=urls[:8],
            earnings_context=earnings_context,
            macro_overview=macro_overview[:500],
        )

    def _demo_context(self, ticker: str) -> ResearchContext:
        """Return placeholder research context in demo mode."""
        return ResearchContext(
            headlines=[
                f"{ticker} reports quarterly earnings in line with expectations",
                f"Analysts maintain neutral outlook on {ticker}",
                "Market volatility continues amid macro uncertainty",
            ],
            urls=[],
            earnings_context="none",
            macro_overview="Demo mode: macro overview unavailable.",
        )
