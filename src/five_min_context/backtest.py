from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .config import StrategyConfig
from .data import normalize_ohlcv
from .strategy import BreakoutSignal, generate_signals


@dataclass(frozen=True)
class BacktestConfig:
    max_holding_bars: int | None = None
    same_bar_policy: str = "stop_first"

    def __post_init__(self) -> None:
        if self.same_bar_policy not in {"stop_first", "target_first"}:
            raise ValueError("same_bar_policy must be stop_first or target_first")


@dataclass(frozen=True)
class Trade:
    signal_time: pd.Timestamp
    entry_time: pd.Timestamp
    exit_time: pd.Timestamp
    direction: int
    entry: float
    stop: float
    target: float
    exit_price: float
    exit_reason: str
    pnl_per_share: float
    context_count: int | None
    is_fourth_box_warning: bool

    @property
    def side(self) -> str:
        return "long" if self.direction == 1 else "short"


def run_backtest(
    df: pd.DataFrame,
    strategy_config: StrategyConfig | None = None,
    backtest_config: BacktestConfig | None = None,
) -> list[Trade]:
    strategy_cfg = strategy_config or StrategyConfig()
    backtest_cfg = backtest_config or BacktestConfig()
    bars = normalize_ohlcv(df, strategy_cfg.timezone)
    signals = generate_signals(bars, strategy_cfg)

    trades: list[Trade] = []
    for signal in signals:
        trade = _simulate_signal(bars, signal, backtest_cfg)
        if trade is not None:
            trades.append(trade)

    return trades


def trades_to_frame(trades: list[Trade]) -> pd.DataFrame:
    return pd.DataFrame([trade.__dict__ | {"side": trade.side} for trade in trades])


def _simulate_signal(bars: pd.DataFrame, signal: BreakoutSignal, cfg: BacktestConfig) -> Trade | None:
    signal_pos = bars.index.get_loc(signal.timestamp)
    entered = False
    entry_time = None
    bars_held = 0

    for pos in range(signal_pos + 1, len(bars)):
        row = bars.iloc[pos]
        ts = bars.index[pos]

        if not entered:
            if _entry_touched(row, signal):
                entered = True
                entry_time = ts
            else:
                continue

        stop_hit = _stop_touched(row, signal)
        target_hit = _target_touched(row, signal)
        if stop_hit or target_hit:
            reason, exit_price = _resolve_exit(signal, stop_hit, target_hit, cfg.same_bar_policy)
            return _make_trade(signal, entry_time, ts, exit_price, reason)

        bars_held += 1
        if cfg.max_holding_bars is not None and bars_held >= cfg.max_holding_bars:
            return _make_trade(signal, entry_time, ts, float(row["close"]), "timeout")

    return None


def _entry_touched(row: pd.Series, signal: BreakoutSignal) -> bool:
    return row["low"] <= signal.entry if signal.direction == 1 else row["high"] >= signal.entry


def _stop_touched(row: pd.Series, signal: BreakoutSignal) -> bool:
    return row["low"] <= signal.stop if signal.direction == 1 else row["high"] >= signal.stop


def _target_touched(row: pd.Series, signal: BreakoutSignal) -> bool:
    return row["high"] >= signal.target if signal.direction == 1 else row["low"] <= signal.target


def _resolve_exit(signal: BreakoutSignal, stop_hit: bool, target_hit: bool, same_bar_policy: str) -> tuple[str, float]:
    if stop_hit and target_hit:
        if same_bar_policy == "target_first":
            return "target", signal.target
        return "stop", signal.stop
    if target_hit:
        return "target", signal.target
    return "stop", signal.stop


def _make_trade(signal: BreakoutSignal, entry_time: pd.Timestamp, exit_time: pd.Timestamp, exit_price: float, reason: str) -> Trade:
    pnl = (exit_price - signal.entry) * signal.direction
    return Trade(
        signal_time=signal.timestamp,
        entry_time=entry_time,
        exit_time=exit_time,
        direction=signal.direction,
        entry=signal.entry,
        stop=signal.stop,
        target=signal.target,
        exit_price=exit_price,
        exit_reason=reason,
        pnl_per_share=pnl,
        context_count=signal.context_count,
        is_fourth_box_warning=signal.is_fourth_box_warning,
    )
