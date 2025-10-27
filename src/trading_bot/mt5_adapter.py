"""MetaTrader 5 adapter with connection and order management."""

import logging
import time
from datetime import datetime
from typing import Dict, Optional

import MetaTrader5 as mt5
import pandas as pd

logger = logging.getLogger(__name__)


class MT5Adapter:
    """Adapter for MetaTrader 5 operations."""

    TIMEFRAME_MAP = {
        "M1": mt5.TIMEFRAME_M1,
        "M5": mt5.TIMEFRAME_M5,
        "M15": mt5.TIMEFRAME_M15,
        "M30": mt5.TIMEFRAME_M30,
        "H1": mt5.TIMEFRAME_H1,
        "H4": mt5.TIMEFRAME_H4,
        "D1": mt5.TIMEFRAME_D1,
    }

    def __init__(self):
        self.connected = False
        self.account_info = None

    def connect(
        self,
        login: int,
        password: str,
        server: str,
        path: str = "",
        max_retries: int = 3,
    ) -> bool:
        """
        Connect to MT5 terminal with retry logic.

        Args:
            login: Account login
            password: Account password
            server: Broker server
            path: Path to terminal64.exe (optional)
            max_retries: Maximum connection attempts

        Returns:
            True if connected successfully
        """
        for attempt in range(max_retries):
            try:
                # Initialize MT5
                if path:
                    if not mt5.initialize(path=path):
                        logger.error(f"MT5 initialize failed: {mt5.last_error()}")
                        time.sleep(2 ** attempt)  # Exponential backoff
                        continue
                else:
                    if not mt5.initialize():
                        logger.error(f"MT5 initialize failed: {mt5.last_error()}")
                        time.sleep(2 ** attempt)
                        continue

                # Login
                if not mt5.login(login=login, password=password, server=server):
                    logger.error(f"MT5 login failed: {mt5.last_error()}")
                    time.sleep(2 ** attempt)
                    continue

                # Get account info
                self.account_info = mt5.account_info()
                if self.account_info is None:
                    logger.error("Failed to get account info")
                    time.sleep(2 ** attempt)
                    continue

                self.connected = True
                logger.info(
                    f"Connected to MT5: {self.account_info.server}, "
                    f"Account: {self.account_info.login}, "
                    f"Balance: {self.account_info.balance}"
                )
                return True

            except Exception as e:
                logger.error(f"MT5 connection error (attempt {attempt + 1}): {e}")
                time.sleep(2 ** attempt)

        logger.error("Failed to connect to MT5 after all retries")
        return False

    def disconnect(self) -> None:
        """Disconnect from MT5."""
        mt5.shutdown()
        self.connected = False
        logger.info("Disconnected from MT5")

    def get_rates(
        self, symbol: str, timeframe: str, start: datetime, count: int
    ) -> pd.DataFrame:
        """
        Get OHLCV rates from MT5.

        Args:
            symbol: Trading symbol
            timeframe: Timeframe string (M1, M5, etc.)
            start: Start datetime
            count: Number of bars

        Returns:
            DataFrame with OHLCV data
        """
        if not self.connected:
            raise RuntimeError("Not connected to MT5")

        tf = self.TIMEFRAME_MAP.get(timeframe, mt5.TIMEFRAME_M5)

        rates = mt5.copy_rates_from(symbol, tf, start, count)

        if rates is None or len(rates) == 0:
            logger.error(f"Failed to get rates: {mt5.last_error()}")
            return pd.DataFrame()

        df = pd.DataFrame(rates)
        df["timestamp"] = pd.to_datetime(df["time"], unit="s")
        df = df[["timestamp", "open", "high", "low", "close", "tick_volume"]]
        df.rename(columns={"tick_volume": "volume"}, inplace=True)

        return df

    def place_order(
        self,
        symbol: str,
        side: str,
        volume: float,
        sl: float,
        tp: float,
        comment: str = "",
    ) -> Optional[int]:
        """
        Place a market order.

        Args:
            symbol: Trading symbol
            side: 'long' or 'short'
            volume: Position size in lots
            sl: Stop-loss price
            tp: Take-profit price
            comment: Order comment

        Returns:
            Order ticket number if successful, None otherwise
        """
        if not self.connected:
            raise RuntimeError("Not connected to MT5")

        # Prepare order request
        order_type = mt5.ORDER_TYPE_BUY if side.lower() == "long" else mt5.ORDER_TYPE_SELL

        # Get current price
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            logger.error(f"Failed to get tick for {symbol}")
            return None

        price = tick.ask if side.lower() == "long" else tick.bid

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": volume,
            "type": order_type,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": 10,
            "magic": 234000,
            "comment": comment,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        # Send order
        result = mt5.order_send(request)

        if result is None:
            logger.error(f"Order send failed: {mt5.last_error()}")
            return None

        if result.retcode != mt5.TRADE_RETCODE_DONE:
            logger.error(f"Order failed: retcode={result.retcode}, {result.comment}")
            return None

        logger.info(
            f"Order placed: {side.upper()} {volume} {symbol} @ {price:.5f}, "
            f"SL={sl:.5f}, TP={tp:.5f}, Ticket={result.order}"
        )

        return result.order

    def modify_order(self, symbol: str, new_sl: Optional[float], new_tp: Optional[float]) -> bool:
        """
        Modify existing position's SL/TP.

        Args:
            symbol: Trading symbol
            new_sl: New stop-loss (None to keep current)
            new_tp: New take-profit (None to keep current)

        Returns:
            True if successful
        """
        if not self.connected:
            raise RuntimeError("Not connected to MT5")

        # Get current position
        positions = mt5.positions_get(symbol=symbol)
        if positions is None or len(positions) == 0:
            logger.warning(f"No position found for {symbol}")
            return False

        position = positions[0]

        # Use current values if not specified
        sl = new_sl if new_sl is not None else position.sl
        tp = new_tp if new_tp is not None else position.tp

        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "symbol": symbol,
            "sl": sl,
            "tp": tp,
            "position": position.ticket,
        }

        result = mt5.order_send(request)

        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            logger.error(f"Modify failed: {mt5.last_error()}")
            return False

        logger.info(f"Position modified: {symbol}, SL={sl:.5f}, TP={tp:.5f}")
        return True

    def position_info(self, symbol: str) -> Optional[Dict]:
        """
        Get current position info.

        Args:
            symbol: Trading symbol

        Returns:
            Position dict or None
        """
        if not self.connected:
            raise RuntimeError("Not connected to MT5")

        positions = mt5.positions_get(symbol=symbol)
        if positions is None or len(positions) == 0:
            return None

        pos = positions[0]
        return {
            "ticket": pos.ticket,
            "symbol": pos.symbol,
            "volume": pos.volume,
            "price_open": pos.price_open,
            "sl": pos.sl,
            "tp": pos.tp,
            "price_current": pos.price_current,
            "profit": pos.profit,
            "side": "long" if pos.type == mt5.ORDER_TYPE_BUY else "short",
        }

    def close_position(self, symbol: str) -> bool:
        """
        Close position for symbol.

        Args:
            symbol: Trading symbol

        Returns:
            True if successful
        """
        if not self.connected:
            raise RuntimeError("Not connected to MT5")

        positions = mt5.positions_get(symbol=symbol)
        if positions is None or len(positions) == 0:
            logger.warning(f"No position to close for {symbol}")
            return False

        position = positions[0]

        # Determine close order type
        order_type = (
            mt5.ORDER_TYPE_SELL if position.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
        )

        # Get current price
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            logger.error(f"Failed to get tick for {symbol}")
            return False

        price = tick.bid if position.type == mt5.ORDER_TYPE_BUY else tick.ask

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": position.volume,
            "type": order_type,
            "position": position.ticket,
            "price": price,
            "deviation": 10,
            "magic": 234000,
            "comment": "Close position",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        result = mt5.order_send(request)

        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            logger.error(f"Close failed: {mt5.last_error()}")
            return False

        logger.info(f"Position closed: {symbol}, Profit={position.profit:.2f}")
        return True

    def get_balance(self) -> float:
        """Get current account balance."""
        if not self.connected:
            raise RuntimeError("Not connected to MT5")

        account_info = mt5.account_info()
        if account_info is None:
            return 0.0

        return account_info.balance
