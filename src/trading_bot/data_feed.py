"""Data feed abstraction for OHLCV data from multiple sources."""

import logging
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import pandas as pd

logger = logging.getLogger(__name__)


class DataFeed(ABC):
    """Abstract base class for data feeds."""

    @abstractmethod
    def get_rates(
        self, symbol: str, timeframe: str, start: datetime, count: int
    ) -> pd.DataFrame:
        """Get OHLCV data."""
        pass


class MT5DataFeed(DataFeed):
    """Data feed from MetaTrader 5."""

    def __init__(self, mt5_adapter):
        self.mt5 = mt5_adapter

    def get_rates(
        self, symbol: str, timeframe: str, start: datetime, count: int
    ) -> pd.DataFrame:
        """Get OHLCV data from MT5."""
        return self.mt5.get_rates(symbol, timeframe, start, count)


class CSVDataFeed(DataFeed):
    """Data feed from CSV file."""

    def __init__(self, csv_path: str):
        self.csv_path = Path(csv_path)
        if not self.csv_path.exists():
            raise FileNotFoundError(f"CSV file not found: {csv_path}")

        # Load and validate CSV
        self.df = pd.read_csv(csv_path)
        required_columns = ["timestamp", "open", "high", "low", "close", "volume"]

        # Try alternative column names
        column_mapping = {
            "time": "timestamp",
            "datetime": "timestamp",
            "date": "timestamp",
            "tick_volume": "volume",
            "real_volume": "volume",
        }

        for old_name, new_name in column_mapping.items():
            if old_name in self.df.columns and new_name not in self.df.columns:
                self.df.rename(columns={old_name: new_name}, inplace=True)

        # Validate required columns
        missing = [col for col in required_columns if col not in self.df.columns]
        if missing:
            raise ValueError(f"CSV missing required columns: {missing}")

        # Convert timestamp to datetime
        self.df["timestamp"] = pd.to_datetime(self.df["timestamp"])
        self.df = self.df.sort_values("timestamp").reset_index(drop=True)

        logger.info(f"Loaded {len(self.df)} rows from {csv_path}")

    def get_rates(
        self, symbol: str, timeframe: str, start: datetime, count: int
    ) -> pd.DataFrame:
        """Get OHLCV data from CSV."""
        # Filter by start date
        df = self.df[self.df["timestamp"] >= start].copy()

        # Limit to count
        if count > 0:
            df = df.head(count)

        return df


class MockDataFeed(DataFeed):
    """Mock data feed for testing."""

    def __init__(self, data: Optional[pd.DataFrame] = None):
        if data is None:
            # Generate simple mock data
            dates = pd.date_range(start="2024-01-01", periods=100, freq="5min")
            self.data = pd.DataFrame(
                {
                    "timestamp": dates,
                    "open": 1.1000 + (pd.Series(range(100)) % 20) * 0.0001,
                    "high": 1.1010 + (pd.Series(range(100)) % 20) * 0.0001,
                    "low": 1.0990 + (pd.Series(range(100)) % 20) * 0.0001,
                    "close": 1.1005 + (pd.Series(range(100)) % 20) * 0.0001,
                    "volume": 1000,
                }
            )
        else:
            self.data = data

    def get_rates(
        self, symbol: str, timeframe: str, start: datetime, count: int
    ) -> pd.DataFrame:
        """Get mock OHLCV data."""
        df = self.data[self.data["timestamp"] >= start].copy()
        if count > 0:
            df = df.head(count)
        return df
