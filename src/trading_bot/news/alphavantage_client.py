"""Alpha Vantage news API client."""

import logging
import time
from datetime import datetime, timedelta
from typing import List, Optional

import requests

from .news_adapter import NewsAdapter, NewsArticle

logger = logging.getLogger(__name__)


class AlphaVantageClient(NewsAdapter):
    """Alpha Vantage news sentiment API client."""

    BASE_URL = "https://www.alphavantage.co/query"

    def __init__(self, api_key: str, max_retries: int = 3):
        """
        Initialize Alpha Vantage client.

        Args:
            api_key: Alpha Vantage API key
            max_retries: Maximum retry attempts
        """
        self.api_key = api_key
        self.max_retries = max_retries

    def fetch_news(
        self, symbols: List[str], lookback_minutes: int = 90
    ) -> List[NewsArticle]:
        """
        Fetch news from Alpha Vantage.

        Args:
            symbols: List of trading symbols
            lookback_minutes: How far back to look for news

        Returns:
            List of news articles
        """
        if not self.api_key:
            logger.warning("No Alpha Vantage API key provided")
            return []

        # Convert Forex symbols to Alpha Vantage format
        # EURUSD -> EUR, USD
        topics = self._convert_symbols(symbols)

        articles = []

        for topic in topics:
            try:
                topic_articles = self._fetch_for_topic(topic, lookback_minutes)
                articles.extend(topic_articles)
            except Exception as e:
                logger.error(f"Error fetching news for {topic}: {e}")
                continue

        # Remove duplicates
        articles = self._deduplicate(articles)

        logger.info(f"Fetched {len(articles)} news articles")
        return articles

    def _convert_symbols(self, symbols: List[str]) -> List[str]:
        """Convert trading symbols to news topics."""
        topics = set()

        for symbol in symbols:
            # For Forex pairs like EURUSD, extract currencies
            if len(symbol) == 6:
                topics.add(symbol[:3])  # EUR
                topics.add(symbol[3:])  # USD
            # For crypto like BTCUSD
            elif "BTC" in symbol:
                topics.add("cryptocurrency")
            elif "ETH" in symbol:
                topics.add("cryptocurrency")
            else:
                topics.add("forex")

        return list(topics)

    def _fetch_for_topic(self, topic: str, lookback_minutes: int) -> List[NewsArticle]:
        """Fetch news for a specific topic."""
        params = {
            "function": "NEWS_SENTIMENT",
            "topics": topic,
            "apikey": self.api_key,
            "limit": 50,
        }

        for attempt in range(self.max_retries):
            try:
                response = requests.get(self.BASE_URL, params=params, timeout=10)
                response.raise_for_status()

                data = response.json()

                if "feed" not in data:
                    logger.warning(f"No feed in response for {topic}")
                    return []

                # Parse articles
                articles = []
                cutoff_time = datetime.now() - timedelta(minutes=lookback_minutes)

                for item in data["feed"]:
                    published_str = item.get("time_published", "")
                    if not published_str:
                        continue

                    # Parse time: format is like "20240101T120000"
                    try:
                        published_at = datetime.strptime(published_str, "%Y%m%dT%H%M%S")
                    except ValueError:
                        continue

                    if published_at < cutoff_time:
                        continue

                    # Get sentiment
                    sentiment_score = float(item.get("overall_sentiment_score", 0.0))

                    # Get relevance (average of ticker sentiments)
                    tickers = item.get("ticker_sentiment", [])
                    relevance = 0.5  # Default
                    if tickers:
                        relevance = sum(
                            float(t.get("relevance_score", 0.5)) for t in tickers
                        ) / len(tickers)

                    article = NewsArticle(
                        title=item.get("title", ""),
                        summary=item.get("summary", ""),
                        source=item.get("source", ""),
                        published_at=published_at,
                        sentiment=sentiment_score,
                        relevance=relevance,
                        symbols=[topic],
                    )

                    articles.append(article)

                return articles

            except requests.RequestException as e:
                logger.warning(
                    f"Request failed for {topic} (attempt {attempt + 1}/{self.max_retries}): {e}"
                )
                if attempt < self.max_retries - 1:
                    time.sleep(2 ** attempt)  # Exponential backoff
                else:
                    logger.error(f"Failed to fetch news for {topic} after all retries")
                    return []

        return []

    def _deduplicate(self, articles: List[NewsArticle]) -> List[NewsArticle]:
        """Remove duplicate articles."""
        seen_titles = set()
        unique_articles = []

        for article in articles:
            if article.title not in seen_titles:
                seen_titles.add(article.title)
                unique_articles.append(article)

        return unique_articles

    def get_provider_name(self) -> str:
        """Get provider name."""
        return "AlphaVantage"


class MockNewsClient(NewsAdapter):
    """Mock news client for testing."""

    def __init__(self, mock_sentiment: float = 0.0):
        """
        Initialize mock client.

        Args:
            mock_sentiment: Fixed sentiment to return
        """
        self.mock_sentiment = mock_sentiment

    def fetch_news(
        self, symbols: List[str], lookback_minutes: int = 90
    ) -> List[NewsArticle]:
        """Return mock news."""
        return [
            NewsArticle(
                title="Mock News Article",
                summary="This is a mock news article for testing",
                source="MockSource",
                published_at=datetime.now(),
                sentiment=self.mock_sentiment,
                relevance=0.8,
                symbols=symbols,
            )
        ]

    def get_provider_name(self) -> str:
        """Get provider name."""
        return "Mock"
