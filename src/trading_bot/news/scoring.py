"""News scoring and impact assessment."""

import logging
from datetime import datetime, timedelta
from typing import List, Optional

from .news_adapter import NewsArticle

logger = logging.getLogger(__name__)


class NewsScorer:
    """
    Calculate news impact score and determine trading actions.

    Score range: -1.0 (very negative) to 1.0 (very positive)

    Actions based on score:
    - score < min_score_to_trade: Pause new entries
    - score >= adjust_params_score: Tighten filters (increase SL, reduce size, etc.)
    - Otherwise: Continue normal trading
    """

    def __init__(
        self,
        min_score_to_trade: float = 0.1,
        adjust_params_score: float = 0.4,
        recency_weight: float = 0.3,
    ):
        """
        Initialize news scorer.

        Args:
            min_score_to_trade: Minimum score to allow trading
            adjust_params_score: Score threshold to tighten parameters
            recency_weight: Weight for recency in scoring (0-1)
        """
        self.min_score_to_trade = min_score_to_trade
        self.adjust_params_score = adjust_params_score
        self.recency_weight = recency_weight

    def calculate_score(
        self, articles: List[NewsArticle], current_time: Optional[datetime] = None
    ) -> float:
        """
        Calculate aggregate news score.

        Args:
            articles: List of news articles
            current_time: Current time (for recency calculation)

        Returns:
            Aggregate score (-1.0 to 1.0)
        """
        if not articles:
            return 0.0  # Neutral if no news

        if current_time is None:
            current_time = datetime.now()

        weighted_sentiments = []
        total_weight = 0.0

        for article in articles:
            # Calculate recency weight (more recent = higher weight)
            time_diff = (current_time - article.published_at).total_seconds() / 60  # minutes
            recency_factor = max(0.0, 1.0 - (time_diff / 120))  # Decay over 2 hours

            # Combine relevance and recency
            weight = (
                article.relevance * (1 - self.recency_weight)
                + recency_factor * self.recency_weight
            )

            weighted_sentiments.append(article.sentiment * weight)
            total_weight += weight

        if total_weight == 0:
            return 0.0

        # Calculate weighted average
        score = sum(weighted_sentiments) / total_weight

        # Clamp to [-1, 1]
        score = max(-1.0, min(1.0, score))

        logger.info(
            f"News score: {score:.3f} (from {len(articles)} articles, "
            f"avg sentiment: {sum(a.sentiment for a in articles)/len(articles):.3f})"
        )

        return score

    def get_action(self, score: float) -> str:
        """
        Determine trading action based on score.

        Args:
            score: News score

        Returns:
            Action: 'continue', 'pause', or 'adjust'
        """
        if abs(score) < self.min_score_to_trade:
            logger.info(f"Action: PAUSE (score {score:.3f} < threshold {self.min_score_to_trade})")
            return "pause"

        if abs(score) >= self.adjust_params_score:
            logger.info(
                f"Action: ADJUST (score {score:.3f} >= threshold {self.adjust_params_score})"
            )
            return "adjust"

        return "continue"

    def get_param_adjustments(self, score: float) -> dict:
        """
        Get parameter adjustments based on news score.

        Args:
            score: News score

        Returns:
            Dictionary of parameter adjustments
        """
        adjustments = {}

        if abs(score) >= self.adjust_params_score:
            # High volatility expected - tighten risk controls
            adjustments["risk_per_trade_mult"] = 0.5  # Reduce risk to 50%
            adjustments["sl_atr_mult_add"] = 0.5  # Increase SL buffer
            adjustments["ema_slow_add"] = 10  # Require stronger trend

            logger.info(f"Param adjustments: {adjustments}")

        return adjustments

    def should_close_position(
        self, score: float, position_side: str, aggressive: bool = False
    ) -> bool:
        """
        Determine if existing position should be closed due to news.

        Args:
            score: News score
            position_side: 'long' or 'short'
            aggressive: If True, close on weaker contrary signals

        Returns:
            True if position should be closed
        """
        threshold = -0.3 if aggressive else -0.5

        # Close long if strongly negative news
        if position_side.lower() == "long" and score < threshold:
            logger.warning(f"Closing LONG position due to negative news: {score:.3f}")
            return True

        # Close short if strongly positive news
        if position_side.lower() == "short" and score > -threshold:
            logger.warning(f"Closing SHORT position due to positive news: {score:.3f}")
            return True

        return False
