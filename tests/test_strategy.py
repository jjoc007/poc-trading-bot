"""Tests for strategy signal generation and RR validation."""

import pandas as pd
import pytest

from trading_bot.config import Config
from trading_bot.risk import RiskManager
from trading_bot.scheduler import TradingScheduler
from trading_bot.strategy import TrendFollowingStrategy
from trading_bot.tp_manager import DynamicTPManager


@pytest.fixture
def config():
    """Create test configuration."""
    return {
        "symbol": "EURUSD",
        "timeframe": "M5",
        "timezone": "UTC",
        "trading_window": {"start": "00:00", "end": "23:59"},
        "risk": {"rr_target": 3.0, "risk_per_trade": 0.01, "sl_atr_mult": 1.5},
        "indicators": {
            "ema_fast": 20,
            "ema_slow": 50,
            "rsi_period": 14,
            "atr_period": 14,
        },
        "tp_dynamic": {"enable": True, "trigger_progress": 0.75, "step_fraction": 0.10},
    }


@pytest.fixture
def strategy(config):
    """Create strategy instance."""
    risk_manager = RiskManager(
        risk_per_trade=config["risk"]["risk_per_trade"],
        rr_target=config["risk"]["rr_target"],
        sl_atr_mult=config["risk"]["sl_atr_mult"],
    )

    scheduler = TradingScheduler(
        start_time=config["trading_window"]["start"],
        end_time=config["trading_window"]["end"],
        timezone=config["timezone"],
    )

    tp_manager = DynamicTPManager(
        trigger_progress=config["tp_dynamic"]["trigger_progress"],
        step_fraction=config["tp_dynamic"]["step_fraction"],
    )

    return TrendFollowingStrategy(
        config=config,
        risk_manager=risk_manager,
        scheduler=scheduler,
        tp_manager=tp_manager,
    )


@pytest.fixture
def sample_data():
    """Create sample OHLCV data."""
    dates = pd.date_range(start="2024-01-01", periods=100, freq="5min")

    # Create trending data
    base_price = 1.1000
    trend = [base_price + (i * 0.0001) for i in range(100)]

    df = pd.DataFrame(
        {
            "timestamp": dates,
            "open": trend,
            "high": [p + 0.0005 for p in trend],
            "low": [p - 0.0005 for p in trend],
            "close": trend,
            "volume": [1000] * 100,
        }
    )

    return df


def test_signal_generation_long(strategy, sample_data):
    """Test long signal generation."""
    df = strategy.prepare_data(sample_data)

    # Find a bullish crossover
    for i in range(60, 70):
        signal = strategy.generate_signal(df, i, 10000.0)

        if signal.action == "long":
            assert signal.stop_loss is not None
            assert signal.take_profit is not None
            assert signal.size is not None
            assert signal.size > 0

            # Verify RR ratio is 3:1
            risk = signal.entry_price - signal.stop_loss
            reward = signal.take_profit - signal.entry_price

            rr_ratio = reward / risk
            assert abs(rr_ratio - 3.0) < 0.01, f"RR ratio should be 3.0, got {rr_ratio}"

            break


def test_signal_generation_short(strategy):
    """Test short signal generation."""
    # Create bearish data
    dates = pd.date_range(start="2024-01-01", periods=100, freq="5min")
    base_price = 1.1000
    trend = [base_price - (i * 0.0001) for i in range(100)]

    df = pd.DataFrame(
        {
            "timestamp": dates,
            "open": trend,
            "high": [p + 0.0005 for p in trend],
            "low": [p - 0.0005 for p in trend],
            "close": trend,
            "volume": [1000] * 100,
        }
    )

    df = strategy.prepare_data(df)

    # Find a bearish crossover
    for i in range(60, 70):
        signal = strategy.generate_signal(df, i, 10000.0)

        if signal.action == "short":
            assert signal.stop_loss is not None
            assert signal.take_profit is not None
            assert signal.size is not None

            # Verify RR ratio is 3:1
            risk = signal.stop_loss - signal.entry_price
            reward = signal.entry_price - signal.take_profit

            rr_ratio = reward / risk
            assert abs(rr_ratio - 3.0) < 0.01, f"RR ratio should be 3.0, got {rr_ratio}"

            break


def test_no_signal_when_position_exists(strategy, sample_data):
    """Test that no new signal is generated when position exists."""
    df = strategy.prepare_data(sample_data)

    # Simulate opened position
    strategy.on_position_opened("EURUSD", "long", 1.1000, 1.0980, 1.1060)

    signal = strategy.generate_signal(df, 60, 10000.0)
    assert signal.action == "none"
    assert "Position already open" in signal.reason


def test_position_sizing(strategy):
    """Test position sizing calculation."""
    # Test with known parameters
    account_balance = 10000.0
    entry_price = 1.1000
    stop_loss = 1.0985  # 15 pips

    size = strategy.risk_manager.calculate_position_size(
        account_balance, entry_price, stop_loss, "EURUSD"
    )

    # Risk per trade = 1% = $100
    # SL distance = 15 pips
    # Position size should be $100 / (15 pips * $10/pip) = 0.67 lots
    assert size > 0
    assert size < 1.0  # Should be less than 1 lot for this setup
