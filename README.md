# Trading Bot - Intraday Forex & Crypto Bot

A comprehensive intraday trading bot for Forex and Cryptocurrency markets with MetaTrader 5 integration, trend-following strategy, dynamic take-profit management, and news sentiment analysis.

## Features

- **Multiple Trading Modes**:
  - **Live Mode**: Real trading via MetaTrader 5 (MT5)
  - **Paper Mode**: Simulated execution with live data feed
  - **Backtest Mode**: Historical simulation without MT5 dependency

- **Trend-Following Strategy**:
  - EMA crossover (fast/slow) for trend identification
  - Optional RSI filter for entry confirmation
  - ATR-based stop-loss calculation
  - Fixed 3:1 risk-reward ratio

- **Dynamic Take-Profit (TP)**:
  - Activates when position reaches 75% of initial TP target (configurable)
  - Step-trailing: moves TP in 10% increments toward target (configurable)
  - Maximizes profit on strong trends

- **Trading Window**:
  - Configurable start/end times with timezone support
  - Prevents new entries outside trading hours
  - Allows position management outside window

- **News Integration** (Optional):
  - Alpha Vantage News Sentiment API
  - Calculates impact score based on sentiment, relevance, and recency
  - Policy actions:
    - **Pause**: No new entries if score too low
    - **Adjust**: Tighten risk parameters if high volatility expected
    - **Close**: Exit positions on strongly contrary news

- **Comprehensive Backtesting**:
  - Realistic simulation with spread, commission, and slippage
  - Grid search optimization across parameter space
  - Top-10 ranking by Sharpe, Calmar, or custom metric
  - CSV and Markdown reports

- **Risk Management**:
  - Position sizing based on account risk percentage
  - ATR-based or fixed pip stop-loss
  - Guaranteed 3:1 risk-reward on initial TP

## Requirements

- Python 3.10+
- MetaTrader 5 terminal (for live/paper trading only)
- Alpha Vantage API key (optional, for news integration)

## Installation

### 1. Clone or download the repository

```bash
cd poc-trading-bot
```

### 2. Install the package

```bash
pip install -e .
```

For development (includes pytest, ruff, black):

```bash
pip install -e ".[dev]"
```

### 3. Configure environment variables

Copy the example environment file and edit it:

```bash
cp .env.example .env
```

Edit `.env` with your credentials:

```env
# MetaTrader 5 Configuration
MT5_LOGIN=your_account_number
MT5_PASSWORD=your_mt5_password
MT5_SERVER=YourBroker-Server
MT5_PATH=/path/to/terminal64.exe

# News API Configuration (optional)
ALPHAVANTAGE_API_KEY=your_api_key_here
```

**Important**: The `.env` file contains sensitive credentials and is automatically ignored by git.

### 4. Configure trading parameters

Edit `config/settings.yaml` to customize:

- Symbol and timeframe
- Trading window (start/end times, timezone)
- Risk parameters (RR ratio, risk per trade, ATR multiplier)
- Indicators (EMA periods, RSI thresholds, ATR period)
- Dynamic TP settings (trigger at 75%, step by 10%)
- News integration (enable/disable, score thresholds)
- Backtest settings (spread, commission, slippage)

## Usage

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=trading_bot

# Run specific test file
pytest tests/test_strategy.py

# Verbose mode
pytest -v
```

### Backtest Mode

Run a backtest on historical data from a CSV file:

```bash
python -m trading_bot.main run-backtest \
    --config config/settings.yaml \
    --data data/EURUSD_M5.csv
```

**CSV Format**: The CSV file should contain columns: `timestamp`, `open`, `high`, `low`, `close`, `volume`

Sample CSV:
```csv
timestamp,open,high,low,close,volume
2024-01-01 08:00:00,1.1000,1.1010,1.0995,1.1005,1000
2024-01-01 08:05:00,1.1005,1.1015,1.1000,1.1012,1200
...
```

### Optimization Mode

Run grid search to find best parameter combinations:

```bash
python -m trading_bot.main optimize \
    --config config/settings.yaml \
    --grid config/params_grid.yaml \
    --data data/EURUSD_M5.csv \
    --top 10 \
    --rank-by calmar_ratio
```

This will:
1. Test all combinations defined in `params_grid.yaml`
2. Calculate comprehensive metrics for each
3. Rank by specified metric (default: calmar_ratio)
4. Generate reports:
   - `backtest_results/optimization_results.csv` (all results)
   - `backtest_results/top_10_results.csv` (top setups)
   - `backtest_results/top_results.md` (Markdown report)

**Parameter Grid Example** (`config/params_grid.yaml`):

```yaml
indicators:
  ema_fast: [10, 20, 30]
  ema_slow: [40, 60, 80]

risk:
  sl_atr_mult: [1.0, 1.5, 2.0]

