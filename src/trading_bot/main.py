"""CLI entry point for trading bot."""

import argparse
import itertools
import logging
import sys
import time
from pathlib import Path

import yaml

from .backtest.engine import BacktestEngine
from .backtest.report import BacktestReporter
from .config import Config, load_grid_config
from .data_feed import CSVDataFeed, MT5DataFeed
from .mt5_adapter import MT5Adapter
from .news.alphavantage_client import AlphaVantageClient
from .news.scoring import NewsScorer
from .risk import RiskManager
from .scheduler import TradingScheduler
from .strategy import TrendFollowingStrategy
from .tp_manager import DynamicTPManager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("trading_bot.log"),
    ],
)

logger = logging.getLogger(__name__)


def run_live(args):
    """Run bot in live trading mode with MT5."""
    logger.info("Starting live trading mode")

    # Load config
    config = Config(args.config)

    # Connect to MT5
    mt5 = MT5Adapter()
    mt5_config = config.mt5_config

    if not mt5.connect(
        login=mt5_config.get("login"),
        password=mt5_config.get("password"),
        server=mt5_config.get("server"),
        path=mt5_config.get("path", ""),
    ):
        logger.error("Failed to connect to MT5")
        return

    logger.info("Connected to MT5 successfully")

    # Initialize components
    risk_manager = RiskManager(
        risk_per_trade=config.get("risk.risk_per_trade", 0.005),
        rr_target=config.get("risk.rr_target", 3.0),
        sl_atr_mult=config.get("risk.sl_atr_mult", 1.5),
    )

    scheduler = TradingScheduler(
        start_time=config.get("trading_window.start", "08:00"),
        end_time=config.get("trading_window.end", "16:00"),
        timezone=config.get("timezone", "UTC"),
    )

    tp_manager = DynamicTPManager(
        trigger_progress=config.get("tp_dynamic.trigger_progress", 0.75),
        step_fraction=config.get("tp_dynamic.step_fraction", 0.10),
    )

    strategy = TrendFollowingStrategy(
        config=config.to_dict(),
        risk_manager=risk_manager,
        scheduler=scheduler,
        tp_manager=tp_manager,
    )

    # News integration (optional)
    news_client = None
    news_scorer = None
    if config.get("news.enable", False):
        api_key = config.get("news.api_key", "")
        if api_key:
            news_client = AlphaVantageClient(api_key)
            news_scorer = NewsScorer(
                min_score_to_trade=config.get("news.min_score_to_trade", 0.1),
                adjust_params_score=config.get("news.adjust_params_score", 0.4),
            )
            logger.info("News integration enabled")

    symbol = config.symbol
    timeframe = config.timeframe

    logger.info(f"Trading {symbol} on {timeframe} timeframe")
    logger.info("Press Ctrl+C to stop")

    try:
        while True:
            # Get latest data
            data_feed = MT5DataFeed(mt5)
            from datetime import datetime, timedelta

            df = data_feed.get_rates(
                symbol, timeframe, datetime.now() - timedelta(days=30), 1000
            )

            if df.empty:
                logger.warning("No data received, retrying...")
                time.sleep(60)
                continue

            # Prepare data
            df = strategy.prepare_data(df)

            # Get news score
            news_score = None
            if news_client and news_scorer:
                articles = news_client.fetch_news(
                    [symbol], config.get("news.lookback_minutes", 90)
                )
                news_score = news_scorer.calculate_score(articles)

            # Check existing position
            position = mt5.position_info(symbol)

            if position:
                # Update dynamic TP
                if config.get("tp_dynamic.enable", True):
                    strategy.update_dynamic_tp(symbol, position["price_current"], mt5)
            else:
                # Generate signal
                signal = strategy.generate_signal(
                    df, len(df) - 1, mt5.get_balance(), news_score
                )

                if signal.action in ["long", "short"]:
                    # Place order
                    ticket = mt5.place_order(
                        symbol=symbol,
                        side=signal.action,
                        volume=signal.size,
                        sl=signal.stop_loss,
                        tp=signal.take_profit,
                        comment=f"Bot: {signal.reason}",
                    )

                    if ticket:
                        strategy.on_position_opened(
                            symbol,
                            signal.action,
                            signal.entry_price,
                            signal.stop_loss,
                            signal.take_profit,
                        )

            # Sleep based on timeframe
            sleep_seconds = {"M1": 60, "M5": 300, "M15": 900, "M30": 1800, "H1": 3600}.get(
                timeframe, 300
            )
            time.sleep(sleep_seconds)

    except KeyboardInterrupt:
        logger.info("Stopping bot...")
    finally:
        mt5.disconnect()
        logger.info("Disconnected from MT5")


