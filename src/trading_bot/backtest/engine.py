"""Backtest engine with realistic simulation."""

import logging
from typing import Dict, Optional

import pandas as pd

from ..broker_sim import BrokerSimulator
from ..config import Config
from ..risk import RiskManager
from ..scheduler import TradingScheduler
from ..strategy import TrendFollowingStrategy
from ..tp_manager import DynamicTPManager
from .metrics import calculate_metrics

logger = logging.getLogger(__name__)


class BacktestEngine:
    """
    Backtesting engine that simulates trading with realistic fills.

    Handles:
    - Position management
    - SL/TP execution
    - Dynamic TP updates
    - Commission and slippage
    - Equity curve tracking
    """

    def __init__(
        self,
        config: Config,
        data: pd.DataFrame,
        use_news: bool = False,
    ):
        """
        Initialize backtest engine.

        Args:
            config: Configuration object
            data: OHLCV dataframe
            use_news: Whether to use news integration (not implemented in backtest)
        """
        self.config = config
        self.data = data.copy()
        self.use_news = use_news

        # Initialize components
        self.broker = BrokerSimulator(
            initial_balance=config.get("backtest.initial_balance", 10000.0),
            spread_pips=config.get("backtest.spread_pips", 2.0),
            commission_per_lot=config.get("backtest.commission_per_lot", 7.0),
            slippage_pips=config.get("backtest.slippage_pips", 0.5),
        )

        self.risk_manager = RiskManager(
            risk_per_trade=config.get("risk.risk_per_trade", 0.005),
            rr_target=config.get("risk.rr_target", 3.0),
            sl_atr_mult=config.get("risk.sl_atr_mult", 1.5),
        )

        self.scheduler = TradingScheduler(
            start_time=config.get("trading_window.start", "08:00"),
            end_time=config.get("trading_window.end", "16:00"),
            timezone=config.get("timezone", "UTC"),
        )

        self.tp_manager = DynamicTPManager(
            trigger_progress=config.get("tp_dynamic.trigger_progress", 0.75),
            step_fraction=config.get("tp_dynamic.step_fraction", 0.10),
        )

        self.strategy = TrendFollowingStrategy(
            config=config.to_dict(),
            risk_manager=self.risk_manager,
            scheduler=self.scheduler,
            tp_manager=self.tp_manager,
            use_rsi_filter=False,
        )

        self.symbol = config.get("symbol", "EURUSD")
        self.equity_curve = []
        self.equity_timestamps = []

    def run(self) -> Dict:
        """
        Run backtest.

        Returns:
            Dictionary with results
        """
        logger.info(f"Starting backtest with {len(self.data)} bars")

        # Prepare data with indicators
        self.data = self.strategy.prepare_data(self.data)

        # Skip initial bars for indicator warmup
        warmup_bars = max(
            self.config.get("indicators.ema_slow", 50),
            self.config.get("indicators.rsi_period", 14),
            self.config.get("indicators.atr_period", 14),
        )

        for i in range(warmup_bars, len(self.data)):
            current_bar = self.data.iloc[i]

            # Check existing positions for SL/TP
            if self.broker.positions:
                close_reason = self.broker.check_positions(self.symbol, current_bar)

                if close_reason:
                    self.strategy.on_position_closed(self.symbol, close_reason)

            # Update dynamic TP if position open and TP dynamic enabled
            if (
                self.broker.positions
                and self.config.get("tp_dynamic.enable", True)
            ):
                self.strategy.update_dynamic_tp(
                    self.symbol, current_bar["close"], self.broker
                )

            # Generate signal
            signal = self.strategy.generate_signal(
                self.data, i, self.broker.get_balance(), news_score=None
            )

            # Execute signal
            if signal.action in ["long", "short"]:
                ticket = self.broker.place_order(
                    symbol=self.symbol,
                    side=signal.action,
                    volume=signal.size,
                    sl=signal.stop_loss,
                    tp=signal.take_profit,
                    current_price=signal.entry_price,
                    current_time=current_bar["timestamp"],
                )

                if ticket:
                    self.strategy.on_position_opened(
                        self.symbol,
                        signal.action,
                        signal.entry_price,
                        signal.stop_loss,
                        signal.take_profit,
                    )

            # Record equity
            self.equity_curve.append(self.broker.get_equity())
            self.equity_timestamps.append(current_bar["timestamp"])

        # Close any remaining positions at the end
        if self.broker.positions:
            final_bar = self.data.iloc[-1]
            self.broker.close_position(
                self.symbol, final_bar["close"], final_bar["timestamp"], reason="End of backtest"
            )
            self.strategy.on_position_closed(self.symbol, "End of backtest")

        # Calculate metrics
        trades = self.broker.get_closed_trades()
        equity_series = pd.Series(self.equity_curve, index=self.equity_timestamps)
        metrics = calculate_metrics(trades, equity_series)

        logger.info(f"Backtest complete: {metrics['total_trades']} trades, "
                   f"Net P&L: ${metrics['net_pnl']:.2f}")

        return {
            "metrics": metrics,
            "trades": trades,
            "equity_curve": equity_series,
            "final_balance": self.broker.get_balance(),
        }

    def reset(self) -> None:
        """Reset engine to initial state."""
        self.broker.reset()
        self.tp_manager = DynamicTPManager(
            trigger_progress=self.config.get("tp_dynamic.trigger_progress", 0.75),
            step_fraction=self.config.get("tp_dynamic.step_fraction", 0.10),
        )
        self.strategy = TrendFollowingStrategy(
            config=self.config.to_dict(),
            risk_manager=self.risk_manager,
            scheduler=self.scheduler,
            tp_manager=self.tp_manager,
            use_rsi_filter=False,
        )
        self.equity_curve = []
        self.equity_timestamps = []