tp_dynamic:
  trigger_progress: [0.6, 0.75, 0.9]
  step_fraction: [0.05, 0.1, 0.15]
```

This creates 3 × 3 × 3 × 3 × 3 = 243 combinations.

### Live Trading Mode

**Prerequisites**:
1. MetaTrader 5 terminal installed and running
2. Account credentials in `.env` file
3. Symbol available in Market Watch

```bash
python -m trading_bot.main run-live --config config/settings.yaml
```

The bot will:
1. Connect to MT5 using credentials from `.env`
2. Monitor the market on specified symbol/timeframe
3. Generate signals based on strategy
4. Place orders with calculated SL/TP
5. Manage dynamic TP as position progresses
6. Log all actions to console and `trading_bot.log`

**To stop**: Press `Ctrl+C`

### Paper Trading Mode

Simulated execution with live data (MT5 required for data feed):

```bash
python -m trading_bot.main paper --config config/settings.yaml
```

## Configuration Guide

### Main Configuration (`config/settings.yaml`)

```yaml
symbol: "EURUSD"              # Trading symbol
timeframe: "M5"                # M1, M5, M15, M30, H1, H4, D1
timezone: "Europe/London"      # Timezone for trading window

trading_window:
  start: "08:00"               # Trading start time (HH:MM)
  end: "16:00"                 # Trading end time (HH:MM)

risk:
  rr_target: 3.0               # Risk-reward ratio (3:1)
  risk_per_trade: 0.005        # Risk 0.5% of account per trade
  sl_atr_mult: 1.5             # Stop-loss = 1.5 × ATR

indicators:
  ema_fast: 20                 # Fast EMA period
  ema_slow: 50                 # Slow EMA period
  rsi_period: 14               # RSI period
  rsi_overbought: 70           # RSI overbought level
  rsi_oversold: 30             # RSI oversold level
  atr_period: 14               # ATR period

tp_dynamic:
  enable: true                 # Enable dynamic TP
  trigger_progress: 0.75       # Activate at 75% of target
  step_fraction: 0.10          # Move TP by 10% per step

news:
  enable: true                 # Enable news integration
  provider: "alphavantage"     # News provider
  min_score_to_trade: 0.1      # Pause if |score| < 0.1
  adjust_params_score: 0.4     # Tighten if |score| >= 0.4
  lookback_minutes: 90         # Look back 90 minutes for news
  api_key_env: "ALPHAVANTAGE_API_KEY"

execution:
  mode: "backtest"             # live | paper | backtest
  max_positions: 1             # Max concurrent positions

backtest:
  spread_pips: 2.0             # Simulated spread
  commission_per_lot: 7.0      # Commission in USD
  slippage_pips: 0.5           # Simulated slippage
  initial_balance: 10000.0     # Starting capital
