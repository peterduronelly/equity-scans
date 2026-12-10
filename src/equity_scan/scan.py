"""The five scan rules, evaluated on the last bar of the data given."""

import pandas as pd

from equity_scan.indicators import macd, sma
from equity_scan.prices import resample

MIN_WEEKS = 43  # 42-week SMA plus one prior week


def evaluate(daily: pd.DataFrame) -> dict[str, bool] | None:
    weekly = resample(daily, "W-FRI")["Close"]
    if len(weekly) < MIN_WEEKS:
        return None
    close = daily["Close"]
    sma21, sma42, hist = sma(weekly, 21), sma(weekly, 42), macd(weekly)["hist"]
    return {
        "close_above_sma50d": bool(close.iloc[-1] > sma(close, 50).iloc[-1]),
        "sma21w_rising": bool(sma21.iloc[-1] > sma21.iloc[-2]),
        "sma21w_above_sma42w": bool(sma21.iloc[-1] > sma42.iloc[-1]),
        "macd_hist_positive": bool(hist.iloc[-1] > 0),
        "macd_hist_rising": bool(hist.iloc[-1] > hist.iloc[-2]),
    }


def passes(result: dict[str, bool]) -> bool:
    return all(result.values())
