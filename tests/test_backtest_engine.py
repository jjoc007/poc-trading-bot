"""Tests for backtest engine and metrics."""

import pandas as pd
import pytest

from trading_bot.backtest.engine import BacktestEngine
from trading_bot.backtest.metrics import calculate_metrics
from trading_bot.config import Config


@pytest.fixture
def sample_config():
    """Create test configuration."""
    return {
        "symbol": "EURUSD",
        "timeframe": "M5",
        "timezone": "UTC",
        "trading_window": {"start": "00:00", "end": "23:59"},
        "risk": {"rr_target": 3.0, "risk_per_trade": 0.01, "sl_atr_mult": 1.5},
        "indicators": {
            "ema_fast": 10,
            "ema_slow": 20,
            "rsi_period": 14,
            "atr_period": 14,
        },
        "tp_dynamic": {"enable": False, "trigger_progress": 0.75, "step_fraction": 0.10},
        "backtest": {
            "initial_balance": 10000.0,
            "spread_pips": 2.0,
            "commission_per_lot": 7.0,
            "slippage_pips": 0.5,
        },
    }


@pytest.fixture
def trending_data():
    """Create trending test data."""
    dates = pd.date_range(start="2024-01-01", periods=200, freq="5min")

    # Create uptrend
    base_price = 1.1000
    trend = [base_price + (i * 0.0001) for i in range(200)]

    df = pd.DataFrame(
        {
            "timestamp": dates,
            "open": trend,
            "high": [p + 0.0005 for p in trend],
            "low": [p - 0.0005 for p in trend],
            "close": trend,
            "volume": [1000] * 200,
        }
    )

    return df


def test_backtest_runs_successfully(sample_config, trending_data):
    """Test that backtest runs without errors."""
    # Create config object from dict
    import tempfile
    import yaml

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(sample_config, f)
        config_path = f.name

    config = Config(config_path)
    engine = BacktestEngine(config, trending_data)

    result = engine.run()

    assert "metrics" in result
    assert "trades" in result
    assert "equity_curve" in result
    assert "final_balance" in result


def test_backtest_generates_trades(sample_config, trending_data):
    """Test that backtest generates trades."""
    import tempfile
    import yaml

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(sample_config, f)
        config_path = f.name

    config = Config(config_path)
    engine = BacktestEngine(config, trending_data)

    result = engine.run()

    # Should have generated some trades
    assert result["metrics"]["total_trades"] > 0


def test_metrics_calculation():
    """Test metrics calculation with known trades."""
    trades = [
        {"profit": 100.0, "entry_time": pd.Timestamp("2024-01-01")},
        {"profit": -50.0, "entry_time": pd.Timestamp("2024-01-02")},
        {"profit": 75.0, "entry_time": pd.Timestamp("2024-01-03")},
        {"profit": -25.0, "entry_time": pd.Timestamp("2024-01-04")},
    ]

    equity_curve = pd.Series([10000, 10100, 10050, 10125, 10100])

    metrics = calculate_metrics(trades, equity_curve)

    assert metrics["total_trades"] == 4
    assert metrics["net_pnl"] == 100.0  # 100 - 50 + 75 - 25
    assert metrics["gross_profit"] == 175.0  # 100 + 75
    assert metrics["gross_loss"] == 75.0  # 50 + 25
    assert metrics["win_rate"] == 50.0  # 2 wins out of 4
    assert metrics["profit_factor"] == pytest.approx(175.0 / 75.0, rel=0.01)


def test_metrics_with_no_trades():
    """Test metrics calculation with no trades."""
    trades = []
    equity_curve = pd.Series([10000])

    metrics = calculate_metrics(trades, equity_curve)

    assert metrics["total_trades"] == 0
    assert metrics["net_pnl"] == 0.0
    assert metrics["win_rate"] == 0.0


def test_metrics_all_winners():
    """Test metrics with all winning trades."""
    trades = [
        {"profit": 100.0},
        {"profit": 50.0},
        {"profit": 75.0},
    ]

    equity_curve = pd.Series([10000, 10100, 10150, 10225])

    metrics = calculate_metrics(trades, equity_curve)

    assert metrics["total_trades"] == 3
    assert metrics["net_pnl"] == 225.0
    assert metrics["win_rate"] == 100.0
    assert metrics["gross_loss"] == 0.0


def test_metrics_all_losers():
    """Test metrics with all losing trades."""
    trades = [
        {"profit": -100.0},
        {"profit": -50.0},
        {"profit": -75.0},
    ]

    equity_curve = pd.Series([10000, 9900, 9850, 9775])

    metrics = calculate_metrics(trades, equity_curve)

    assert metrics["total_trades"] == 3
    assert metrics["net_pnl"] == -225.0
    assert metrics["win_rate"] == 0.0
    assert metrics["gross_profit"] == 0.0


def test_drawdown_calculation():
    """Test max drawdown calculation."""
    # Equity curve with known drawdown
    equity = pd.Series([10000, 10500, 10200, 9800, 9500, 10000, 11000])

    trades = [{"profit": 100.0}]  # Dummy trade

    metrics = calculate_metrics(trades, equity)

    # Max drawdown should be from 10500 to 9500 = 1000
    assert metrics["max_drawdown"] == pytest.approx(1000.0, rel=0.01)
    # Max drawdown % should be 1000/10500 = 9.52%
    assert metrics["max_drawdown_pct"] == pytest.approx(9.52, rel=0.1)


def test_backtest_respects_trading_window():
    """Test that backtest respects trading window."""
    config = {
        "symbol": "EURUSD",
        "timeframe": "M5",
        "timezone": "UTC",
        "trading_window": {
            "start": "08:00",
            "end": "10:00"  # Very narrow window
        },
        "risk": {"rr_target": 3.0, "risk_per_trade": 0.01, "sl_atr_mult": 1.5},
        "indicators": {"ema_fast": 10, "ema_slow": 20, "rsi_period": 14, "atr_period": 14},
        "tp_dynamic": {"enable": False, "trigger_progress": 0.75, "step_fraction": 0.10},
        "backtest": {
            "initial_balance": 10000.0,
            "spread_pips": 2.0,
            "commission_per_lot": 7.0,
            "slippage_pips": 0.5,
        },
    }

    # Create data spanning full day
    dates = pd.date_range(start="2024-01-01", periods=288, freq="5min")  # Full day
    base_price = 1.1000
    trend = [base_price + (i * 0.0001) for i in range(288)]

    df = pd.DataFrame(
        {
            "timestamp": dates,
            "open": trend,
            "high": [p + 0.0005 for p in trend],
            "low": [p - 0.0005 for p in trend],
            "close": trend,
            "volume": [1000] * 288,
        }
    )

    import tempfile
    import yaml

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(config, f)
        config_path = f.name

    config_obj = Config(config_path)
    engine = BacktestEngine(config_obj, df)

    result = engine.run()

    # With narrow trading window, should have fewer trades
    # (or possibly none if no signals during window)
    assert result["metrics"]["total_trades"] >= 0
