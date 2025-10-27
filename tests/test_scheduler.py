"""Tests for trading scheduler."""

from datetime import datetime

import pytest
import pytz

from trading_bot.scheduler import TradingScheduler


def test_normal_trading_window():
    """Test normal trading window (e.g., 08:00 - 16:00)."""
    scheduler = TradingScheduler(
        start_time="08:00",
        end_time="16:00",
        timezone="UTC",
    )

    # Inside window
    dt_inside = datetime(2024, 1, 1, 12, 0, 0, tzinfo=pytz.UTC)
    assert scheduler.is_trading_time(dt_inside) is True
    assert scheduler.can_open_position(dt_inside) is True

    # Before window
    dt_before = datetime(2024, 1, 1, 7, 0, 0, tzinfo=pytz.UTC)
    assert scheduler.is_trading_time(dt_before) is False
    assert scheduler.can_open_position(dt_before) is False

    # After window
    dt_after = datetime(2024, 1, 1, 17, 0, 0, tzinfo=pytz.UTC)
    assert scheduler.is_trading_time(dt_after) is False
    assert scheduler.can_open_position(dt_after) is False

    # At start (inclusive)
    dt_start = datetime(2024, 1, 1, 8, 0, 0, tzinfo=pytz.UTC)
    assert scheduler.is_trading_time(dt_start) is True

    # At end (inclusive)
    dt_end = datetime(2024, 1, 1, 16, 0, 0, tzinfo=pytz.UTC)
    assert scheduler.is_trading_time(dt_end) is True


def test_overnight_trading_window():
    """Test overnight trading window (e.g., 22:00 - 06:00)."""
    scheduler = TradingScheduler(
        start_time="22:00",
        end_time="06:00",
        timezone="UTC",
    )

    # During night (after start)
    dt_night = datetime(2024, 1, 1, 23, 0, 0, tzinfo=pytz.UTC)
    assert scheduler.is_trading_time(dt_night) is True

    # During early morning (before end)
    dt_morning = datetime(2024, 1, 1, 5, 0, 0, tzinfo=pytz.UTC)
    assert scheduler.is_trading_time(dt_morning) is True

    # During day (outside window)
    dt_day = datetime(2024, 1, 1, 12, 0, 0, tzinfo=pytz.UTC)
    assert scheduler.is_trading_time(dt_day) is False


def test_timezone_conversion():
    """Test timezone-aware scheduling."""
    # London time 08:00-16:00
    scheduler = TradingScheduler(
        start_time="08:00",
        end_time="16:00",
        timezone="Europe/London",
    )

    # 12:00 UTC = 12:00 GMT (winter) or 13:00 BST (summer)
    # For simplicity, test with UTC time that's clearly in window
    london_tz = pytz.timezone("Europe/London")

    # Create time that's 10:00 London time
    dt = london_tz.localize(datetime(2024, 1, 15, 10, 0, 0))

    assert scheduler.is_trading_time(dt) is True


def test_naive_datetime_assumes_utc():
    """Test that naive datetime is assumed to be UTC."""
    scheduler = TradingScheduler(
        start_time="08:00",
        end_time="16:00",
        timezone="UTC",
    )

    # Naive datetime
    dt_naive = datetime(2024, 1, 1, 12, 0, 0)

    # Should work and be treated as UTC
    assert scheduler.is_trading_time(dt_naive) is True


def test_24_hour_trading():
    """Test 24-hour trading window."""
    scheduler = TradingScheduler(
        start_time="00:00",
        end_time="23:59",
        timezone="UTC",
    )

    # Any time should be valid
    dt1 = datetime(2024, 1, 1, 0, 0, 0, tzinfo=pytz.UTC)
    dt2 = datetime(2024, 1, 1, 12, 0, 0, tzinfo=pytz.UTC)
    dt3 = datetime(2024, 1, 1, 23, 59, 0, tzinfo=pytz.UTC)

    assert scheduler.is_trading_time(dt1) is True
    assert scheduler.is_trading_time(dt2) is True
    assert scheduler.is_trading_time(dt3) is True


def test_invalid_time_format():
    """Test that invalid time format raises error."""
    with pytest.raises(ValueError):
        TradingScheduler(
            start_time="25:00",  # Invalid hour
            end_time="16:00",
            timezone="UTC",
        )

    with pytest.raises(ValueError):
        TradingScheduler(
            start_time="08:00",
            end_time="16:70",  # Invalid minute
            timezone="UTC",
        )
