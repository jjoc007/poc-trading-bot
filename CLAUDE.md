# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is an **intraday trading bot** for Forex and Crypto that implements a trend-following strategy with 3:1 risk-reward ratio, dynamic take-profit management, and optional news integration. The bot can operate in multiple modes:

- **Live mode**: Real trading via MetaTrader 5 (MT5)
- **Paper mode**: Simulated execution with live data feed
- **Backtest mode**: Historical simulation without MT5 dependency

## Key Architecture Concepts

### Layered Design

The project follows a clean architecture with clear separation of concerns:

1. **Adapters Layer** (`mt5_adapter.py`, `broker_sim.py`, `news/`): External integrations with polymorphic interfaces
2. **Core Domain** (`strategy.py`, `risk.py`, `tp_manager.py`): Business logic independent of infrastructure
3. **Infrastructure** (`config.py`, `data_feed.py`, `scheduler.py`): Cross-cutting concerns
4. **Backtesting Engine** (`backtest/`): Isolated simulation environment with realistic fills

### Critical Business Rules

**Dynamic Take-Profit (TP) Logic**:
- When unrealized profit reaches ≥75% of initial TP target (configurable via `trigger_progress`)
- Activate step-trailing: move TP in 10% increments (configurable via `step_fraction`) toward target as price advances
- Implementation is in `tp_manager.py` - this is the most complex piece of business logic

**Risk-Reward (RR) 3:1**:
- Initial TP is always calculated as `SL * 3.0` (configurable via `rr_target`)
- Stop-Loss (SL) can be ATR-based (`sl_atr_mult` * ATR) or fixed distance
- Position sizing in `risk.py` ensures `risk_per_trade` (default 0.5% of account)

**News Integration Strategy**:
- Uses Strategy Pattern via `news/news_adapter.py` interface
- Scoring system (`news/scoring.py`) produces score ∈ [-1, 1] based on sentiment, relevance, and recency
- Three action thresholds:
  - `score < min_score_to_trade`: Pause new entries
  - `score ≥ adjust_params_score`: Tighten filters (increase `ema_slow`, reduce `risk_per_trade`, or increase `sl_atr_mult`)
  - Strongly negative score with open contrary position: Allow partial close/reduction

### Broker Abstraction

Both `mt5_adapter.py` and `broker_sim.py` must implement the same interface:
- `connect()`, `get_rates()`, `place_order()`, `modify_order()`, `position_info()`, `close_position()`
- This allows seamless switching between live/paper/backtest modes
- `broker_sim.py` simulates realistic fills with spread, slippage, and commissions

## Common Commands

### Development Setup
```bash
pip install -e .                    # Install in editable mode
pip install -e ".[dev]"             # Install with dev dependencies (pytest, ruff, black)
```

### Running the Bot
```bash
# Live trading with MT5
python -m trading_bot.main run-live --config config/settings.yaml

# Paper trading (simulated execution with live feed)
python -m trading_bot.main paper --config config/settings.yaml

# Backtest on historical data
python -m trading_bot.main run-backtest --config config/settings.yaml --data data/EURUSD_M5.csv

# Optimize with grid search (produces Top-10 report)
python -m trading_bot.main optimize --config config/settings.yaml --grid config/params_grid.yaml --data data/EURUSD_M5.csv --top 10
```

### Testing
```bash
pytest                              # Run all tests
pytest -v                           # Verbose output
pytest -q                           # Quiet mode
pytest tests/test_strategy.py      # Run specific test file
pytest -k "test_tp_dynamic"         # Run tests matching pattern
pytest --cov=trading_bot            # Run with coverage report
```

### Code Quality
```bash
ruff check .                        # Lint with ruff
ruff format .                       # Format with ruff
black .                             # Format with black (alternative)
```

## Configuration Structure

### Main Config (`config/settings.yaml`)

Key sections:
- `trading_window`: Start/end times with timezone support
- `risk`: RR target, risk per trade, ATR multiplier for SL
- `indicators`: EMA periods, RSI thresholds
- `tp_dynamic`: Enable flag, trigger_progress (0.75), step_fraction (0.10)
- `news`: Enable flag, provider, score thresholds, lookback window
- `execution.mode`: "live" | "paper" | "backtest"
- `execution.mt5`: MT5 connection details (login, server, path)

