"""Trading window scheduler with timezone support."""

import logging
from datetime import datetime, time
from typing import Optional

import pytz

logger = logging.getLogger(__name__)


class TradingScheduler:
    """Manages trading window based on timezone and hours."""

    def __init__(
        self,
        start_time: str,
        end_time: str,
        timezone: str = "UTC",
    ):
        """
        Initialize scheduler.

        Args:
            start_time: Start time in HH:MM format
            end_time: End time in HH:MM format
            timezone: Timezone string (e.g., 'Europe/London', 'America/New_York')
        """
        self.start_time = self._parse_time(start_time)
        self.end_time = self._parse_time(end_time)
        self.timezone = pytz.timezone(timezone)

        logger.info(
            f"Trading window: {start_time} - {end_time} {timezone}"
        )

    @staticmethod
    def _parse_time(time_str: str) -> time:
        """Parse time string in HH:MM format."""
        try:
            hour, minute = map(int, time_str.split(":"))
            return time(hour=hour, minute=minute)
        except Exception as e:
            raise ValueError(f"Invalid time format '{time_str}'. Use HH:MM format.") from e

    def is_trading_time(self, dt: Optional[datetime] = None) -> bool:
        """
        Check if given datetime is within trading window.

        Args:
            dt: Datetime to check. If None, uses current time.

        Returns:
            True if within trading window
        """
        if dt is None:
            dt = datetime.now(self.timezone)
        elif dt.tzinfo is None:
            # Assume UTC if no timezone
            dt = pytz.utc.localize(dt).astimezone(self.timezone)
        else:
            dt = dt.astimezone(self.timezone)

        current_time = dt.time()

        # Handle overnight windows (e.g., 22:00 - 06:00)
        if self.start_time <= self.end_time:
            # Normal window (e.g., 08:00 - 16:00)
            return self.start_time <= current_time <= self.end_time
        else:
            # Overnight window
            return current_time >= self.start_time or current_time <= self.end_time

    def can_open_position(self, dt: Optional[datetime] = None) -> bool:
        """
        Check if new positions can be opened.

        Args:
            dt: Datetime to check. If None, uses current time.

        Returns:
            True if new positions can be opened
        """
        return self.is_trading_time(dt)

    def should_close_positions(self, dt: Optional[datetime] = None) -> bool:
        """
        Check if positions should be closed (outside trading window).

        Args:
            dt: Datetime to check. If None, uses current time.

        Returns:
            True if outside trading window
        """
        # For now, we allow positions to remain open outside trading window
        # This can be configured differently based on strategy
        return False

    def time_until_open(self, dt: Optional[datetime] = None) -> Optional[int]:
        """
        Get seconds until trading window opens.

        Args:
            dt: Datetime to check. If None, uses current time.

        Returns:
            Seconds until open, or None if currently in trading window
        """
        if self.is_trading_time(dt):
            return None

        if dt is None:
            dt = datetime.now(self.timezone)
        elif dt.tzinfo is None:
            dt = pytz.utc.localize(dt).astimezone(self.timezone)

        # Calculate time until next window
        current_time = dt.time()
        next_open = datetime.combine(dt.date(), self.start_time)
        next_open = self.timezone.localize(next_open)

        if current_time > self.start_time:
            # Window is tomorrow
            next_open = next_open + pd.Timedelta(days=1)

        delta = next_open - dt
        return int(delta.total_seconds())
