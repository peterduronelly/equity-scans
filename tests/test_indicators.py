import pandas as pd
from equity_scan.indicators import sma, rsi, macd, price_channels


def test_sma():
    out = sma(pd.Series([1.0, 2, 3, 4]), 3)
    assert out.isna().tolist() == [True, True, False, False]
    assert out.iloc[-1] == 3.0


def test_rsi_extremes():
    assert rsi(pd.Series(range(1, 40), dtype=float)).iloc[-1] == 100
    assert rsi(pd.Series(range(40, 1, -1), dtype=float)).iloc[-1] == 0


def test_macd_of_flat_series_is_zero():
    last = macd(pd.Series([50.0] * 60)).iloc[-1]
    assert (last["macd"], last["signal"], last["hist"]) == (0, 0, 0)


def test_price_channels_exclude_current_bar():
    s = pd.Series(range(1, 26), dtype=float)
    ch = price_channels(s, s)
    assert pd.isna(ch["upper"].iloc[20])
    assert (ch["upper"].iloc[21], ch["lower"].iloc[21], ch["center"].iloc[21]) == (21, 1, 11)
