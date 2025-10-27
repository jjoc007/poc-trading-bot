"""Abstract news adapter interface using Strategy Pattern."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import List


@dataclass
class NewsArticle:
    """News article data."""

    title: str
    summary: str
    source: str
    published_at: datetime
    sentiment: float  # -1.0 to 1.0
    relevance: float  # 0.0 to 1.0
    symbols: List[str]  # Related symbols


class NewsAdapter(ABC):
    """Abstract base class for news providers."""

    @abstractmethod
    def fetch_news(
        self, symbols: List[str], lookback_minutes: int = 90
    ) -> List[NewsArticle]:
        """
        Fetch news for given symbols.

        Args:
            symbols: List of trading symbols
            lookback_minutes: How far back to look for news

        Returns:
            List of news articles
        """
        pass

    @abstractmethod
    def get_provider_name(self) -> str:
        """Get provider name."""
        pass
