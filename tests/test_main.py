from datetime import date

import pandas as pd
from equity_scan.main import cached, scan_all
from equity_scan.universe import Stock


def test_cached_computes_once(tmp_path):
    calls = []

    def compute():
        calls.append(1)
        return {"a": 1}

    path = tmp_path / "week" / "x.json"
    assert cached(path, compute) == cached(path, compute) == {"a": 1}
    assert len(calls) == 1


def test_failures_are_not_cached(tmp_path):
    path = tmp_path / "x.json"
    assert cached(path, lambda: None) is None
    assert cached(path, lambda: [1]) == [1]


def rising(end):
    idx = pd.bdate_range(end=end, periods=400)
    close = pd.Series([100 * 1.003**i for i in range(400)], index=idx)
    return pd.DataFrame({"Open": close, "High": close, "Low": close, "Close": close})


def test_scan_all_separates_passers_from_stocks_it_cannot_evaluate():
    stocks = [Stock(s, s, "Tech") for s in ["GOOD", "MISSING", "NEW", "STALE"]]
    prices = {
        "GOOD": rising("2026-12-04"),
        "NEW": rising("2026-12-04").tail(100),
        "STALE": rising("2026-10-02"),  # stopped trading: old data must not count as this week
    }
    passed, skipped = scan_all(stocks, prices, date(2026, 12, 4))
    assert [s.symbol for s in passed] == ["GOOD"]
    assert skipped == ["MISSING", "NEW", "STALE"]
