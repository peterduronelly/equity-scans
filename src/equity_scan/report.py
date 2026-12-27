"""Render the scan result as one self-contained HTML file."""

import base64
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from equity_scan.financials import Value, Year
from equity_scan.narrative import Narrative
from equity_scan.universe import Stock

ROWS = [("sales", "Sales ($bn)"), ("ebitda", "EBITDA ($bn)"), ("fcf", "Free cash flow ($bn)"),
        ("net_income", "Net income ($bn)"), ("eps", "EPS ($)")]
MARKS = {"yahoo": "Y", "fmp": "F", "derived": "D"}


@dataclass(frozen=True)
class StockReport:
    stock: Stock
    last_close: float
    table: list[Year]
    narrative: Narrative | None
    monthly_png: bytes
    weekly_png: bytes
    daily_png: bytes


def _number(key: str, value: Value) -> str:
    if value.amount is None:
        return "n/a"
    return f"{value.amount:,.2f}" if key == "eps" else f"{value.amount / 1e9:,.2f}"


def _mark(year: Year, value: Value) -> str:
    # Reported figures from Yahoo need no mark; estimates and calculated figures do
    if value.amount is None or not (year.is_estimate or value.source == "derived"):
        return ""
    return MARKS[value.source]


def render(week_end: date, stocks: list[StockReport], scanned: int, skipped: list[str]) -> str:
    env = Environment(loader=FileSystemLoader(Path(__file__).parent), autoescape=True)
    env.filters["base64"] = lambda data: base64.b64encode(data).decode("ascii")
    env.globals.update(number=_number, mark=_mark, rows=ROWS)
    return env.get_template("template.html").render(
        week_end=week_end,
        stocks=sorted(stocks, key=lambda s: s.stock.symbol),
        scanned=scanned,
        skipped=skipped,
    )
