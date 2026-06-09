# 5minContextStrategy

Python backtesting framework for the TradingView/Pine MTF 5-minute breakout box indicator.

The framework translates the indicator into testable Python components:

- confirmed 5-minute breakout boxes
- `Consecutive Confirms` logic
- ADX, VWAP, volume, session, and minimum-range filters
- 0.236 pullback entry, stop, extension target, and risk points
- New York market-open context counts that start at 09:30 ET
- warning flag on the 4th counted box in a same-direction run
- simple OHLC backtest engine for entry, stop, and target simulation

## Install

```bash
python -m pip install -e .[dev]
```

## Run Tests

```bash
pytest
```

## CSV Format

Input data should be 5-minute OHLCV data with these columns:

```text
timestamp,open,high,low,close,volume
```

Timestamps can be timezone-aware. Naive timestamps are interpreted in `America/New_York`.

## CLI

Generate signals:

```bash
five-min-context signals examples/sample_5m.csv --output signals.csv
```

Run a backtest:

```bash
five-min-context backtest examples/sample_5m.csv --output trades.csv
```

## Indicator Mapping

The signal logic follows the Pine indicator structure:

- `break_high_1`: current confirmed 5-minute close/high breaks the prior high
- `break_high_2`: prior confirmed 5-minute close/high breaks the high before it
- `Consecutive Confirms = 1`: only the latest break is required
- `Consecutive Confirms = 2`: both latest and previous breaks are required
- long box top/bottom: max/min of the latest two confirmed 5-minute bars
- long entry: bottom + range * 0.236
- short entry: top - range * 0.236
- target: selected extension value from the box

The visual box counter is represented by `context_count` and `is_fourth_box_warning`.
Counts reset on a new New York date and only begin for boxes whose timestamp is at or after 09:30 ET.