```

### News Integration

The bot can integrate news sentiment to adjust trading behavior:

1. **Enable in config**: Set `news.enable: true`
2. **Get API key**: Sign up at [Alpha Vantage](https://www.alphavantage.co/) (free tier available)
3. **Add to .env**: `ALPHAVANTAGE_API_KEY=your_key`

**How it works**:
- Fetches recent news for traded symbols
- Calculates aggregate sentiment score (-1 to 1)
- Takes action based on score:
  - **|score| < 0.1**: Pause new entries
  - **|score| >= 0.4**: Reduce risk, tighten filters
  - **Strong contrary signal**: Consider closing position

### MetaTrader 5 Setup

1. **Install MT5**: Download from your broker
2. **Get credentials**: Account number, password, server name
3. **Add to .env**: See `.env.example`
4. **Test connection**: Run `run-live` mode briefly to verify

**Note**: The `MT5_PATH` is optional. Only specify if MT5 is not in the default location.

## Strategy Logic

### Entry Rules

**Long Entry**:
- EMA_fast > EMA_slow (bullish trend)
- Optional: RSI > 50
- Within trading window
- News score above threshold (if enabled)

**Short Entry**:
- EMA_fast < EMA_slow (bearish trend)
- Optional: RSI < 50
- Within trading window
- News score above threshold (if enabled)

### Exit Rules

**Stop-Loss**: ATR-based (configurable multiplier) or fixed pips

**Take-Profit**:
1. **Initial TP**: Set at 3:1 risk-reward from SL
2. **Dynamic TP** (if enabled):
   - Monitors unrealized profit
   - When profit >= 75% of target → activate step-trailing
   - Moves TP by 10% toward target as price advances
   - Captures more profit on strong trends

**Example**:
- Entry: 1.1000
- SL: 1.0980 (20 pips)
- Initial TP: 1.1060 (60 pips, 3:1 RR)
- At 1.1045 (45 pips profit = 75%):
  - Dynamic TP activates
  - If price reaches 1.1055, TP moves to ~1.1066
  - Continues stepping up toward target

## Performance Metrics

The backtester calculates:

- **Total Trades**: Number of trades executed
- **Net P&L**: Total profit/loss
- **Win Rate**: Percentage of winning trades
- **Profit Factor**: Gross profit / Gross loss
- **Average Win/Loss**: Average profit/loss per trade
- **Max Drawdown**: Largest peak-to-trough decline
- **Sharpe Ratio**: Risk-adjusted return
- **Calmar Ratio**: CAGR / Max drawdown
- **CAGR**: Compound annual growth rate
- **Expectancy**: Expected value per trade

## Project Structure

```
trading-bot/
├── config/
│   ├── settings.yaml          # Main configuration
│   └── params_grid.yaml       # Optimization grid
├── src/trading_bot/
│   ├── config.py              # Config loader (reads .env)
│   ├── main.py                # CLI entry point
│   ├── mt5_adapter.py         # MT5 connection & orders
│   ├── broker_sim.py          # Simulated broker
│   ├── data_feed.py           # OHLCV data sources
│   ├── indicators.py          # Technical indicators
│   ├── strategy.py            # Trading strategy
│   ├── risk.py                # Position sizing & RR
│   ├── tp_manager.py          # Dynamic TP logic
│   ├── scheduler.py           # Trading window
│   ├── news/
│   │   ├── news_adapter.py    # News provider interface
│   │   ├── alphavantage_client.py
│   │   └── scoring.py         # News impact scoring
│   └── backtest/
│       ├── engine.py          # Backtest engine
│       ├── metrics.py         # Performance metrics
│       └── report.py          # Report generation
├── tests/
│   ├── test_strategy.py       # Strategy tests
│   ├── test_tp_manager.py     # TP manager tests
│   ├── test_scheduler.py      # Scheduler tests
│   ├── test_news_scoring.py   # News scoring tests
│   └── test_backtest_engine.py
├── data/                      # Historical data (CSV)
├── backtest_results/          # Backtest outputs
├── .env                       # Credentials (not in git)
├── .env.example               # Template
├── pyproject.toml             # Package config
├── CLAUDE.md                  # Claude Code guide
└── README.md                  # This file
```

## Best Practices

### Before Going Live

1. **Backtest thoroughly**: Test on at least 6 months of data
2. **Out-of-sample validation**: Reserve recent data for validation
3. **Parameter sensitivity**: Ensure strategy is robust across parameter ranges
4. **Risk limits**: Start with very small position sizes
5. **Monitor closely**: Watch first few days/weeks carefully

### Walk-Forward Analysis

For production use, consider walk-forward testing:
1. Optimize on training period (e.g., 6 months)
2. Trade with those parameters on next period (e.g., 1 month)
3. Re-optimize periodically
4. Track degradation from backtest to live performance

### Risk Management

- Never risk more than 1-2% per trade
- Set daily/weekly loss limits
- Maintain stop-loss discipline
- Review and adjust parameters regularly
- Keep detailed logs of all trades

## Troubleshooting

### MT5 Connection Issues

- **Error: "MT5 initialize failed"**
  - Check MT5 terminal is running
  - Verify `MT5_PATH` in `.env` is correct
  - Try running without `MT5_PATH` (use default)

- **Error: "MT5 login failed"**
  - Verify credentials in `.env`
  - Check account is active
  - Ensure correct server name

### CSV Data Issues

- **Error: "CSV missing required columns"**
  - Ensure CSV has: timestamp, open, high, low, close, volume
  - Check column names (case-sensitive)
  - Try renaming: `time` → `timestamp`, `tick_volume` → `volume`

### News API Issues

- **Error: "No feed in response"**
  - Check API key is valid
  - Verify not hitting rate limits (Alpha Vantage: 5 calls/min free tier)
  - Consider disabling news if API is down

## Disclaimer

**This software is for educational and research purposes only.**

- Not financial advice
- No guarantees of profitability
- Use at your own risk
- Past performance does not indicate future results
- Always test thoroughly on demo accounts before live trading
- Consult a financial advisor before trading

## License

MIT License - See LICENSE file for details

## Support

- **Issues**: Report bugs at [GitHub Issues](https://github.com/yourusername/trading-bot/issues)
- **Documentation**: See `CLAUDE.md` for architecture details
- **Tests**: Run `pytest -v` to verify installation

## Changelog

### v0.1.0 (Initial Release)
- Trend-following strategy with EMA/RSI
- Dynamic TP with step-trailing (75% trigger, 10% steps)
- MT5 integration for live trading
- Backtest engine with realistic simulation
- Grid search optimization
- News sentiment integration (Alpha Vantage)
- Comprehensive test suite
- Environment-based configuration (.env support)
