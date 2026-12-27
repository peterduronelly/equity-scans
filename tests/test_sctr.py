import pandas as pd
from equity_scan.sctr import sctr_rank, sctr_score


def series(growth, n=400):
    idx = pd.bdate_range(end="2026-12-04", periods=n)
    return pd.Series([100 * growth**i for i in range(n)], index=idx)


def test_stronger_trend_ranks_higher():
    closes = {"UP": series(1.004), "FLAT": series(1.0005), "DOWN": series(0.997)}
    rank = sctr_rank(closes, pd.Timestamp("2026-06-01"))
    last = rank.iloc[-1]
    assert last["UP"] == 99.9 and last["DOWN"] == 0
    assert 0 < last["FLAT"] < 99.9


def test_short_history_has_no_score_and_does_not_distort_ranks():
    closes = {"A": series(1.004), "B": series(0.997), "NEW": series(1.01, 100)}
    rank = sctr_rank(closes, pd.Timestamp("2026-06-01"))
    assert rank["NEW"].isna().all()
    assert rank["A"].iloc[-1] == 99.9 and rank["B"].iloc[-1] == 0


def test_score_follows_the_weights():
    # Steady 0.4% daily growth: 125-day ROC dominates the score
    score = sctr_score(series(1.004)).iloc[-1]
    assert 30 < score < 60
