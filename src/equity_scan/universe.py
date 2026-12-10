"""Current S&P 500 constituents, from Wikipedia."""

import io
from dataclasses import dataclass

import pandas as pd
import requests

URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"


@dataclass(frozen=True)
class Stock:
    symbol: str
    name: str
    sector: str


def parse_constituents(html: str) -> list[Stock]:
    table = pd.read_html(io.StringIO(html), attrs={"id": "constituents"})[0]
    stocks = [
        # Yahoo writes share classes as BRK-B, Wikipedia as BRK.B
        Stock(row["Symbol"].replace(".", "-"), row["Security"], row["GICS Sector"])
        for _, row in table.iterrows()
    ]
    return sorted(stocks, key=lambda s: s.symbol)


def fetch_constituents() -> list[Stock]:
    response = requests.get(URL, headers={"User-Agent": "equity-scan/0.1"}, timeout=30)
    response.raise_for_status()
    stocks = parse_constituents(response.text)
    if len(stocks) < 450:
        raise RuntimeError(f"Only {len(stocks)} constituents found; the source page may have changed.")
    return stocks
