"""Daily price download, completed-week cutoff and resampling."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf

NY = ZoneInfo("America/New_York")
OHLC = {"Open": "first", "High": "max", "Low": "min", "Close": "last"}


def last_completed_friday(now: datetime) -> date:
    local = now.astimezone(NY)
    friday = local.date() - timedelta(days=(local.weekday() - 4) % 7)
    if friday == local.date() and local.hour < 17:
        friday -= timedelta(days=7)
    return friday


def resample(daily: pd.DataFrame, rule: str) -> pd.DataFrame:
    return daily.resample(rule).agg(OHLC).dropna()


def download_daily(symbols: list[str], end: date) -> dict[str, pd.DataFrame]:
    data = yf.download(
        symbols,
        start=end - timedelta(days=25 * 366),  # 20-year chart plus indicator warm-up
        end=end + timedelta(days=1),  # yfinance excludes the end date
        auto_adjust=True,
        group_by="ticker",
        progress=False,
    )
    out = {}
    for symbol in symbols:
        if symbol in data.columns.get_level_values(0):
            frame = data[symbol][list(OHLC)].dropna()
            if not frame.empty:
                out[symbol] = frame
    return out


def check_coverage(requested: int, received: int) -> None:
    if requested - received > 0.1 * requested:
        raise RuntimeError(
            f"Price data for only {received} of {requested} stocks. "
            "Yahoo may be applying a rate limit; wait a while and run again."
        )
