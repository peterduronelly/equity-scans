from datetime import date

from equity_scan.financials import Value, Year
from equity_scan.report import StockReport, render
from equity_scan.universe import Stock


def item(sym, name="N", table=()):
    return StockReport(Stock(sym, name, "Tech"), 12.5, list(table), None, b"png", b"png", b"png")


def test_alphabetical_with_placeholders():
    html = render(date(2026, 12, 4), [item("ZTS"), item("AAPL")], 503, ["NEWCO"])
    assert html.index('id="AAPL"') < html.index('id="ZTS"')
    assert "Summary unavailable" in html and "n/a" in html
    assert "NEWCO" in html and "12.50" in html


def test_text_is_escaped():
    assert "<script>" not in render(date(2026, 12, 4), [item("A", "<script>")], 1, [])


def test_no_passing_stocks():
    assert "No stocks passed" in render(date(2026, 12, 4), [], 503, [])


def test_money_in_billions_eps_in_units_and_sources_marked():
    values = {"sales": Value(396_060_000_000, "fmp"), "ebitda": Value(None), "fcf": Value(-1_500_000_000, "yahoo"),
              "net_income": Value(149_150_000_000, "derived"), "eps": Value(20.08, "yahoo")}
    html = render(date(2026, 12, 4), [item("A", table=[Year("FY2027E", date(2027, 6, 30), True, values)])], 1, [])
    assert "396.06<sup>F</sup>" in html
    assert "149.15<sup>D</sup>" in html
    assert "20.08<sup>Y</sup>" in html
    assert "-1.50" in html and "n/a" in html
