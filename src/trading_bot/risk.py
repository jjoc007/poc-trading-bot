"""Risk management and position sizing."""

import logging
from typing import Tuple

logger = logging.getLogger(__name__)


class RiskManager:
    """Manages position sizing and risk-reward calculations."""

    def __init__(
        self,
        risk_per_trade: float = 0.005,
        rr_target: float = 3.0,
        sl_atr_mult: float = 1.5,
    ):
        """
        Initialize risk manager.

        Args:
            risk_per_trade: Fraction of account to risk per trade (e.g., 0.005 = 0.5%)
            rr_target: Risk-reward ratio target (e.g., 3.0 for 3:1)
            sl_atr_mult: Multiplier for ATR-based stop-loss
        """
        self.risk_per_trade = risk_per_trade
        self.rr_target = rr_target
        self.sl_atr_mult = sl_atr_mult

    def calculate_position_size(
        self,
        account_balance: float,
        entry_price: float,
        stop_loss: float,
        symbol: str = "EURUSD",
    ) -> float:
        """
        Calculate position size based on risk parameters.

        Args:
            account_balance: Current account balance
            entry_price: Entry price
            stop_loss: Stop-loss price
            symbol: Trading symbol (for pip value calculation)

        Returns:
            Position size in lots
        """
        # Calculate risk amount in account currency
        risk_amount = account_balance * self.risk_per_trade

        # Calculate stop-loss distance in price
        sl_distance = abs(entry_price - stop_loss)

        if sl_distance == 0:
            logger.warning("Stop-loss distance is zero, cannot calculate position size")
            return 0.0

        # For Forex, assume standard lot = 100,000 units
        # 1 pip = 0.0001 for most pairs (0.01 for JPY pairs)
        pip_value = 0.0001 if "JPY" not in symbol else 0.01
        sl_distance_pips = sl_distance / pip_value

        # Calculate pip value per lot
        # For standard lot (100,000 units), 1 pip = $10 for USD-based pairs
        pip_value_per_lot = 10.0

        # Position size = Risk Amount / (SL Distance in Pips * Pip Value per Lot)
        position_size_lots = risk_amount / (sl_distance_pips * pip_value_per_lot)

        # Round to 2 decimal places (0.01 lot = micro lot)
        position_size_lots = round(position_size_lots, 2)

        logger.info(
            f"Position sizing: Balance={account_balance}, Risk={risk_amount}, "
            f"SL Distance={sl_distance_pips:.1f} pips, Size={position_size_lots} lots"
        )

        return position_size_lots

    def calculate_sl_tp(
        self,
        entry_price: float,
        side: str,
        atr_value: float,
    ) -> Tuple[float, float]:
        """
        Calculate stop-loss and take-profit levels.

        Args:
            entry_price: Entry price
            side: 'long' or 'short'
            atr_value: Current ATR value

        Returns:
            Tuple of (stop_loss, take_profit)
        """
        # Calculate SL based on ATR
        sl_distance = atr_value * self.sl_atr_mult

        if side.lower() == "long":
            stop_loss = entry_price - sl_distance
            take_profit = entry_price + (sl_distance * self.rr_target)
        else:  # short
            stop_loss = entry_price + sl_distance
            take_profit = entry_price - (sl_distance * self.rr_target)

        logger.info(
            f"{side.upper()} position: Entry={entry_price:.5f}, "
            f"SL={stop_loss:.5f}, TP={take_profit:.5f}, "
            f"RR={self.rr_target}:1"
        )

        return stop_loss, take_profit

    def calculate_sl_tp_fixed(
        self,
        entry_price: float,
        side: str,
        sl_pips: float,
        symbol: str = "EURUSD",
    ) -> Tuple[float, float]:
        """
        Calculate SL/TP with fixed pip distance.

        Args:
            entry_price: Entry price
            side: 'long' or 'short'
            sl_pips: Stop-loss distance in pips
            symbol: Trading symbol

        Returns:
            Tuple of (stop_loss, take_profit)
        """
        pip_value = 0.0001 if "JPY" not in symbol else 0.01
        sl_distance = sl_pips * pip_value

        if side.lower() == "long":
            stop_loss = entry_price - sl_distance
            take_profit = entry_price + (sl_distance * self.rr_target)
        else:  # short
            stop_loss = entry_price + sl_distance
            take_profit = entry_price - (sl_distance * self.rr_target)

        return stop_loss, take_profit

    def get_risk_reward_ratio(
        self, entry_price: float, stop_loss: float, take_profit: float
    ) -> float:
        """
        Calculate actual risk-reward ratio.

        Args:
            entry_price: Entry price
            stop_loss: Stop-loss price
            take_profit: Take-profit price

        Returns:
            Risk-reward ratio
        """
        risk = abs(entry_price - stop_loss)
        reward = abs(take_profit - entry_price)

        if risk == 0:
            return 0.0

        return reward / risk
