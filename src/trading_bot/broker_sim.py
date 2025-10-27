"""Simulated broker for backtesting without MT5."""

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Optional

import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class SimPosition:
    """Simulated position."""

    ticket: int
    symbol: str
    side: str  # 'long' or 'short'
    volume: float
    entry_price: float
    entry_time: datetime
    sl: float
    tp: float
    commission: float = 0.0
    profit: float = 0.0


class BrokerSimulator:
    """Simulates broker for backtesting."""

    def __init__(
        self,
        initial_balance: float = 10000.0,
        spread_pips: float = 2.0,
        commission_per_lot: float = 7.0,
        slippage_pips: float = 0.5,
    ):
        """
        Initialize broker simulator.

        Args:
            initial_balance: Starting account balance
            spread_pips: Spread in pips
            commission_per_lot: Commission per lot traded
            slippage_pips: Slippage in pips
        """
        self.initial_balance = initial_balance
        self.balance = initial_balance
        self.equity = initial_balance
        self.spread_pips = spread_pips
        self.commission_per_lot = commission_per_lot
        self.slippage_pips = slippage_pips

        self.positions: Dict[str, SimPosition] = {}
        self.next_ticket = 1
        self.closed_trades = []

        self.connected = True

        logger.info(
            f"Broker simulator initialized: Balance={initial_balance}, "
            f"Spread={spread_pips} pips, Commission={commission_per_lot}/lot"
        )

    def connect(self, *args, **kwargs) -> bool:
        """Simulate connection (always succeeds)."""
        self.connected = True
        return True

    def disconnect(self) -> None:
        """Simulate disconnection."""
        self.connected = False

    def get_rates(
        self, symbol: str, timeframe: str, start: datetime, count: int
    ) -> pd.DataFrame:
        """Not implemented - use DataFeed instead."""
        raise NotImplementedError("Use DataFeed for historical data in backtesting")

    def place_order(
        self,
        symbol: str,
        side: str,
        volume: float,
        sl: float,
        tp: float,
        current_price: float,
        current_time: datetime,
        comment: str = "",
    ) -> Optional[int]:
        """
        Simulate placing an order.

        Args:
            symbol: Trading symbol
            side: 'long' or 'short'
            volume: Position size in lots
            sl: Stop-loss price
            tp: Take-profit price
            current_price: Current market price
            current_time: Current datetime
            comment: Order comment

        Returns:
            Ticket number
        """
        if symbol in self.positions:
            logger.warning(f"Position already exists for {symbol}")
            return None

        # Apply spread and slippage
        pip_value = 0.0001 if "JPY" not in symbol else 0.01
        spread = self.spread_pips * pip_value
        slippage = self.slippage_pips * pip_value

        if side.lower() == "long":
            entry_price = current_price + spread + slippage  # Buy at ask
        else:
            entry_price = current_price - slippage  # Sell at bid

        # Calculate commission
        commission = volume * self.commission_per_lot

        # Check if we have enough balance
        if commission > self.balance:
            logger.warning(f"Insufficient balance for commission: {commission}")
            return None

        # Create position
        ticket = self.next_ticket
        self.next_ticket += 1

        position = SimPosition(
            ticket=ticket,
            symbol=symbol,
            side=side.lower(),
            volume=volume,
            entry_price=entry_price,
            entry_time=current_time,
            sl=sl,
            tp=tp,
            commission=commission,
        )

        self.positions[symbol] = position
        self.balance -= commission

        logger.info(
            f"Simulated order: {side.upper()} {volume} {symbol} @ {entry_price:.5f}, "
            f"SL={sl:.5f}, TP={tp:.5f}, Commission={commission:.2f}, Ticket={ticket}"
        )

        return ticket

    def modify_order(
        self, symbol: str, new_sl: Optional[float], new_tp: Optional[float]
    ) -> bool:
        """
        Modify position's SL/TP.

        Args:
            symbol: Trading symbol
            new_sl: New stop-loss
            new_tp: New take-profit

        Returns:
            True if successful
        """
        if symbol not in self.positions:
            return False

        position = self.positions[symbol]

        if new_sl is not None:
            position.sl = new_sl
        if new_tp is not None:
            position.tp = new_tp

        logger.info(f"Modified position: {symbol}, SL={position.sl:.5f}, TP={position.tp:.5f}")
        return True

    def position_info(self, symbol: str) -> Optional[Dict]:
        """Get position information."""
        if symbol not in self.positions:
            return None

        pos = self.positions[symbol]
        return {
            "ticket": pos.ticket,
            "symbol": pos.symbol,
            "volume": pos.volume,
            "price_open": pos.entry_price,
            "sl": pos.sl,
            "tp": pos.tp,
            "price_current": pos.entry_price,  # Will be updated in check_positions
            "profit": pos.profit,
            "side": pos.side,
        }

    def close_position(
        self,
        symbol: str,
        current_price: float,
        current_time: datetime,
        reason: str = "Manual",
    ) -> bool:
        """
        Close a position.

        Args:
            symbol: Trading symbol
            current_price: Current market price
            current_time: Current datetime
            reason: Reason for closing

        Returns:
            True if successful
        """
        if symbol not in self.positions:
            return False

        position = self.positions[symbol]

        # Calculate profit
        pip_value = 0.0001 if "JPY" not in symbol else 0.01
        spread = self.spread_pips * pip_value

        if position.side == "long":
            # Close at bid (current_price - spread)
            exit_price = current_price - spread
            price_diff = exit_price - position.entry_price
        else:  # short
            # Close at ask (current_price + spread)
            exit_price = current_price + spread
            price_diff = position.entry_price - exit_price

        # Calculate P&L
        # For standard lot (100,000 units), 1 pip = $10 for USD-based pairs
        pips = price_diff / pip_value
        profit = pips * 10.0 * position.volume  # $10 per pip per lot

        # Subtract commission (already paid at entry, could add exit commission here)
        # For simplicity, commission was already deducted at entry
        net_profit = profit

        # Update balance
        self.balance += net_profit

        # Store closed trade
        self.closed_trades.append(
            {
                "ticket": position.ticket,
                "symbol": symbol,
                "side": position.side,
                "volume": position.volume,
                "entry_price": position.entry_price,
                "exit_price": exit_price,
                "entry_time": position.entry_time,
                "exit_time": current_time,
                "profit": net_profit,
                "commission": position.commission,
                "reason": reason,
            }
        )

        logger.info(
            f"Position closed: {symbol}, {reason}, "
            f"Entry={position.entry_price:.5f}, Exit={exit_price:.5f}, "
            f"Profit={net_profit:.2f}, Balance={self.balance:.2f}"
        )

        # Remove position
        del self.positions[symbol]

        return True

    def check_positions(self, symbol: str, current_bar: pd.Series) -> Optional[str]:
        """
        Check if position should be closed based on SL/TP.

        Args:
            symbol: Trading symbol
            current_bar: Current OHLC bar

        Returns:
            Reason if position closed, None otherwise
        """
        if symbol not in self.positions:
            return None

        position = self.positions[symbol]
        high = current_bar["high"]
        low = current_bar["low"]
        close = current_bar["close"]
        current_time = current_bar["timestamp"]

        # Check stop-loss and take-profit
        if position.side == "long":
            # Check SL (price went down)
            if low <= position.sl:
                self.close_position(symbol, position.sl, current_time, reason="Stop-Loss")
                return "Stop-Loss"

            # Check TP (price went up)
            if high >= position.tp:
                self.close_position(symbol, position.tp, current_time, reason="Take-Profit")
                return "Take-Profit"

            # Update unrealized profit
            pip_value = 0.0001 if "JPY" not in symbol else 0.01
            price_diff = close - position.entry_price
            pips = price_diff / pip_value
            position.profit = pips * 10.0 * position.volume

        else:  # short
            # Check SL (price went up)
            if high >= position.sl:
                self.close_position(symbol, position.sl, current_time, reason="Stop-Loss")
                return "Stop-Loss"

            # Check TP (price went down)
            if low <= position.tp:
                self.close_position(symbol, position.tp, current_time, reason="Take-Profit")
                return "Take-Profit"

            # Update unrealized profit
            pip_value = 0.0001 if "JPY" not in symbol else 0.01
            price_diff = position.entry_price - close
            pips = price_diff / pip_value
            position.profit = pips * 10.0 * position.volume

        # Update equity
        self.equity = self.balance + sum(pos.profit for pos in self.positions.values())

        return None

    def get_balance(self) -> float:
        """Get current balance."""
        return self.balance

    def get_equity(self) -> float:
        """Get current equity (balance + unrealized P&L)."""
        return self.equity

    def get_closed_trades(self) -> list:
        """Get list of closed trades."""
        return self.closed_trades.copy()

    def reset(self) -> None:
        """Reset simulator to initial state."""
        self.balance = self.initial_balance
        self.equity = self.initial_balance
        self.positions.clear()
        self.closed_trades.clear()
        self.next_ticket = 1
        logger.info("Broker simulator reset")
