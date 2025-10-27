"""Dynamic take-profit manager with step-trailing logic."""

import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class TPState:
    """State of dynamic take-profit for a position."""

    entry_price: float
    initial_tp: float
    current_tp: float
    stop_loss: float
    side: str  # 'long' or 'short'
    trigger_progress: float  # e.g., 0.75 for 75%
    step_fraction: float  # e.g., 0.10 for 10%
    is_active: bool = False
    highest_favorable: Optional[float] = None


class DynamicTPManager:
    """
    Manages dynamic take-profit with step-trailing logic.

    Logic:
    1. When unrealized profit reaches trigger_progress (e.g., 75%) of initial TP target
    2. Activate step-trailing: move TP by step_fraction (e.g., 10%) toward target
       as price continues favorable
    """

    def __init__(self, trigger_progress: float = 0.75, step_fraction: float = 0.10):
        """
        Initialize TP manager.

        Args:
            trigger_progress: Progress threshold to activate (0.75 = 75%)
            step_fraction: Fraction to move TP per step (0.10 = 10%)
        """
        self.trigger_progress = trigger_progress
        self.step_fraction = step_fraction
        self.positions = {}  # symbol -> TPState

    def add_position(
        self,
        symbol: str,
        entry_price: float,
        initial_tp: float,
        stop_loss: float,
        side: str,
    ) -> None:
        """
        Add a new position to manage.

        Args:
            symbol: Trading symbol
            entry_price: Entry price
            initial_tp: Initial take-profit level
            stop_loss: Stop-loss level
            side: 'long' or 'short'
        """
        self.positions[symbol] = TPState(
            entry_price=entry_price,
            initial_tp=initial_tp,
            current_tp=initial_tp,
            stop_loss=stop_loss,
            side=side.lower(),
            trigger_progress=self.trigger_progress,
            step_fraction=self.step_fraction,
            is_active=False,
            highest_favorable=entry_price,
        )

        logger.info(
            f"Added {side} position for {symbol}: Entry={entry_price:.5f}, "
            f"TP={initial_tp:.5f}, SL={stop_loss:.5f}"
        )

    def update(self, symbol: str, current_price: float) -> Optional[float]:
        """
        Update position and check if TP should be modified.

        Args:
            symbol: Trading symbol
            current_price: Current market price

        Returns:
            New TP level if it should be modified, None otherwise
        """
        if symbol not in self.positions:
            return None

        state = self.positions[symbol]

        # Calculate current progress toward initial TP
        if state.side == "long":
            # For long: progress = (current - entry) / (initial_tp - entry)
            total_distance = state.initial_tp - state.entry_price
            current_profit = current_price - state.entry_price

            # Update highest favorable price
            if state.highest_favorable is None or current_price > state.highest_favorable:
                state.highest_favorable = current_price

        else:  # short
            # For short: progress = (entry - current) / (entry - initial_tp)
            total_distance = state.entry_price - state.initial_tp
            current_profit = state.entry_price - current_price

            # Update highest favorable price
            if state.highest_favorable is None or current_price < state.highest_favorable:
                state.highest_favorable = current_price

        if total_distance == 0:
            return None

        progress = current_profit / total_distance

        # Check if we should activate step-trailing
        if not state.is_active and progress >= state.trigger_progress:
            state.is_active = True
            logger.info(
                f"{symbol}: Dynamic TP activated at {progress*100:.1f}% progress "
                f"(threshold: {state.trigger_progress*100:.1f}%)"
            )

        # If active, check if we should move TP
        if state.is_active:
            new_tp = self._calculate_new_tp(state, current_price)

            if new_tp != state.current_tp:
                # Verify new TP is more favorable than current TP
                if state.side == "long" and new_tp > state.current_tp:
                    old_tp = state.current_tp
                    state.current_tp = new_tp
                    logger.info(
                        f"{symbol}: Moving TP from {old_tp:.5f} to {new_tp:.5f} "
                        f"(+{(new_tp - old_tp)*10000:.1f} pips)"
                    )
                    return new_tp
                elif state.side == "short" and new_tp < state.current_tp:
                    old_tp = state.current_tp
                    state.current_tp = new_tp
                    logger.info(
                        f"{symbol}: Moving TP from {old_tp:.5f} to {new_tp:.5f} "
                        f"(-{(old_tp - new_tp)*10000:.1f} pips)"
                    )
                    return new_tp

        return None

    def _calculate_new_tp(self, state: TPState, current_price: float) -> float:
        """
        Calculate new TP based on step-trailing logic.

        Args:
            state: Current TP state
            current_price: Current market price

        Returns:
            New TP level
        """
        if state.side == "long":
            # For long: move TP toward initial_tp by step_fraction of remaining distance
            remaining_distance = state.initial_tp - state.current_tp
            step = remaining_distance * state.step_fraction

            # Only move if price has advanced favorably
            if current_price > state.highest_favorable:
                new_tp = state.current_tp + step
                # Ensure we don't exceed initial TP
                return min(new_tp, state.initial_tp)
            else:
                return state.current_tp

        else:  # short
            # For short: move TP toward initial_tp by step_fraction of remaining distance
            remaining_distance = state.current_tp - state.initial_tp
            step = remaining_distance * state.step_fraction

            # Only move if price has advanced favorably
            if current_price < state.highest_favorable:
                new_tp = state.current_tp - step
                # Ensure we don't exceed initial TP
                return max(new_tp, state.initial_tp)
            else:
                return state.current_tp

    def remove_position(self, symbol: str) -> None:
        """Remove position from management."""
        if symbol in self.positions:
            del self.positions[symbol]
            logger.info(f"Removed {symbol} from TP manager")

    def get_current_tp(self, symbol: str) -> Optional[float]:
        """Get current TP level for symbol."""
        if symbol in self.positions:
            return self.positions[symbol].current_tp
        return None

    def is_active(self, symbol: str) -> bool:
        """Check if dynamic TP is active for symbol."""
        if symbol in self.positions:
            return self.positions[symbol].is_active
        return False
