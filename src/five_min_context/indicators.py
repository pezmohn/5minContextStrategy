from __future__ import annotations

import pandas as pd


def wilder_rma(series: pd.Series, length: int) -> pd.Series:
    return series.ewm(alpha=1 / length, adjust=False, min_periods=length).mean()


def true_range(df: pd.DataFrame) -> pd.Series:
    prev_close = df["close"].shift(1)
    high_low = df["high"] - df["low"]
    high_close = (df["high"] - prev_close).abs()
    low_close = (df["low"] - prev_close).abs()
    return pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)


def atr(df: pd.DataFrame, length: int = 14) -> pd.Series:
    return wilder_rma(true_range(df), length)


def adx(df: pd.DataFrame, length: int = 14) -> pd.Series:
    up_move = df["high"].diff()
    down_move = -df["low"].diff()

    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
    tr = true_range(df)

    plus_di = 100 * wilder_rma(plus_dm, length) / wilder_rma(tr, length)
    minus_di = 100 * wilder_rma(minus_dm, length) / wilder_rma(tr, length)
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di)
    return wilder_rma(dx, length)


def anchored_vwap(df: pd.DataFrame, timezone: str = "America/New_York") -> pd.Series:
    local_index = df.index.tz_convert(timezone) if df.index.tz is not None else df.index.tz_localize(timezone)
    session_key = local_index.date
    typical = (df["high"] + df["low"] + df["close"]) / 3
    dollar_volume = typical * df["volume"]
    grouped_dollar_volume = dollar_volume.groupby(session_key).cumsum()
    grouped_volume = df["volume"].groupby(session_key).cumsum()
    return grouped_dollar_volume / grouped_volume
