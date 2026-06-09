from __future__ import annotations

from pathlib import Path

import pandas as pd

REQUIRED_COLUMNS = ("open", "high", "low", "close", "volume")


def load_ohlcv_csv(path: str | Path, timezone: str = "America/New_York") -> pd.DataFrame:
    df = pd.read_csv(path)
    if "timestamp" not in df.columns:
        raise ValueError("CSV must include a timestamp column")

    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.set_index("timestamp").sort_index()
    return normalize_ohlcv(df, timezone)


def normalize_ohlcv(df: pd.DataFrame, timezone: str = "America/New_York") -> pd.DataFrame:
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"DataFrame missing required columns: {missing}")

    out = df.loc[:, REQUIRED_COLUMNS].copy()
    if not isinstance(out.index, pd.DatetimeIndex):
        raise ValueError("DataFrame index must be a DatetimeIndex")

    if out.index.tz is None:
        out.index = out.index.tz_localize(timezone)
    else:
        out.index = out.index.tz_convert(timezone)

    return out.sort_index()
