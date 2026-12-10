import pandas as pd
from equity_scan.scan import evaluate, passes


def frame(factor, days=400):
    idx = pd.bdate_range(end="2026-12-04", periods=days)
    close = pd.Series([100 * factor**i for i in range(days)], index=idx)
    return pd.DataFrame({"Open": close, "High": close, "Low": close, "Close": close})


def test_rising_series_passes_all_rules():
    result = evaluate(frame(1.003))
    assert len(result) == 5 and all(result.values())
    assert passes(result)


def test_falling_series_fails():
    result = evaluate(frame(0.997))
    assert not result["close_above_sma50d"]
    assert not result["sma21w_rising"]
    assert not result["sma21w_above_sma42w"]
    assert not passes(result)


def test_flat_series_fails_because_comparisons_are_strict():
    assert not any(evaluate(frame(1.0)).values())


def test_short_history_is_not_evaluated():
    assert evaluate(frame(1.003, days=100)) is None
