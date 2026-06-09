from __future__ import annotations

import pandas as pd

from five_min_context.backtest import BacktestConfig, run_backtest
from five_min_context.config import StrategyConfig
from five_min_context.strategy import generate_signals


def _bars(rows: list[tuple[str, float, float, float, float, float]]) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df.set_index("timestamp")


def _base_config(**overrides) -> StrategyConfig:
    values = {
        "use_adx_filter": False,
        "use_session_filter": False,
        "use_vwap_filter": False,
        "use_volume_filter": False,
        "use_range_filter": False,
    }
    values.update(overrides)
    return StrategyConfig(**values)


def test_context_count_starts_at_new_york_market_open() -> None:
    data = _bars(
        [
            ("2026-06-08 09:15", 10.0, 10.0, 9.8, 9.9, 1000),
            ("2026-06-08 09:20", 9.9, 10.1, 9.8, 10.2, 1000),
            ("2026-06-08 09:25", 10.2, 10.3, 10.0, 10.4, 1000),
            ("2026-06-08 09:30", 10.4, 10.5, 10.2, 10.6, 1000),
            ("2026-06-08 09:35", 10.6, 10.7, 10.4, 10.8, 1000),
            ("2026-06-08 09:40", 10.8, 10.9, 10.6, 11.0, 1000),
        ]
    )

    signals = generate_signals(data, _base_config())

    assert [signal.context_count for signal in signals] == [None, 1, 2, 3]


def test_fourth_counted_box_has_warning() -> None:
    data = _bars(
        [
            ("2026-06-08 09:20", 10.0, 10.0, 9.8, 9.9, 1000),
            ("2026-06-08 09:25", 9.9, 10.1, 9.8, 10.2, 1000),
            ("2026-06-08 09:30", 10.2, 10.3, 10.0, 10.4, 1000),
            ("2026-06-08 09:35", 10.4, 10.5, 10.2, 10.6, 1000),
            ("2026-06-08 09:40", 10.6, 10.7, 10.4, 10.8, 1000),
            ("2026-06-08 09:45", 10.8, 10.9, 10.6, 11.0, 1000),
        ]
    )

    signals = generate_signals(data, _base_config())

    assert [signal.context_count for signal in signals] == [1, 2, 3, 4]
    assert [signal.is_fourth_box_warning for signal in signals] == [False, False, False, True]


def test_consecutive_confirms_requires_two_breakouts() -> None:
    data = _bars(
        [
            ("2026-06-08 09:20", 10.0, 10.0, 9.8, 9.9, 1000),
            ("2026-06-08 09:25", 9.9, 10.2, 9.8, 10.3, 1000),
            ("2026-06-08 09:30", 10.3, 10.1, 10.0, 10.05, 1000),
            ("2026-06-08 09:35", 10.05, 10.4, 10.0, 10.5, 1000),
        ]
    )

    signals = generate_signals(data, _base_config(consecutive_confirms=2))

    assert signals == []


def test_backtest_enters_pullback_and_exits_target() -> None:
    data = _bars(
        [
            ("2026-06-08 09:20", 10.0, 10.0, 9.8, 9.9, 1000),
            ("2026-06-08 09:25", 9.9, 10.1, 9.8, 10.2, 1000),
            ("2026-06-08 09:30", 10.2, 10.3, 10.0, 10.4, 1000),
            ("2026-06-08 09:35", 10.4, 10.45, 9.86, 10.2, 1000),
            ("2026-06-08 09:40", 10.2, 10.8, 10.1, 10.7, 1000),
        ]
    )

    trades = run_backtest(data, _base_config(), BacktestConfig())

    assert len(trades) == 1
    assert trades[0].exit_reason == "target"
    assert trades[0].pnl_per_share > 0
