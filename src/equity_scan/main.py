"""Command line: scan the S&P 500 and write the weekly HTML report."""

import argparse
import json
import sys
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import keyring
import pandas as pd
import yfinance as yf
from google import genai
from google.genai import errors

from equity_scan.charts import chart_png
from equity_scan.financials import fetch_financials
from equity_scan.fmp import FmpClient, merge
from equity_scan.narrative import MODEL, Narrative, QuotaExhausted, write_narrative
from equity_scan.prices import check_coverage, download_daily, last_completed_friday, resample
from equity_scan.report import StockReport, render
from equity_scan.scan import evaluate, passes
from equity_scan.sctr import sctr_rank
from equity_scan.universe import Stock, fetch_constituents

SERVICE = "equity-scan"


def cached(path: Path, compute):
    """Return the JSON stored at path, else compute it. A None result is not stored."""
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    value = compute()
    if value is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")
    return value


def scan_all(stocks: list[Stock], prices: dict, week_end: date) -> tuple[list[Stock], list[str]]:
    passed, skipped = [], []
    for stock in stocks:
        daily = prices.get(stock.symbol)
        # A Friday holiday leaves Thursday as the last bar; anything older is stale
        current = daily is not None and daily.index[-1].date() >= week_end - timedelta(days=4)
        result = evaluate(daily) if current else None
        if result is None:
            skipped.append(stock.symbol)
        elif passes(result):
            passed.append(stock)
    return passed, skipped


def source_material(symbol: str) -> tuple[str, list[str]]:
    summary, headlines = "", []
    try:
        ticker = yf.Ticker(symbol)
        summary = ticker.info.get("longBusinessSummary", "")
        headlines = [item["content"]["title"] for item in ticker.news[:8]]
    except Exception as error:
        print(f"  {symbol}: incomplete source material ({type(error).__name__})")
    return summary, headlines


def check_gemini(client) -> None:
    """Fail now, not after a long run, if the key or model name does not work."""
    try:
        client.models.get(model=MODEL)
    except errors.APIError as error:
        sys.exit(f"Gemini is not usable (HTTP {error.code}) with model {MODEL}. "
                 f"Check the key: uv run keyring set {SERVICE} gemini_api_key")


def make_narrator(client):
    """Return a function that writes one stock's text, or None once the quota is used up."""
    exhausted = False

    def narrate(stock: Stock) -> Narrative | None:
        nonlocal exhausted
        if exhausted:
            return None
        try:
            return write_narrative(client, stock, *source_material(stock.symbol))
        except QuotaExhausted:
            exhausted = True
            print("  Gemini quota used up; the remaining stocks get no summary. Run again later to fill them in.")
            return None

    return narrate


def build_stock(stock: Stock, daily, sctr, cache: Path, fmp: FmpClient | None, narrate) -> StockReport:
    try:
        table = fetch_financials(stock.symbol)
    except Exception as error:
        print(f"  {stock.symbol}: no financials ({type(error).__name__})")
        table = []
    if fmp and table:
        records = cached(cache / f"fmp-{stock.symbol}.json", lambda: fmp.estimates(stock.symbol))
        table = merge(table, records)

    def write_text():
        narrative = narrate(stock)
        return asdict(narrative) if narrative else None

    text = cached(cache / f"text-{stock.symbol}.json", write_text)
    return StockReport(
        stock,
        float(daily["Close"].iloc[-1]),
        table,
        Narrative(**text) if text else None,
        chart_png(resample(daily, "ME"), f"{stock.symbol} monthly, 20 years (log scale)", 20, log_scale=True),
        chart_png(resample(daily, "W-FRI"), f"{stock.symbol} weekly, 5 years", 5),
        chart_png(daily, f"{stock.symbol} daily, 1 year", 1, sctr=sctr),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, help="report only the first N passing stocks")
    args = parser.parse_args()

    gemini_key = keyring.get_password(SERVICE, "gemini_api_key")
    if not gemini_key:
        sys.exit(f"No Gemini API key. Run: uv run keyring set {SERVICE} gemini_api_key")
    fmp_key = keyring.get_password(SERVICE, "fmp_api_key")
    if not fmp_key:
        print("No FMP API key stored; using Yahoo estimates only.")

    gemini = genai.Client(api_key=gemini_key)
    check_gemini(gemini)

    week_end = last_completed_friday(datetime.now(timezone.utc))
    print(f"Scanning week ending {week_end}")
    stocks = fetch_constituents()
    prices = download_daily([s.symbol for s in stocks], week_end)
    check_coverage(len(stocks), len(prices))
    passed, skipped = scan_all(stocks, prices, week_end)
    print(f"{len(passed)} of {len(stocks)} stocks passed")

    narrate = make_narrator(gemini)
    fmp = FmpClient(fmp_key) if fmp_key else None
    cache = Path("cache") / str(week_end)
    reports = []
    selected = passed[: args.limit]
    # Ranked against all scanned stocks; one year shown, so one year of ranks is enough
    sctr = sctr_rank({symbol: frame["Close"] for symbol, frame in prices.items()},
                     pd.Timestamp(week_end) - pd.DateOffset(years=1)) if selected else None
    for number, stock in enumerate(selected, start=1):
        print(f"[{number}/{len(selected)}] {stock.symbol}")
        try:
            reports.append(build_stock(stock, prices[stock.symbol], sctr[stock.symbol], cache, fmp, narrate))
        except Exception as error:
            print(f"  {stock.symbol}: left out of the report ({type(error).__name__}: {error})")
            skipped.append(f"{stock.symbol} (passed, but failed to render)")

    path = Path("reports") / f"equity-scan-{week_end}.html"
    path.parent.mkdir(exist_ok=True)
    path.write_text(render(week_end, reports, len(stocks), skipped), encoding="utf-8")
    print(f"Report: {path.resolve()}")
