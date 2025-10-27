"""Tests for news scoring and policy."""

from datetime import datetime, timedelta

import pytest

from trading_bot.news.news_adapter import NewsArticle
from trading_bot.news.scoring import NewsScorer


@pytest.fixture
def scorer():
    """Create news scorer with default settings."""
    return NewsScorer(
        min_score_to_trade=0.1,
        adjust_params_score=0.4,
        recency_weight=0.3,
    )


@pytest.fixture
def sample_articles():
    """Create sample news articles."""
    now = datetime.now()

    return [
        NewsArticle(
            title="Positive Economic Data",
            summary="Strong growth reported",
            source="Reuters",
            published_at=now - timedelta(minutes=10),
            sentiment=0.8,
            relevance=0.9,
            symbols=["EUR", "USD"],
        ),
        NewsArticle(
            title="Negative Market News",
            summary="Concerns over inflation",
            source="Bloomberg",
            published_at=now - timedelta(minutes=30),
            sentiment=-0.6,
            relevance=0.7,
            symbols=["EUR"],
        ),
        NewsArticle(
            title="Neutral Update",
            summary="Routine data release",
            source="FX Street",
            published_at=now - timedelta(minutes=60),
            sentiment=0.1,
            relevance=0.5,
            symbols=["USD"],
        ),
    ]


def test_calculate_score_with_mixed_sentiment(scorer, sample_articles):
    """Test score calculation with mixed sentiment articles."""
    score = scorer.calculate_score(sample_articles)

    # Score should be between -1 and 1
    assert -1.0 <= score <= 1.0

    # With mixed sentiment, score should be somewhere in middle
    # (weighted by relevance and recency)
    assert score != 0.0  # Should not be exactly neutral


def test_calculate_score_empty_articles(scorer):
    """Test score with no articles."""
    score = scorer.calculate_score([])

    # Should return neutral score
    assert score == 0.0


def test_calculate_score_all_positive(scorer):
    """Test score with all positive articles."""
    now = datetime.now()

    articles = [
        NewsArticle(
            title="Good News 1",
            summary="Positive",
            source="Source",
            published_at=now - timedelta(minutes=5),
            sentiment=0.8,
            relevance=0.9,
            symbols=["EUR"],
        ),
        NewsArticle(
            title="Good News 2",
            summary="Very positive",
            source="Source",
            published_at=now - timedelta(minutes=10),
            sentiment=0.9,
            relevance=0.8,
            symbols=["EUR"],
        ),
    ]

    score = scorer.calculate_score(articles)

    # Should be positive
    assert score > 0.5


def test_calculate_score_all_negative(scorer):
    """Test score with all negative articles."""
    now = datetime.now()

    articles = [
        NewsArticle(
            title="Bad News 1",
            summary="Negative",
            source="Source",
            published_at=now - timedelta(minutes=5),
            sentiment=-0.8,
            relevance=0.9,
            symbols=["EUR"],
        ),
        NewsArticle(
            title="Bad News 2",
            summary="Very negative",
            source="Source",
            published_at=now - timedelta(minutes=10),
            sentiment=-0.9,
            relevance=0.8,
            symbols=["EUR"],
        ),
    ]

    score = scorer.calculate_score(articles)

    # Should be negative
    assert score < -0.5


def test_recency_weighting(scorer):
    """Test that recent articles have more weight."""
    now = datetime.now()

    # Recent positive article
    recent = [
        NewsArticle(
            title="Recent News",
            summary="Recent",
            source="Source",
            published_at=now - timedelta(minutes=5),
            sentiment=0.9,
            relevance=0.8,
            symbols=["EUR"],
        )
    ]

    # Old positive article
    old = [
        NewsArticle(
            title="Old News",
            summary="Old",
            source="Source",
            published_at=now - timedelta(minutes=120),  # 2 hours ago
            sentiment=0.9,
            relevance=0.8,
            symbols=["EUR"],
        )
    ]

    score_recent = scorer.calculate_score(recent)
    score_old = scorer.calculate_score(old)

    # Recent article should have higher impact
    assert score_recent > score_old


def test_get_action_continue(scorer):
    """Test continue action for moderate score."""
    # Score above min_score_to_trade but below adjust threshold
    action = scorer.get_action(0.25)
    assert action == "continue"


def test_get_action_pause(scorer):
    """Test pause action for low score."""
    # Score below min_score_to_trade (0.1)
    action = scorer.get_action(0.05)
    assert action == "pause"

    action = scorer.get_action(-0.05)
    assert action == "pause"


def test_get_action_adjust(scorer):
    """Test adjust action for high score."""
    # Score above adjust_params_score (0.4)
    action = scorer.get_action(0.5)
    assert action == "adjust"

    action = scorer.get_action(-0.5)
    assert action == "adjust"


def test_get_param_adjustments(scorer):
    """Test parameter adjustments for high volatility."""
    # High score should trigger adjustments
    adjustments = scorer.get_param_adjustments(0.5)

    assert "risk_per_trade_mult" in adjustments
    assert adjustments["risk_per_trade_mult"] == 0.5  # Reduce to 50%

    # Low score should not trigger adjustments
    adjustments = scorer.get_param_adjustments(0.2)
    assert len(adjustments) == 0


def test_should_close_position_long(scorer):
    """Test position close decision for long."""
    # Strongly negative news should close long
    should_close = scorer.should_close_position(-0.6, "long", aggressive=False)
    assert should_close is True

    # Mildly negative should not close (non-aggressive)
    should_close = scorer.should_close_position(-0.4, "long", aggressive=False)
    assert should_close is False

    # Mildly negative should close (aggressive)
    should_close = scorer.should_close_position(-0.4, "long", aggressive=True)
    assert should_close is True


def test_should_close_position_short(scorer):
    """Test position close decision for short."""
    # Strongly positive news should close short
    should_close = scorer.should_close_position(0.6, "short", aggressive=False)
    assert should_close is True

    # Mildly positive should not close (non-aggressive)
    should_close = scorer.should_close_position(0.4, "short", aggressive=False)
    assert should_close is False
