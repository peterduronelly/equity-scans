from datetime import date
from types import SimpleNamespace

import pandas as pd
import pytest
from google.genai import errors
from equity_scan import main as app
from equity_scan.main import cached, check_gemini, make_narrator, scan_all
from equity_scan.narrative import QuotaExhausted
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


def test_unusable_gemini_stops_before_any_work():
    def refuse(model):
        raise errors.APIError(404, {"error": {"message": "model not found"}})

    with pytest.raises(SystemExit, match="404"):
        check_gemini(SimpleNamespace(models=SimpleNamespace(get=refuse)))


def test_exhausted_quota_stops_further_gemini_calls(monkeypatch):
    calls = []

    def exhausted(*args):
        calls.append(1)
        raise QuotaExhausted

    monkeypatch.setattr(app, "write_narrative", exhausted)
    monkeypatch.setattr(app, "source_material", lambda symbol: ("", []))
    narrate = make_narrator(client=None)
    assert narrate(Stock("A", "A", "T")) is None and narrate(Stock("B", "B", "T")) is None
    assert len(calls) == 1