def run_paper(args):
    """Run bot in paper trading mode (simulated execution with live data)."""
    logger.info("Paper trading mode not fully implemented - use backtest mode instead")
    # Similar to run_live but using BrokerSimulator instead of MT5Adapter


def run_backtest(args):
    """Run backtest on historical data."""
    logger.info("Starting backtest")

    # Load config
    config = Config(args.config)

    # Load data
    logger.info(f"Loading data from {args.data}")
    data_feed = CSVDataFeed(args.data)
    df = data_feed.get_rates(config.symbol, config.timeframe, data_feed.df["timestamp"].min(), -1)

    logger.info(f"Loaded {len(df)} bars")

    # Run backtest
    engine = BacktestEngine(config, df)
    result = engine.run()

    # Generate report
    reporter = BacktestReporter()
    reporter.generate_single_backtest_report(result)


def optimize(args):
    """Run optimization with grid search."""
    logger.info("Starting optimization")

    # Load config
    config = Config(args.config)

    # Load parameter grid
    logger.info(f"Loading parameter grid from {args.grid}")
    grid = load_grid_config(args.grid)

    # Load data
    logger.info(f"Loading data from {args.data}")
    data_feed = CSVDataFeed(args.data)
    df = data_feed.get_rates(config.symbol, config.timeframe, data_feed.df["timestamp"].min(), -1)

    logger.info(f"Loaded {len(df)} bars")

    # Generate all parameter combinations
    param_names = []
    param_values = []

    for section, params in grid.items():
        for param_name, values in params.items():
            full_name = f"{section}.{param_name}"
            param_names.append(full_name)
            param_values.append(values)

    combinations = list(itertools.product(*param_values))
    total_combinations = len(combinations)

    logger.info(f"Testing {total_combinations} parameter combinations")

    results = []

    for idx, combination in enumerate(combinations, 1):
        # Create config with current parameters
        test_config = Config(args.config)

        params_dict = {}
        for param_name, value in zip(param_names, combination):
            test_config.set(param_name, value)
            params_dict[param_name.split(".")[-1]] = value

        logger.info(f"[{idx}/{total_combinations}] Testing: {params_dict}")

        try:
            # Run backtest
            engine = BacktestEngine(test_config, df)
            result = engine.run()

            # Store results
            result_entry = params_dict.copy()
            result_entry.update(result["metrics"])
            results.append(result_entry)

        except Exception as e:
            logger.error(f"Error in combination {idx}: {e}")
            continue

    # Generate optimization report
    reporter = BacktestReporter()
    top_results = reporter.generate_optimization_report(
        results,
        rank_by=args.rank_by,
        top_n=args.top,
    )

    logger.info(f"Optimization complete. Top {args.top} results saved.")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(description="Trading Bot CLI")
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # run-live command
    parser_live = subparsers.add_parser("run-live", help="Run bot in live mode")
    parser_live.add_argument(
        "--config", default="config/settings.yaml", help="Config file path"
    )

    # paper command
    parser_paper = subparsers.add_parser("paper", help="Run bot in paper trading mode")
    parser_paper.add_argument(
        "--config", default="config/settings.yaml", help="Config file path"
    )

    # run-backtest command
    parser_backtest = subparsers.add_parser("run-backtest", help="Run backtest")
    parser_backtest.add_argument(
        "--config", default="config/settings.yaml", help="Config file path"
    )
    parser_backtest.add_argument(
        "--data", required=True, help="CSV data file path"
    )

    # optimize command
    parser_optimize = subparsers.add_parser("optimize", help="Run optimization")
    parser_optimize.add_argument(
        "--config", default="config/settings.yaml", help="Config file path"
    )
    parser_optimize.add_argument(
        "--grid", default="config/params_grid.yaml", help="Parameter grid file path"
    )
    parser_optimize.add_argument(
        "--data", required=True, help="CSV data file path"
    )
    parser_optimize.add_argument(
        "--top", type=int, default=10, help="Number of top results to show"
    )
    parser_optimize.add_argument(
        "--rank-by", default="calmar_ratio", help="Metric to rank by"
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    # Route to appropriate function
    if args.command == "run-live":
        run_live(args)
    elif args.command == "paper":
        run_paper(args)
    elif args.command == "run-backtest":
        run_backtest(args)
    elif args.command == "optimize":
        optimize(args)


if __name__ == "__main__":
    main()
