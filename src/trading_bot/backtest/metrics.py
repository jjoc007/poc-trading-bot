"""Performance metrics calculation for backtesting."""

import logging
from typing import Dict, List

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def calculate_metrics(trades: List[Dict], equity_curve: pd.Series, risk_free_rate: float = 0.02) -> Dict:
    """
    Calculate comprehensive performance metrics.

    Args:
        trades: List of trade dictionaries
        equity_curve: Series of equity values over time
        risk_free_rate: Annual risk-free rate (default 2%)

    Returns:
        Dictionary of metrics
    """
    if not trades:
        return {
            "total_trades": 0,
            "net_pnl": 0.0,
            "gross_profit": 0.0,
            "gross_loss": 0.0,
            "profit_factor": 0.0,
            "win_rate": 0.0,
            "avg_win": 0.0,
            "avg_loss": 0.0,
            "avg_trade": 0.0,
            "max_drawdown": 0.0,
            "max_drawdown_pct": 0.0,
            "sharpe_ratio": 0.0,
            "calmar_ratio": 0.0,
            "cagr": 0.0,
            "expectancy": 0.0,
        }

    # Extract profits
    profits = [t["profit"] for t in trades]

    # Basic stats
    total_trades = len(trades)
    net_pnl = sum(profits)

    winning_trades = [p for p in profits if p > 0]
    losing_trades = [p for p in profits if p < 0]

    gross_profit = sum(winning_trades) if winning_trades else 0.0
    gross_loss = abs(sum(losing_trades)) if losing_trades else 0.0

    win_rate = len(winning_trades) / total_trades if total_trades > 0 else 0.0
    avg_win = gross_profit / len(winning_trades) if winning_trades else 0.0
    avg_loss = gross_loss / len(losing_trades) if losing_trades else 0.0
    avg_trade = net_pnl / total_trades if total_trades > 0 else 0.0

    # Profit factor
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0.0

    # Expectancy
    expectancy = (win_rate * avg_win) - ((1 - win_rate) * avg_loss)

    # Drawdown calculations
    if len(equity_curve) > 0:
        running_max = equity_curve.expanding().max()
        drawdown = equity_curve - running_max
        max_drawdown = abs(drawdown.min())
        max_drawdown_pct = (max_drawdown / running_max[drawdown.idxmin()]) * 100 if max_drawdown > 0 else 0.0
    else:
        max_drawdown = 0.0
        max_drawdown_pct = 0.0

    # Returns for Sharpe/Calmar
    if len(equity_curve) > 1:
        returns = equity_curve.pct_change().dropna()

        # Sharpe ratio (annualized)
        if len(returns) > 0 and returns.std() > 0:
            # Assume daily returns, annualize with sqrt(252)
            sharpe_ratio = (returns.mean() - risk_free_rate / 252) / returns.std() * np.sqrt(252)
        else:
            sharpe_ratio = 0.0

        # CAGR
        initial_equity = equity_curve.iloc[0]
        final_equity = equity_curve.iloc[-1]
        num_periods = len(equity_curve)

        if initial_equity > 0 and final_equity > initial_equity and num_periods > 1:
            # Assume periods are days
            years = num_periods / 252
            cagr = ((final_equity / initial_equity) ** (1 / years) - 1) * 100
        else:
            cagr = 0.0

        # Calmar ratio
        if max_drawdown_pct > 0:
            calmar_ratio = cagr / max_drawdown_pct
        else:
            calmar_ratio = 0.0
    else:
        sharpe_ratio = 0.0
        cagr = 0.0
        calmar_ratio = 0.0

    metrics = {
        "total_trades": total_trades,
        "net_pnl": net_pnl,
        "gross_profit": gross_profit,
        "gross_loss": gross_loss,
        "profit_factor": profit_factor,
        "win_rate": win_rate * 100,  # Convert to percentage
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "avg_trade": avg_trade,
        "max_drawdown": max_drawdown,
        "max_drawdown_pct": max_drawdown_pct,
        "sharpe_ratio": sharpe_ratio,
        "calmar_ratio": calmar_ratio,
        "cagr": cagr,
        "expectancy": expectancy,
    }

    return metrics


def format_metrics(metrics: Dict) -> str:
    """
    Format metrics as human-readable string.

    Args:
        metrics: Metrics dictionary

    Returns:
        Formatted string
    """
    lines = [
        "=" * 60,
        "BACKTEST RESULTS",
        "=" * 60,
        f"Total Trades:       {metrics['total_trades']}",
        f"Net P&L:            ${metrics['net_pnl']:.2f}",
        f"Gross Profit:       ${metrics['gross_profit']:.2f}",
        f"Gross Loss:         ${metrics['gross_loss']:.2f}",
        f"Profit Factor:      {metrics['profit_factor']:.2f}",
        f"Win Rate:           {metrics['win_rate']:.1f}%",
        f"Avg Win:            ${metrics['avg_win']:.2f}",
        f"Avg Loss:           ${metrics['avg_loss']:.2f}",
        f"Avg Trade:          ${metrics['avg_trade']:.2f}",
        f"Expectancy:         ${metrics['expectancy']:.2f}",
        "-" * 60,
        f"Max Drawdown:       ${metrics['max_drawdown']:.2f} ({metrics['max_drawdown_pct']:.1f}%)",
        f"CAGR:               {metrics['cagr']:.1f}%",
        f"Sharpe Ratio:       {metrics['sharpe_ratio']:.2f}",
        f"Calmar Ratio:       {metrics['calmar_ratio']:.2f}",
        "=" * 60,
    ]

    return "\n".join(lines)