### Grid Search Config (`config/params_grid.yaml`)

Defines parameter ranges for optimization:
```yaml
ema_fast: [10, 20, 30]
ema_slow: [40, 60, 80]
sl_atr_mult: [1.0, 1.5, 2.0]
trigger_progress: [0.6, 0.75, 0.9]
step_fraction: [0.05, 0.1, 0.15]
```

The backtester evaluates **all combinations** and ranks by KPIs (Sharpe, Calmar, etc.)

## Testing Strategy

Tests must cover:

1. **Signal Generation** (`test_strategy.py`): Long/short signals based on EMA crossover and RSI, verify initial TP/SL respects RR 3:1
2. **Dynamic TP** (`test_tp_manager.py`): Trigger at 75%, step in 10% increments, edge cases
3. **Trading Hours** (`test_scheduler.py`): Accept/reject entries based on timezone-aware window
4. **News Scoring** (`test_news_scoring.py`): Sentiment normalization, policy actions (pause/adjust)
5. **Backtest Engine** (`test_backtest_engine.py`): PnL calculation, drawdown, Sharpe, Top-10 ranking determinism

Use **fixtures** for:
- Synthetic OHLCV data
- Mocked news API responses
- Broker adapter mocks

## MetaTrader 5 Integration

The `mt5_adapter.py` must:
- Handle connection retries with exponential backoff
- Translate broker-agnostic timeframes (e.g., "M5") to MT5 constants
- Implement order modification for dynamic TP updates
- Provide graceful degradation if MT5 unavailable (fallback to `broker_sim.py`)

**Important**: MT5 is only required for live/paper modes. Backtest mode uses `broker_sim.py` exclusively.

## Environment Variables

Required for live/paper modes:
```bash
ALPHAVANTAGE_API_KEY=your_key_here    # If news integration enabled
MT5_PASSWORD=your_mt5_password         # MT5 account password
```

Store in `.env` file (never commit this file).

## Backtest Reporting

The optimization command produces:
1. **CSV report**: All evaluated combinations with KPIs
2. **Markdown table**: Top-10 setups ranked by primary metric (e.g., Calmar ratio)
3. **Metrics included**: PnL, Sharpe, Calmar, CAGR, Max Drawdown, Hit Rate, Profit Factor, Avg Trade, Time in Market

Reports are saved to `backtest_results/` directory.

## Design Patterns Used

- **Strategy Pattern**: News providers (`news/news_adapter.py`, `news/alphavantage_client.py`)
- **Adapter Pattern**: Broker abstraction (`mt5_adapter.py` vs `broker_sim.py`)
- **Dependency Injection**: Config-driven behavior (Pydantic settings)
- **State Machine**: TP manager tracks states (inactive → monitoring → active trailing)

## Error Handling Approach

- **Retry with backoff**: MT5 connection, news API calls
- **Graceful degradation**: Continue trading if news API fails (log warning, use neutral score)
- **Fail-fast validation**: Invalid config or missing API keys should fail at startup, not during trading
- **Structured logging**: Use JSON logs for production, human-readable for dev

## Important Implementation Notes

1. **One trade at a time**: Default behavior is single position per symbol (configurable)
2. **No new entries outside trading window**: But allow management/closure of existing positions
3. **News lookback window**: Only consider news from last N minutes (default 90)
4. **Timezone handling**: All times use broker timezone or configured `timezone` from settings
5. **RR calculation**: Always SL-based, not entry-price-based (to account for spread/slippage)
6. **Commission modeling**: Backtest must include realistic spread + commission + slippage

## Performance Considerations

- Cache indicator calculations (EMA, RSI) to avoid recalculation on every bar
- Batch news API calls when possible (respect rate limits)
- Grid search can be parallelized by parameter combination (future enhancement)
- Store backtest results incrementally to avoid memory issues with large grids

## Project Philosophy

This is an **educational/research project** demonstrating:
- Clean architecture in trading systems
- Comprehensive backtesting with realistic simulation
- Parametric optimization with statistical rigor
- Integration of alternative data (news sentiment)

Not intended as financial advice or production trading system without significant additional risk controls, monitoring, and validation.