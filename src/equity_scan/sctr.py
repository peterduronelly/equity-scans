"""StockCharts Technical Rank (SCTR), ranked within the scanned universe."""

import pandas as pd

from equity_scan.indicators import rsi


def _ema(s: pd.Series, span: int) -> pd.Series:
    return s.ewm(span=span, adjust=False, min_periods=span).mean()


def sctr_score(close: pd.Series) -> pd.Series:
    """Weighted indicator score, before ranking."""
    def above(span):
        return (close / _ema(close, span) - 1) * 100

    ppo = (_ema(close, 12) - _ema(close, 26)) / _ema(close, 26) * 100
    hist = ppo - _ema(ppo, 9)
    slope = (hist - hist.shift(3)) / 3
    slope_points = (2.5 * (slope + 1)).clip(0, 5)  # 5% of ((slope + 1) * 50), capped at 0 and 5

    return (0.30 * above(200) + 0.30 * close.pct_change(125) * 100
            + 0.15 * above(50) + 0.15 * close.pct_change(20) * 100
            + slope_points + 0.05 * rsi(close))


def sctr_rank(closes: dict[str, pd.Series], since: pd.Timestamp) -> pd.DataFrame:
    """SCTR (0 to 99.9) per date from `since` on, one column per symbol."""
    scores = pd.DataFrame({symbol: sctr_score(close) for symbol, close in closes.items()})
    scores = scores[scores.index >= since]
    place = scores.rank(axis=1, method="average") - 1  # 0 for the weakest
    return place.div(scores.count(axis=1) - 1, axis=0) * 99.9
