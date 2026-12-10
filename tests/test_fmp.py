from datetime import date

from equity_scan.financials import Value, Year
from equity_scan.fmp import FmpClient, merge

KEYS = ["sales", "ebitda", "fcf", "net_income", "eps"]


def year(y, est, **vals):
    return Year(f"FY{y}{'E' if est else ''}", date(y, 12, 31), est,
                {k: vals.get(k, Value(None)) for k in KEYS})


class Resp:
    def __init__(self, status, body=None):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


def test_merge_prefers_fmp_and_keeps_yahoo_where_fmp_is_empty():
    table = [year(2025, False), year(2026, True, sales=Value(220, "yahoo"), eps=Value(2.5, "yahoo"))]
    out = merge(table, [{"date": "2026-12-31", "revenueAvg": 225, "ebitdaAvg": 60, "epsAvg": None}])
    v = out[1].values
    assert (v["sales"].amount, v["sales"].source) == (225, "fmp")
    assert v["ebitda"].amount == 60
    assert (v["eps"].amount, v["eps"].source) == (2.5, "yahoo")
    assert out[0].values["sales"].amount is None     # actuals untouched


def test_merge_none_is_a_no_op():
    table = [year(2026, True)]
    assert merge(table, None) == table


def test_refused_symbol_returns_none():
    assert FmpClient("k", get=lambda *a, **k: Resp(402)).estimates("POOL") is None


def test_quota_exhausted_stops_further_calls():
    calls = []

    def get(*a, **k):
        calls.append(1)
        return Resp(429)

    client = FmpClient("k", get=get)
    assert client.estimates("A") is None and client.estimates("B") is None
    assert len(calls) == 1


def test_network_error_does_not_leak_key(capsys):
    def get(*a, **k):
        raise ConnectionError("https://x?apikey=SECRET123")

    assert FmpClient("SECRET123", get=get).estimates("A") is None
    assert "SECRET123" not in "".join(capsys.readouterr())


def test_malformed_records_are_ignored():
    table = [year(2026, True, sales=Value(220, "yahoo"))]
    records = ["junk", {}, {"date": None}, {"date": "soon"},
               {"date": "2026-12-31", "revenueAvg": "n/a", "ebitdaAvg": 60}]
    v = merge(table, records)[0].values
    assert (v["sales"].amount, v["sales"].source) == (220, "yahoo")
    assert v["ebitda"].amount == 60
