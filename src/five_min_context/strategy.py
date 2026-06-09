from __future__ import annotations

from dataclasses import dataclass
from datetime import time

import pandas as pd

from .config import StrategyConfig
from .data import normalize_ohlcv
from .indicators import adx, anchored_vwap, atr


@dataclass(frozen=True)
class BreakoutSignal:
    timestamp: pd.Timestamp
    direction: int
    box_top: float
    box_bottom: float
    entry: float
    stop: float
    target: float
    stop_points: float
    context_count: int | None
    is_fourth_box_warning: bool
    adx_value: float | None
    vwap_value: float | None
    volume_sma: float | None

    @property
    def side(self) -> str:
        return "long" if self.direction == 1 else "short"


def generate_signals(df: pd.DataFrame, config: StrategyConfig | None = None) -> list[BreakoutSignal]:
    cfg = config or StrategyConfig()
    bars = normalize_ohlcv(df, cfg.timezone)

    if len(bars) < 3:
        return []

    working = bars.copy()
    working["adx"] = adx(working)
    working["vwap"] = anchored_vwap(working, cfg.timezone)
    working["volume_sma"] = working["volume"].rolling(20, min_periods=1).mean()
    working["atr"] = atr(working)

    session_start = _parse_hhmm(cfg.trade_session_start)
    session_end = _parse_hhmm(cfg.trade_session_end)
    market_open = _parse_hhmm(cfg.market_open_time)

    signals: list[BreakoutSignal] = []
    last_signal = 0
    count_direction = 0
    context_count = 0
    active_day = None

    for i in range(2, len(working)):
        row = working.iloc[i]
        prev = working.iloc[i - 1]
        prev2 = working.iloc[i - 2]
        ts = working.index[i]
        local_ts = ts.tz_convert(cfg.timezone)

        if active_day != local_ts.date():
            active_day = local_ts.date()
            count_direction = 0
            context_count = 0

        break_high_1 = row["close"] > prev["high"] if cfg.use_close_breakout else row["high"] > prev["high"]
        break_low_1 = row["close"] < prev["low"] if cfg.use_close_breakout else row["low"] < prev["low"]
        break_high_2 = prev["close"] > prev2["high"] if cfg.use_close_breakout else prev["high"] > prev2["high"]
        break_low_2 = prev["close"] < prev2["low"] if cfg.use_close_breakout else prev["low"] < prev2["low"]

        signal_long = break_high_1 if cfg.consecutive_confirms == 1 else break_high_1 and break_high_2
        signal_short = break_low_1 if cfg.consecutive_confirms == 1 else break_low_1 and break_low_2

        box_top = max(float(row["high"]), float(prev["high"]))
        box_bottom = min(float(row["low"]), float(prev["low"]))
        box_range = box_top - box_bottom

        common_pass = (
            _session_pass(local_ts.time(), session_start, session_end, cfg.use_session_filter)
            and _adx_pass(row["adx"], cfg.adx_threshold, cfg.use_adx_filter)
            and _volume_pass(row["volume"], row["volume_sma"], cfg.volume_multiplier, cfg.use_volume_filter)
            and _range_pass(box_range, row["atr"], cfg.min_box_atr_mult, cfg.use_range_filter)
        )

        long_pass = (
            signal_long
            and common_pass
            and (not cfg.use_alternating_filter or last_signal != 1)
            and (not cfg.use_vwap_filter or row["close"] > row["vwap"])
        )
        short_pass = (
            signal_short
            and common_pass
            and (not cfg.use_alternating_filter or last_signal != -1)
            and (not cfg.use_vwap_filter or row["close"] < row["vwap"])
        )

        if long_pass:
            last_signal = 1
            signals.append(_build_signal(ts, 1, box_top, box_bottom, row, cfg, local_ts.time() >= market_open, count_direction, context_count))
            if signals[-1].context_count is not None:
                count_direction = 1
                context_count = signals[-1].context_count

        if short_pass:
            last_signal = -1
            signals.append(_build_signal(ts, -1, box_top, box_bottom, row, cfg, local_ts.time() >= market_open, count_direction, context_count))
            if signals[-1].context_count is not None:
                count_direction = -1
                context_count = signals[-1].context_count

    return signals


def _build_signal(
    timestamp: pd.Timestamp,
    direction: int,
    box_top: float,
    box_bottom: float,
    row: pd.Series,
    cfg: StrategyConfig,
    countable: bool,
    prior_count_direction: int,
    prior_context_count: int,
) -> BreakoutSignal:
    is_long = direction == 1
    entry = _fib236_price(box_top, box_bottom, is_long)
    stop = box_bottom - cfg.stop_offset_price if is_long else box_top + cfg.stop_offset_price
    target = _extension_price(box_top, box_bottom, is_long, cfg.extension_value)
    next_count = None
    if countable:
        next_count = prior_context_count + 1 if prior_count_direction == direction else 1

    return BreakoutSignal(
        timestamp=timestamp,
        direction=direction,
        box_top=box_top,
        box_bottom=box_bottom,
        entry=entry,
        stop=stop,
        target=target,
        stop_points=abs(entry - stop) * cfg.points_scale,
        context_count=next_count,
        is_fourth_box_warning=next_count == 4,
        adx_value=_none_if_na(row["adx"]),
        vwap_value=_none_if_na(row["vwap"]),
        volume_sma=_none_if_na(row["volume_sma"]),
    )


def signals_to_frame(signals: list[BreakoutSignal]) -> pd.DataFrame:
    return pd.DataFrame([signal.__dict__ | {"side": signal.side} for signal in signals])


def _fib236_price(top_price: float, bot_price: float, is_long: bool) -> float:
    price_range = top_price - bot_price
    return bot_price + price_range * 0.236 if is_long else top_price - price_range * 0.236


def _extension_price(top_price: float, bot_price: float, is_long: bool, extension_value: float) -> float:
    price_range = top_price - bot_price
    return bot_price + price_range * extension_value if is_long else top_price - price_range * extension_value


def _parse_hhmm(value: str) -> time:
    hour, minute = value.split(":", maxsplit=1)
    return time(int(hour), int(minute))


def _session_pass(current: time, start: time, end: time, enabled: bool) -> bool:
    if not enabled:
        return True
    if start <= end:
        return start <= current < end
    return current >= start or current < end


def _adx_pass(value: float, threshold: float, enabled: bool) -> bool:
    return not enabled or (pd.notna(value) and value > threshold)


def _volume_pass(volume: float, volume_sma: float, multiplier: float, enabled: bool) -> bool:
    return not enabled or (pd.notna(volume_sma) and volume > volume_sma * multiplier)


def _range_pass(box_range: float, atr_value: float, multiplier: float, enabled: bool) -> bool:
    return not enabled or (pd.notna(atr_value) and box_range > atr_value * multiplier)


def _none_if_na(value: float) -> float | None:
    return None if pd.isna(value) else float(value)
