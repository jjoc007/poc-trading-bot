"""Backtest reporting and optimization results."""

import logging
from pathlib import Path
from typing import Dict, List

import pandas as pd
from tabulate import tabulate

logger = logging.getLogger(__name__)


class BacktestReporter:
    """Generate reports from backtest results."""

    def __init__(self, output_dir: str = "backtest_results"):
        """
        Initialize reporter.

        Args:
            output_dir: Directory to save reports
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

    def generate_optimization_report(
        self,
        results: List[Dict],
        rank_by: str = "calmar_ratio",
        top_n: int = 10,
        save_csv: bool = True,
        save_markdown: bool = True,
    ) -> pd.DataFrame:
        """
        Generate optimization report with top N setups.

        Args:
            results: List of backtest results with parameters and metrics
            rank_by: Metric to rank by
            top_n: Number of top setups to show
            save_csv: Save CSV report
            save_markdown: Save Markdown report

        Returns:
            DataFrame with ranked results
        """
        if not results:
            logger.warning("No results to report")
            return pd.DataFrame()

        # Convert to DataFrame
        df = pd.DataFrame(results)

        # Sort by ranking metric (descending)
        df = df.sort_values(by=rank_by, ascending=False)

        # Select top N
        top_df = df.head(top_n).copy()

        # Round numeric columns
        numeric_cols = top_df.select_dtypes(include=["float64", "float32"]).columns
        for col in numeric_cols:
            if "pct" in col or "rate" in col or "ratio" in col or "cagr" in col:
                top_df[col] = top_df[col].round(2)
            else:
                top_df[col] = top_df[col].round(2)

        # Save CSV
        if save_csv:
            csv_path = self.output_dir / "optimization_results.csv"
            df.to_csv(csv_path, index=False)
            logger.info(f"Saved full results to {csv_path}")

            top_csv_path = self.output_dir / f"top_{top_n}_results.csv"
            top_df.to_csv(top_csv_path, index=False)
            logger.info(f"Saved top-{top_n} results to {top_csv_path}")

        # Save Markdown
        if save_markdown:
            md_path = self.output_dir / "top_results.md"
            self._save_markdown_report(top_df, md_path, rank_by, top_n)
            logger.info(f"Saved Markdown report to {md_path}")

        # Print summary
        self._print_summary(top_df, rank_by, top_n)

        return top_df

    def _save_markdown_report(
        self, df: pd.DataFrame, path: Path, rank_by: str, top_n: int
    ) -> None:
        """Save Markdown formatted report."""
        with open(path, "w") as f:
            f.write(f"# Backtest Optimization Results\n\n")
            f.write(f"## Top {top_n} Setups (Ranked by {rank_by})\n\n")

            # Select key columns for display
            display_cols = [
                "ema_fast",
                "ema_slow",
                "sl_atr_mult",
                "trigger_progress",
                "step_fraction",
                "total_trades",
                "net_pnl",
                "win_rate",
                "profit_factor",
                "max_drawdown_pct",
                "sharpe_ratio",
                "calmar_ratio",
                "cagr",
            ]

            # Filter to available columns
            available_cols = [col for col in display_cols if col in df.columns]
            display_df = df[available_cols]

            # Convert to markdown table
            table = tabulate(display_df, headers="keys", tablefmt="pipe", showindex=False)
            f.write(table)
            f.write("\n\n")

            # Add detailed breakdown for top 3
            f.write("## Detailed Top 3 Setups\n\n")
            for idx, (i, row) in enumerate(df.head(3).iterrows(), 1):
                f.write(f"### #{idx}\n\n")
                f.write("**Parameters:**\n")
                f.write(f"- EMA Fast: {row.get('ema_fast', 'N/A')}\n")
                f.write(f"- EMA Slow: {row.get('ema_slow', 'N/A')}\n")
                f.write(f"- SL ATR Mult: {row.get('sl_atr_mult', 'N/A')}\n")
                f.write(f"- Trigger Progress: {row.get('trigger_progress', 'N/A')}\n")
                f.write(f"- Step Fraction: {row.get('step_fraction', 'N/A')}\n\n")

                f.write("**Performance:**\n")
                f.write(f"- Total Trades: {row.get('total_trades', 'N/A')}\n")
                f.write(f"- Net P&L: ${row.get('net_pnl', 0):.2f}\n")
                f.write(f"- Win Rate: {row.get('win_rate', 0):.1f}%\n")
                f.write(f"- Profit Factor: {row.get('profit_factor', 0):.2f}\n")
                f.write(f"- Max Drawdown: {row.get('max_drawdown_pct', 0):.1f}%\n")
                f.write(f"- Sharpe Ratio: {row.get('sharpe_ratio', 0):.2f}\n")
                f.write(f"- Calmar Ratio: {row.get('calmar_ratio', 0):.2f}\n")
                f.write(f"- CAGR: {row.get('cagr', 0):.1f}%\n\n")

    def _print_summary(self, df: pd.DataFrame, rank_by: str, top_n: int) -> None:
        """Print summary to console."""
        print("\n" + "=" * 80)
        print(f"TOP {top_n} SETUPS (Ranked by {rank_by})")
        print("=" * 80)

        # Select key columns
        display_cols = [
            "ema_fast",
            "ema_slow",
            "sl_atr_mult",
            "net_pnl",
            "win_rate",
            "calmar_ratio",
            "sharpe_ratio",
        ]

        available_cols = [col for col in display_cols if col in df.columns]
        display_df = df[available_cols].head(top_n)

        print(tabulate(display_df, headers="keys", tablefmt="simple", showindex=False))
        print("=" * 80)
        print(f"\nFull results saved to: {self.output_dir}")
        print()

    def generate_single_backtest_report(
        self, result: Dict, save_csv: bool = True
    ) -> None:
        """
        Generate report for a single backtest.

        Args:
            result: Backtest result dictionary
            save_csv: Save trades to CSV
        """
        metrics = result["metrics"]
        trades = result["trades"]

        # Print metrics
        print("\n" + "=" * 80)
        print("BACKTEST RESULTS")
        print("=" * 80)
        print(f"Total Trades:       {metrics['total_trades']}")
        print(f"Net P&L:            ${metrics['net_pnl']:.2f}")
        print(f"Win Rate:           {metrics['win_rate']:.1f}%")
        print(f"Profit Factor:      {metrics['profit_factor']:.2f}")
        print(f"Max Drawdown:       {metrics['max_drawdown_pct']:.1f}%")
        print(f"Sharpe Ratio:       {metrics['sharpe_ratio']:.2f}")
        print(f"Calmar Ratio:       {metrics['calmar_ratio']:.2f}")
        print(f"CAGR:               {metrics['cagr']:.1f}%")
        print("=" * 80 + "\n")

        # Save trades
        if save_csv and trades:
            trades_df = pd.DataFrame(trades)
            csv_path = self.output_dir / "trades.csv"
            trades_df.to_csv(csv_path, index=False)
            logger.info(f"Saved trades to {csv_path}")

            # Print sample trades
            print("Sample Trades (first 5):")
            print(
                tabulate(
                    trades_df.head(5),
                    headers="keys",
                    tablefmt="simple",
                    showindex=False,
                )
            )
            print()
