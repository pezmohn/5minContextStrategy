from __future__ import annotations

import argparse
from pathlib import Path

from .backtest import BacktestConfig, run_backtest, trades_to_frame
from .config import StrategyConfig
from .data import load_ohlcv_csv
from .strategy import generate_signals, signals_to_frame


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="five-min-context")
    subparsers = parser.add_subparsers(dest="command", required=True)

    signals_parser = subparsers.add_parser("signals", help="Generate breakout-box signals")
    _add_common_args(signals_parser)

    backtest_parser = subparsers.add_parser("backtest", help="Run OHLC entry/stop/target backtest")
    _add_common_args(backtest_parser)
    backtest_parser.add_argument("--max-holding-bars", type=int, default=None)
    backtest_parser.add_argument("--same-bar-policy", choices=["stop_first", "target_first"], default="stop_first")

    args = parser.parse_args(argv)
    strategy_config = StrategyConfig(
        consecutive_confirms=args.consecutive_confirms,
        use_close_breakout=not args.use_wick_breakout,
        use_adx_filter=not args.disable_adx_filter,
        use_session_filter=not args.disable_session_filter,
        use_vwap_filter=not args.disable_vwap_filter,
        use_volume_filter=args.use_volume_filter,
        use_range_filter=args.use_range_filter,
        extension_target=args.extension_target,
    )
    bars = load_ohlcv_csv(args.csv, strategy_config.timezone)

    if args.command == "signals":
        frame = signals_to_frame(generate_signals(bars, strategy_config))
    else:
        backtest_config = BacktestConfig(max_holding_bars=args.max_holding_bars, same_bar_policy=args.same_bar_policy)
        frame = trades_to_frame(run_backtest(bars, strategy_config, backtest_config))

    if args.output:
        frame.to_csv(args.output, index=False)
    else:
        print(frame.to_string(index=False))

    return 0


def _add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("csv", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--consecutive-confirms", type=int, choices=[1, 2], default=1)
    parser.add_argument("--use-wick-breakout", action="store_true")
    parser.add_argument("--disable-adx-filter", action="store_true")
    parser.add_argument("--disable-session-filter", action="store_true")
    parser.add_argument("--disable-vwap-filter", action="store_true")
    parser.add_argument("--use-volume-filter", action="store_true")
    parser.add_argument("--use-range-filter", action="store_true")
    parser.add_argument("--extension-target", choices=["1.2772", "1.4144", "1.618", "2.272"], default="1.618")


if __name__ == "__main__":
    raise SystemExit(main())
