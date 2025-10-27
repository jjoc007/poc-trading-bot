"""Trend-following strategy with dynamic TP."""

import logging
from dataclasses import dataclass
from typing import Optional

import pandas as pd

from .indicators import add_indicators, get_trend
from .risk import RiskManager
from .scheduler import TradingScheduler
from .tp_manager import DynamicTPManager

logger = logging.getLogger(__name__)


@dataclass
class Signal:
    """Trading signal."""

    action: str  # 'long', 'short', 'close', or 'none'
    entry_price: float
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    size: Optional[float] = None
    reason: str = ""


class TrendFollowingStrategy:
    """
    Trend-following strategy based on EMA crossover with RSI filter.

    Entry rules:
    - Long: EMA_fast > EMA_slow AND (optionally) RSI > 50
    - Short: EMA_fast < EMA_slow AND (optionally) RSI < 50

    Exit rules:
    - SL: ATR-based stop-loss
    - TP: Dynamic TP with 3:1 RR, activates step-trailing at 75% progress
    """

    def __init__(
        self,
        config: dict,
        risk_manager: RiskManager,
        scheduler: TradingScheduler,
        tp_manager: DynamicTPManager,
        use_rsi_filter: bool = False,
    ):
        """
        Initialize strategy.

        Args:
            config: Configuration dictionary
            risk_manager: Risk manager instance
            scheduler: Trading scheduler instance
            tp_manager: Dynamic TP manager instance
            use_rsi_filter: Whether to use RSI filter
        """
        self.config = config
        self.risk_manager = risk_manager
        self.scheduler = scheduler
        self.tp_manager = tp_manager
        self.use_rsi_filter = use_rsi_filter

        # Extract parameters
        self.ema_fast = config.get("indicators", {}).get("ema_fast", 20)
        self.ema_slow = config.get("indicators", {}).get("ema_slow", 50)
        self.rsi_period = config.get("indicators", {}).get("rsi_period", 14)
        self.rsi_overbought = config.get("indicators", {}).get("rsi_overbought", 70)
        self.rsi_oversold = config.get("indicators", {}).get("rsi_oversold", 30)
        self.atr_period = config.get("indicators", {}).get("atr_period", 14)

        self.current_position = None

        logger.info(
            f"Strategy initialized: EMA({self.ema_fast}/{self.ema_slow}), "
            f"RSI({self.rsi_period}), RSI Filter={use_rsi_filter}"
        )

    def prepare_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Add indicators to dataframe.

        Args:
            df: OHLCV dataframe

        Returns:
            DataFrame with indicators
        """
        return add_indicators(
            df,
            ema_fast=self.ema_fast,
            ema_slow=self.ema_slow,
            rsi_period=self.rsi_period,
            atr_period=self.atr_period,
        )

    def generate_signal(
        self,
        df: pd.DataFrame,
        current_index: int,
        account_balance: float,
        news_score: Optional[float] = None,
    ) -> Signal:
        """
        Generate trading signal based on current market data.

        Args:
            df: OHLCV dataframe with indicators
            current_index: Current bar index
            account_balance: Current account balance
            news_score: News sentiment score (-1 to 1)

        Returns:
            Signal object
        """
        if current_index < 1:
            return Signal(action="none", entry_price=0.0, reason="Insufficient data")

        current = df.iloc[current_index]
        previous = df.iloc[current_index - 1]

        # Check if we have valid indicator values
        if pd.isna(current["ema_fast"]) or pd.isna(current["ema_slow"]):
            return Signal(action="none", entry_price=0.0, reason="Indicators not ready")

        # Check trading hours
        if not self.scheduler.can_open_position(current["timestamp"]):
            return Signal(action="none", entry_price=0.0, reason="Outside trading hours")

        # Check news score if available
        if news_score is not None:
            min_score = self.config.get("news", {}).get("min_score_to_trade", 0.1)
            if abs(news_score) < min_score:
                return Signal(
                    action="none",
                    entry_price=0.0,
                    reason=f"News score too low: {news_score:.2f}",
                )

        # Don't open new position if one exists
        if self.current_position is not None:
            return Signal(action="none", entry_price=0.0, reason="Position already open")

        # Get current values
        ema_fast_curr = current["ema_fast"]
        ema_slow_curr = current["ema_slow"]
        rsi_curr = current["rsi"]
        atr_curr = current["atr"]

        ema_fast_prev = previous["ema_fast"]
        ema_slow_prev = previous["ema_slow"]

        trend = get_trend(ema_fast_curr, ema_slow_curr)
        prev_trend = get_trend(ema_fast_prev, ema_slow_prev)

        entry_price = current["close"]

        # Long signal: EMA crossover to bullish
        if trend == "bullish" and prev_trend != "bullish":
            # Optional RSI filter
            if self.use_rsi_filter and rsi_curr < 50:
                return Signal(
                    action="none", entry_price=0.0, reason="RSI filter: below 50 for long"
                )

            # Calculate SL/TP
            sl, tp = self.risk_manager.calculate_sl_tp(entry_price, "long", atr_curr)

            # Calculate position size
            size = self.risk_manager.calculate_position_size(
                account_balance, entry_price, sl, self.config.get("symbol", "EURUSD")
            )

            if size <= 0:
                return Signal(action="none", entry_price=0.0, reason="Invalid position size")

            logger.info(
                f"LONG signal: EMA crossover, RSI={rsi_curr:.1f}, "
                f"Entry={entry_price:.5f}, SL={sl:.5f}, TP={tp:.5f}"
            )

            return Signal(
                action="long",
                entry_price=entry_price,
                stop_loss=sl,
                take_profit=tp,
                size=size,
                reason="EMA bullish crossover",
            )

        # Short signal: EMA crossover to bearish
        elif trend == "bearish" and prev_trend != "bearish":
            # Optional RSI filter
            if self.use_rsi_filter and rsi_curr > 50:
                return Signal(
                    action="none", entry_price=0.0, reason="RSI filter: above 50 for short"
                )

            # Calculate SL/TP
            sl, tp = self.risk_manager.calculate_sl_tp(entry_price, "short", atr_curr)

            # Calculate position size
            size = self.risk_manager.calculate_position_size(
                account_balance, entry_price, sl, self.config.get("symbol", "EURUSD")
            )

            if size <= 0:
                return Signal(action="none", entry_price=0.0, reason="Invalid position size")

            logger.info(
                f"SHORT signal: EMA crossover, RSI={rsi_curr:.1f}, "
                f"Entry={entry_price:.5f}, SL={sl:.5f}, TP={tp:.5f}"
            )

            return Signal(
                action="short",
                entry_price=entry_price,
                stop_loss=sl,
                take_profit=tp,
                size=size,
                reason="EMA bearish crossover",
            )

        return Signal(action="none", entry_price=0.0, reason="No signal")

    def on_position_opened(
        self, symbol: str, side: str, entry_price: float, sl: float, tp: float
    ) -> None:
        """
        Callback when position is opened.

        Args:
            symbol: Trading symbol
            side: 'long' or 'short'
            entry_price: Entry price
            sl: Stop-loss price
            tp: Take-profit price
        """
        self.current_position = {
            "symbol": symbol,
            "side": side,
            "entry_price": entry_price,
            "sl": sl,
            "tp": tp,
        }

        # Add to TP manager
        self.tp_manager.add_position(symbol, entry_price, tp, sl, side)

        logger.info(f"Position opened: {side.upper()} {symbol} @ {entry_price:.5f}")

    def on_position_closed(self, symbol: str, reason: str = "") -> None:
        """
        Callback when position is closed.

        Args:
            symbol: Trading symbol
            reason: Reason for closing
        """
        if self.current_position and self.current_position["symbol"] == symbol:
            logger.info(f"Position closed: {symbol}, Reason: {reason}")
            self.current_position = None

        # Remove from TP manager
        self.tp_manager.remove_position(symbol)

    def update_dynamic_tp(self, symbol: str, current_price: float, broker) -> None:
        """
        Update dynamic TP if needed.

        Args:
            symbol: Trading symbol
            current_price: Current market price
            broker: Broker adapter (MT5 or Simulator)
        """
        new_tp = self.tp_manager.update(symbol, current_price)

        if new_tp is not None:
            # Modify order with new TP
            success = broker.modify_order(symbol, new_sl=None, new_tp=new_tp)

            if success:
                logger.info(f"TP updated for {symbol}: {new_tp:.5f}")
            else:
                logger.warning(f"Failed to update TP for {symbol}")

    def has_position(self) -> bool:
        """Check if strategy has an open position."""
        return self.current_position is not None
