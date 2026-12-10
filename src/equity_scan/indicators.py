"""Technical indicators on price series."""

import pandas as pd


def sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    change = close.diff()
    wilder = dict(alpha=1 / n, adjust=False, min_periods=n)
    gain = change.clip(lower=0).ewm(**wilder).mean()
    loss = (-change).clip(lower=0).ewm(**wilder).mean()
    return 100 - 100 / (1 + gain / loss)


def macd(close: pd.Series) -> pd.DataFrame:
    def ema(s, span):
        return s.ewm(span=span, adjust=False).mean()

    line = ema(close, 12) - ema(close, 26)
    signal = ema(line, 9)
    return pd.DataFrame({"macd": line, "signal": signal, "hist": line - signal})


def price_channels(high: pd.Series, low: pd.Series, n: int = 21) -> pd.DataFrame:
    # StockCharts definition: the channel excludes the current bar
    upper = high.rolling(n).max().shift(1)
    lower = low.rolling(n).min().shift(1)
    return pd.DataFrame({"upper": upper, "lower": lower, "center": (upper + lower) / 2})
