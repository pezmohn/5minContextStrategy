from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StrategyConfig:
    consecutive_confirms: int = 1
    use_close_breakout: bool = True
    use_alternating_filter: bool = False
    use_adx_filter: bool = True
    adx_threshold: float = 20.0
    use_session_filter: bool = True
    trade_session_start: str = "09:30"
    trade_session_end: str = "11:30"
    use_vwap_filter: bool = True
    use_volume_filter: bool = False
    volume_multiplier: float = 1.20
    use_range_filter: bool = False
    min_box_atr_mult: float = 0.35
    stop_offset_points: float = 0.0
    points_scale: int = 100
    extension_target: str = "1.618"
    timezone: str = "America/New_York"
    market_open_time: str = "09:30"

    def __post_init__(self) -> None:
        if self.consecutive_confirms not in (1, 2):
            raise ValueError("consecutive_confirms must be 1 or 2")
        if self.extension_target not in {"1.2772", "1.4144", "1.618", "2.272"}:
            raise ValueError("extension_target must be one of 1.2772, 1.4144, 1.618, 2.272")
        if self.points_scale <= 0:
            raise ValueError("points_scale must be positive")

    @property
    def extension_value(self) -> float:
        return float(self.extension_target)

    @property
    def stop_offset_price(self) -> float:
        return self.stop_offset_points / self.points_scale
