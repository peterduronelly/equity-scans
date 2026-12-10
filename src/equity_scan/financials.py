"""Financial table: reported years and consensus estimates from Yahoo."""

from dataclasses import dataclass
from datetime import date, datetime, timezone

import pandas as pd
import yfinance as yf


@dataclass(frozen=True)
class Value:
    amount: float | None
    source: str = ""  # "yahoo", "fmp" or "derived"


@dataclass(frozen=True)
class Year:
    label: str
    end: date
    is_estimate: bool
    values: dict[str, Value]  # sales, ebitda, fcf, net_income, eps


def _cell(frame: pd.DataFrame | None, row, column) -> float | None:
    if frame is None or row not in frame.index or column not in frame.columns:
        return None
    value = frame.at[row, column]
    return None if pd.isna(value) else float(value)


def _value(amount: float | None, source: str = "yahoo") -> Value:
    return Value(amount, source) if amount is not None else Value(None)


def _first(frame: pd.DataFrame, rows: list[str], column) -> float | None:
    found = (_cell(frame, row, column) for row in rows)
    return next((v for v in found if v is not None), None)


def build_table(income: pd.DataFrame, cashflow: pd.DataFrame,
                revenue_est: pd.DataFrame | None, eps_est: pd.DataFrame | None,
                balance: pd.DataFrame | None = None, shares_now: float | None = None,
                last_quarter: date | None = None) -> list[Year]:
    """shares_now is the current share count in the units of the quoted share class.
    last_quarter is the end of the latest quarter the company has reported."""
    ends = sorted(c for c in income.columns if income[c].notna().any())[-4:]
    if not ends:
        return []

    years = []
    latest_diluted = None
    for end in ends:
        net = _cell(income, "Net Income", end)
        count = _cell(income, "Diluted Average Shares", end)
        latest_diluted = count or latest_diluted
        eps = Value(None)
        if net is not None and count:
            eps = Value(net / count, "yahoo")
        elif net is not None:
            year_end = _cell(balance, "Ordinary Shares Number", end)
            # A count far from today's is another share class or an unadjusted split
            if year_end and shares_now and 0.5 < year_end / shares_now < 2:
                eps = Value(net / year_end, "derived")
        years.append(Year(f"FY{end.year}", end.date(), False, {
            "sales": _value(_first(income, ["Total Revenue", "Operating Revenue"], end)),
            "ebitda": _value(_first(income, ["EBITDA", "Normalized EBITDA"], end)),
            "fcf": _value(_cell(cashflow, "Free Cash Flow", end)),
            "net_income": _value(net),
            "eps": eps,
        }))

    shares = shares_now or latest_diluted
    # Yahoo moves "0y" on as soon as results are out, but the annual statement follows
    # weeks later. A reported quarter about a year past the last statement shows that gap.
    unlisted = 1 if last_quarter and (last_quarter - ends[-1].date()).days > 330 else 0
    for offset, period in enumerate(["0y", "+1y"], start=1 + unlisted):
        end = ends[-1] + pd.DateOffset(years=offset)
        eps = _cell(eps_est, period, "avg")
        derived = eps * shares if eps is not None and shares else None
        years.append(Year(f"FY{end.year}E", end.date(), True, {
            "sales": _value(_cell(revenue_est, period, "avg")),
            "ebitda": Value(None),
            "fcf": Value(None),
            "net_income": _value(derived, "derived"),
            "eps": _value(eps),
        }))
    return years


def fetch_financials(symbol: str) -> list[Year]:
    ticker = yf.Ticker(symbol)

    def optional(name):
        try:
            return getattr(ticker, name)
        except Exception as error:  # Yahoo fails in many ways; a gap shows as n/a
            print(f"  {symbol}: no {name} ({type(error).__name__})")
            return None

    income, cashflow = optional("income_stmt"), optional("cashflow")
    if income is None:
        return []
    info = optional("info") or {}
    quarter = info.get("mostRecentQuarter")  # Unix time
    return build_table(income, cashflow, optional("revenue_estimate"), optional("earnings_estimate"),
                       optional("balance_sheet"), info.get("impliedSharesOutstanding"),
                       datetime.fromtimestamp(quarter, timezone.utc).date() if quarter else None)
