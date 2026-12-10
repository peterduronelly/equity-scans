from equity_scan.universe import Stock, parse_constituents

HTML = """<table id="constituents"><tr><th>Symbol</th><th>Security</th><th>GICS Sector</th></tr>
<tr><td>MSFT</td><td>Microsoft</td><td>Information Technology</td></tr>
<tr><td>BRK.B</td><td>Berkshire Hathaway</td><td>Financials</td></tr></table>"""


def test_parses_sorts_and_converts_to_yahoo_symbols():
    assert parse_constituents(HTML) == [
        Stock("BRK-B", "Berkshire Hathaway", "Financials"),
        Stock("MSFT", "Microsoft", "Information Technology"),
    ]
