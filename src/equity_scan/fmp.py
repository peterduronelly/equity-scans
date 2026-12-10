"""Analyst estimates from Financial Modeling Prep, merged over the Yahoo table."""

from dataclasses import replace
from datetime import date

import requests

from equity_scan.financials import Value, Year

URL = "https://financialmodelingprep.com/stable/analyst-estimates"
DAILY_LIMIT = 250
FIELDS = {"sales": "revenueAvg", "ebitda": "ebitdaAvg", "net_income": "netIncomeAvg", "eps": "epsAvg"}


class FmpClient:
    def __init__(self, api_key: str, get=requests.get):
        self._api_key = api_key
        self._get = get
        self._calls = 0
        self._exhausted = False

    def estimates(self, symbol: str) -> list[dict] | None:
        """None means FMP has nothing for this symbol; the caller keeps Yahoo's figures."""
        if self._exhausted or self._calls >= DAILY_LIMIT:
            return None
        self._calls += 1
        params = {"symbol": symbol, "period": "annual", "limit": 10, "apikey": self._api_key}
        try:
            response = self._get(URL, params=params, timeout=30)
            if response.status_code == 429:
                self._exhausted = True
                print("  FMP daily limit reached; using Yahoo estimates from here on")
                return None
            if response.status_code != 200:
                print(f"  {symbol}: no FMP estimates (HTTP {response.status_code})")
                return None
            body = response.json()
        except Exception as error:
            # Only the type: the message can contain the URL with the API key
            print(f"  {symbol}: FMP request failed ({type(error).__name__})")
            return None
        return body if isinstance(body, list) and body else None


def merge(table: list[Year], records: list[dict] | None) -> list[Year]:
    if not records:
        return table
    out = []
    for year in table:
        if year.is_estimate:
            match = next((r for r in records
                          if abs((date.fromisoformat(r["date"]) - year.end).days) <= 31), None)
            if match:
                found = {key: Value(match[field], "fmp")
                         for key, field in FIELDS.items() if match.get(field) is not None}
                year = replace(year, values={**year.values, **found})
        out.append(year)
    return out
