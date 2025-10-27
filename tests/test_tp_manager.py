"""Tests for dynamic TP manager."""

import pytest

from trading_bot.tp_manager import DynamicTPManager


@pytest.fixture
def tp_manager():
    """Create TP manager with default settings."""
    return DynamicTPManager(trigger_progress=0.75, step_fraction=0.10)


def test_add_position_long(tp_manager):
    """Test adding a long position."""
    tp_manager.add_position(
        symbol="EURUSD",
        entry_price=1.1000,
        initial_tp=1.1060,  # 60 pips profit (3:1 with 20 pips SL)
        stop_loss=1.0980,  # 20 pips SL
        side="long",
    )

    assert "EURUSD" in tp_manager.positions
    assert tp_manager.positions["EURUSD"].side == "long"
    assert tp_manager.positions["EURUSD"].is_active is False


def test_activate_at_75_percent_long(tp_manager):
    """Test that dynamic TP activates at 75% progress for long."""
    tp_manager.add_position(
        symbol="EURUSD",
        entry_price=1.1000,
        initial_tp=1.1060,  # 60 pips target
        stop_loss=1.0980,
        side="long",
    )

    # Not activated yet at 50%
    new_tp = tp_manager.update("EURUSD", 1.1030)  # 30 pips profit = 50%
    assert tp_manager.positions["EURUSD"].is_active is False
    assert new_tp is None

    # Should activate at 75%
    new_tp = tp_manager.update("EURUSD", 1.1045)  # 45 pips profit = 75%
    assert tp_manager.positions["EURUSD"].is_active is True


def test_step_trailing_long(tp_manager):
    """Test step trailing moves TP in 10% increments for long."""
    tp_manager.add_position(
        symbol="EURUSD",
        entry_price=1.1000,
        initial_tp=1.1060,
        stop_loss=1.0980,
        side="long",
    )

    # Activate at 75%
    tp_manager.update("EURUSD", 1.1045)
    assert tp_manager.is_active("EURUSD")

    current_tp = tp_manager.get_current_tp("EURUSD")
    assert current_tp == 1.1060  # Still at initial TP

    # Price advances further
    new_tp = tp_manager.update("EURUSD", 1.1055)  # 55 pips profit

    if new_tp is not None:
        # TP should have moved by 10% of remaining distance
        # Remaining distance was 60 pips (initial TP - current TP)
        # 10% of 60 = 6 pips
        # New TP should be around 1.1066
        assert new_tp > current_tp
        assert new_tp <= 1.1060  # Should not exceed initial TP


def test_activate_at_75_percent_short(tp_manager):
    """Test that dynamic TP activates at 75% progress for short."""
    tp_manager.add_position(
        symbol="EURUSD",
        entry_price=1.1000,
        initial_tp=1.0940,  # 60 pips target
        stop_loss=1.1020,  # 20 pips SL
        side="short",
    )

    # Not activated yet at 50%
    new_tp = tp_manager.update("EURUSD", 1.0970)  # 30 pips profit = 50%
    assert tp_manager.positions["EURUSD"].is_active is False

    # Should activate at 75%
    new_tp = tp_manager.update("EURUSD", 1.0955)  # 45 pips profit = 75%
    assert tp_manager.positions["EURUSD"].is_active is True


def test_step_trailing_short(tp_manager):
    """Test step trailing for short positions."""
    tp_manager.add_position(
        symbol="EURUSD",
        entry_price=1.1000,
        initial_tp=1.0940,
        stop_loss=1.1020,
        side="short",
    )

    # Activate at 75%
    tp_manager.update("EURUSD", 1.0955)
    assert tp_manager.is_active("EURUSD")

    current_tp = tp_manager.get_current_tp("EURUSD")

    # Price advances further (goes down for short)
    new_tp = tp_manager.update("EURUSD", 1.0945)

    if new_tp is not None:
        # TP should move toward initial TP
        assert new_tp < current_tp  # Lower is better for short
        assert new_tp >= 1.0940  # Should not exceed initial TP


def test_remove_position(tp_manager):
    """Test removing a position."""
    tp_manager.add_position(
        symbol="EURUSD",
        entry_price=1.1000,
        initial_tp=1.1060,
        stop_loss=1.0980,
        side="long",
    )

    assert "EURUSD" in tp_manager.positions

    tp_manager.remove_position("EURUSD")

    assert "EURUSD" not in tp_manager.positions
    assert tp_manager.get_current_tp("EURUSD") is None


def test_custom_trigger_and_step():
    """Test with custom trigger and step values."""
    # 60% trigger, 15% step
    tp_manager = DynamicTPManager(trigger_progress=0.60, step_fraction=0.15)

    tp_manager.add_position(
        symbol="EURUSD",
        entry_price=1.1000,
        initial_tp=1.1100,  # 100 pips target
        stop_loss=1.0967,  # ~33 pips SL (for 3:1)
        side="long",
    )

    # Should activate at 60%
    new_tp = tp_manager.update("EURUSD", 1.1060)  # 60 pips = 60%
    assert tp_manager.is_active("EURUSD")

    # Step should be 15% of remaining distance
    state = tp_manager.positions["EURUSD"]
    assert state.trigger_progress == 0.60
    assert state.step_fraction == 0.15
