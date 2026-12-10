# Equity Scan v0.1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One manual command scans the S&P 500 and writes an HTML report of the passing stocks to `reports/`.

**Architecture:** A single Python package run as a linear pipeline: constituents → daily prices → scan → per-stock financials, LLM text and charts → one self-contained HTML file. Weekly and monthly bars are resampled from daily data. Slow or quota-limited responses are cached on disk so a rerun is cheap.

**Tech Stack:** Python 3.14, `uv`, pandas, yfinance, requests, lxml, matplotlib, Jinja2, google-genai, keyring, pytest.

**Spec:** `intent.md`

## Approaches considered

| Approach | Trade-off | Verdict |
|---|---|---|
| Python script pipeline | Deterministic, testable, moves to a GCP scheduled job unchanged | **Chosen** |
| LLM agent that gathers data and writes the report | Less code, but numbers can be wrong and runs are not repeatable | Rejected |
| Notebook | Quick to explore, awkward to test and to schedule later | Rejected |

## Global Constraints

- Universe: S&P 500 constituents, common stocks only, no other filter.
- Scan rules, all strict `>`, on the latest **completed** week: daily close > 50-day SMA; 21-week SMA > previous week's 21-week SMA; 21-week SMA > 42-week SMA; weekly MACD(12,26,9) histogram > 0; that histogram > the previous week's.
- Report: one HTML file at `reports/equity-scan-<week-end YYYY-MM-DD>.html`, every passing stock, alphabetical by ticker. No email.
- Per stock: ticker, name, sector, last close; business description; story with prospects and risks in at most 2 paragraphs; financials (sales, EBITDA, free cash flow, net income, EPS) for the past 4 years plus current and next year consensus; monthly chart (20 years); weekly chart (5 years).
- Both charts: OHLC bars, 21-period price channels and 42-period SMA overlaid, RSI(14) above, MACD(12,26,9) lines and histogram below.
- No risk commentary outside the story.
- Missing data shows as `n/a`. The LLM never supplies a number for the financial table.
- Secrets live in Windows Credential Manager (`keyring` service `equity-scan`, names `gemini_api_key`, `fmp_api_key`). Never in a file, log or error message: this folder syncs to OneDrive.
- LLM model: `gemini-3.5-flash-lite`, a single constant.
- FMP: at most 250 calls per day.
- Outbound requests carry no personal details; User-Agent is `equity-scan/0.1`.
- v0.1 only. No scheduler, no cloud code.

## Review Focus

1. Run mid-week or Friday before the US close: the unfinished week must not be scanned (Task 3).
2. Yahoo rate-limits the bulk download: abort with a clear message rather than report on a partial universe (Task 3).
3. A recently listed stock with too little history: listed as skipped, no crash (Task 4).
4. A company with missing line items or fewer than 4 years: `n/a` cells, report still produced (Task 5).
5. FMP refuses a symbol or the daily quota runs out: fall back to Yahoo, and the API key never appears in output (Task 6).

## File structure

```
pyproject.toml
src/equity_scan/
  universe.py    S&P 500 constituents
  indicators.py  pure indicator math
  prices.py      download, completed-week cutoff, resampling
  scan.py        the five rules
  financials.py  Yahoo actuals and estimates, the financial table types
  fmp.py         FMP estimates and merge into the table
  narrative.py   Gemini description and story
  charts.py      chart PNGs
  report.py      HTML rendering (+ template.html)
  main.py        CLI, secrets, caching, orchestration
tests/           one test file per module
reports/         output (git-ignored)
cache/           cached API responses (git-ignored)
```

Unit tests never touch the network. Run all: `uv run pytest`. Run one: `uv run pytest tests/test_scan.py::test_rising_series_passes_all_rules -v`.

---

### Task 1: Project setup and universe

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `src/equity_scan/__init__.py`, `src/equity_scan/universe.py`
- Test: `tests/test_universe.py`

**Interfaces:**
- Produces: `Stock(symbol: str, name: str, sector: str)` (frozen dataclass); `parse_constituents(html: str) -> list[Stock]`; `fetch_constituents() -> list[Stock]`.

- [ ] **Step 1:** `git init`. Create `pyproject.toml` (package `equity-scan`, `requires-python = ">=3.14"`, src layout with a build backend, script `equity-scan = "equity_scan.main:main"`, dependencies from Tech Stack, pytest as dev dependency, `[tool.uv] link-mode = "copy"` because of OneDrive). `.gitignore`: `.venv/`, `__pycache__/`, `reports/`, `cache/`. Run `uv sync`; expected: exit 0.
- [ ] **Step 2: Write the failing test**

```python
from equity_scan.universe import Stock, parse_constituents

HTML = """<table id="constituents"><tr><th>Symbol</th><th>Security</th><th>GICS Sector</th></tr>
<tr><td>MSFT</td><td>Microsoft</td><td>Information Technology</td></tr>
<tr><td>BRK.B</td><td>Berkshire Hathaway</td><td>Financials</td></tr></table>"""

def test_parses_sorts_and_converts_to_yahoo_symbols():
    assert parse_constituents(HTML) == [
        Stock("BRK-B", "Berkshire Hathaway", "Financials"),
        Stock("MSFT", "Microsoft", "Information Technology"),
    ]
```

- [ ] **Step 3:** Run `uv run pytest tests/test_universe.py -v`; expected: FAIL (import error).
- [ ] **Step 4:** Implement both functions. Source: `https://en.wikipedia.org/wiki/List_of_S%26P_500_companies`, via `pd.read_html(io.StringIO(html), attrs={"id": "constituents"})`. `fetch_constituents` raises `RuntimeError` if it gets fewer than 450 rows.
- [ ] **Step 5:** Run the test; expected: PASS.
- [ ] **Step 6:** Commit: `feat: project setup and S&P 500 universe`.

### Task 2: Indicators

**Files:**
- Create: `src/equity_scan/indicators.py`
- Test: `tests/test_indicators.py`

**Interfaces:**
- Produces: `sma(s: pd.Series, n: int) -> pd.Series`; `rsi(close: pd.Series, n: int = 14) -> pd.Series`; `macd(close: pd.Series) -> pd.DataFrame` (columns `macd`, `signal`, `hist`); `price_channels(high: pd.Series, low: pd.Series, n: int = 21) -> pd.DataFrame` (columns `upper`, `lower`, `center`).

- [ ] **Step 1: Write the failing tests**

```python
import pandas as pd
from equity_scan.indicators import sma, rsi, macd, price_channels

def test_sma():
    out = sma(pd.Series([1.0, 2, 3, 4]), 3)
    assert out.isna().tolist() == [True, True, False, False]
    assert out.iloc[-1] == 3.0

def test_rsi_extremes():
    assert rsi(pd.Series(range(1, 40), dtype=float)).iloc[-1] == 100
    assert rsi(pd.Series(range(40, 1, -1), dtype=float)).iloc[-1] == 0

def test_macd_of_flat_series_is_zero():
    last = macd(pd.Series([50.0] * 60)).iloc[-1]
    assert (last["macd"], last["signal"], last["hist"]) == (0, 0, 0)

def test_price_channels_exclude_current_bar():
    s = pd.Series(range(1, 26), dtype=float)
    ch = price_channels(s, s)
    assert pd.isna(ch["upper"].iloc[20])
    assert (ch["upper"].iloc[21], ch["lower"].iloc[21], ch["center"].iloc[21]) == (21, 1, 11)
```

- [ ] **Step 2:** Run `uv run pytest tests/test_indicators.py -v`; expected: FAIL.
- [ ] **Step 3:** Implement. RSI uses Wilder smoothing (`ewm(alpha=1/n, adjust=False, min_periods=n)`); MACD uses `ewm(span=..., adjust=False)` with 12/26/9; channels are the rolling max/min shifted by one bar.
- [ ] **Step 4:** Run the tests; expected: PASS.
- [ ] **Step 5:** Commit: `feat: technical indicators`.

### Task 3: Prices

**Files:**
- Create: `src/equity_scan/prices.py`
- Test: `tests/test_prices.py`

**Interfaces:**
- Produces: `last_completed_friday(now: datetime) -> date` (`now` is timezone-aware); `resample(daily: pd.DataFrame, rule: str) -> pd.DataFrame` (rule `"W-FRI"` or `"ME"`; columns `Open High Low Close`); `download_daily(symbols: list[str], end: date) -> dict[str, pd.DataFrame]` (omits symbols with no data; data up to and including `end`); `check_coverage(requested: int, received: int) -> None`.

- [ ] **Step 1: Write the failing tests**

```python
from datetime import date, datetime
from zoneinfo import ZoneInfo
import pandas as pd
import pytest
from equity_scan.prices import last_completed_friday, resample, check_coverage

NY = ZoneInfo("America/New_York")

@pytest.mark.parametrize("now, expected", [
    (datetime(2026, 12, 10, 12, tzinfo=NY), date(2026, 12, 4)),   # Thursday
    (datetime(2026, 12, 11, 15, tzinfo=NY), date(2026, 12, 4)),   # Friday, market open
    (datetime(2026, 12, 11, 18, tzinfo=NY), date(2026, 12, 11)),  # Friday, after close
    (datetime(2026, 12, 12, 12, tzinfo=ZoneInfo("Europe/Berlin")), date(2026, 12, 11)),
])
def test_last_completed_friday(now, expected):
    assert last_completed_friday(now) == expected

def test_weekly_resample():
    idx = pd.bdate_range("2026-11-30", "2026-12-04")
    daily = pd.DataFrame({"Open": [1, 2, 3, 4, 5], "High": [5, 9, 6, 7, 8],
                          "Low": [1, 2, 0.5, 3, 4], "Close": [2, 3, 4, 5, 6]}, index=idx)
    assert resample(daily, "W-FRI").iloc[0].tolist() == [1, 9, 0.5, 6]

def test_partial_download_aborts():
    check_coverage(500, 460)
    with pytest.raises(RuntimeError, match="rate limit"):
        check_coverage(500, 440)
```

- [ ] **Step 2:** Run `uv run pytest tests/test_prices.py -v`; expected: FAIL.
- [ ] **Step 3:** Implement. A Friday counts as complete from 17:00 New York time. `download_daily` uses `yf.download(..., auto_adjust=True, group_by="ticker")` starting 25 years before `end` (20-year chart plus 42-month warm-up). `check_coverage` raises when more than 10% are missing.
- [ ] **Step 4:** Run the tests; expected: PASS.
- [ ] **Step 5:** Live check: `uv run python -c "from datetime import date; from equity_scan.prices import download_daily; d = download_daily(['AAPL','BRK-B'], date(2026,12,4)); print({k:(len(v), v.index[-1]) for k,v in d.items()})"`; expected: both symbols, about 6,000 rows, last date 2026-12-04.
- [ ] **Step 6:** Commit: `feat: price download and resampling`.

### Task 4: Scan

**Files:**
- Create: `src/equity_scan/scan.py`
- Test: `tests/test_scan.py`

**Interfaces:**
- Consumes: `sma`, `macd` (Task 2); `resample` (Task 3).
- Produces: `evaluate(daily: pd.DataFrame) -> dict[str, bool] | None` with keys `close_above_sma50d`, `sma21w_rising`, `sma21w_above_sma42w`, `macd_hist_positive`, `macd_hist_rising`; `None` means fewer than 43 weekly bars. `passes(result: dict[str, bool]) -> bool`.

- [ ] **Step 1: Write the failing tests**

```python
import pandas as pd
from equity_scan.scan import evaluate, passes

def frame(factor, days=400):
    idx = pd.bdate_range(end="2026-12-04", periods=days)
    close = pd.Series([100 * factor**i for i in range(days)], index=idx)
    return pd.DataFrame({"Open": close, "High": close, "Low": close, "Close": close})

def test_rising_series_passes_all_rules():
    result = evaluate(frame(1.003))
    assert len(result) == 5 and all(result.values())
    assert passes(result)

def test_falling_series_fails():
    result = evaluate(frame(0.997))
    assert not result["close_above_sma50d"]
    assert not result["sma21w_rising"]
    assert not result["sma21w_above_sma42w"]
    assert not passes(result)

def test_flat_series_fails_because_comparisons_are_strict():
    assert not any(evaluate(frame(1.0)).values())

def test_short_history_is_not_evaluated():
    assert evaluate(frame(1.003, days=100)) is None
```

- [ ] **Step 2:** Run `uv run pytest tests/test_scan.py -v`; expected: FAIL.
- [ ] **Step 3:** Implement per the rules in Global Constraints.
- [ ] **Step 4:** Run the tests; expected: PASS.
- [ ] **Step 5:** Commit: `feat: weekly scan rules`.

### Task 5: Financials from Yahoo

**Files:**
- Create: `src/equity_scan/financials.py`
- Test: `tests/test_financials.py`

**Interfaces:**
- Produces:
  - `Value(amount: float | None, source: str = "")` with source `"yahoo"`, `"fmp"` or `"derived"`.
  - `Year(label: str, end: date, is_estimate: bool, values: dict[str, Value])`; `values` always has keys `sales`, `ebitda`, `fcf`, `net_income`, `eps`.
  - `build_table(income: pd.DataFrame, cashflow: pd.DataFrame, revenue_est: pd.DataFrame | None, eps_est: pd.DataFrame | None) -> list[Year]`: up to 4 actual years oldest first, then 2 estimate years.
  - `fetch_financials(symbol: str) -> list[Year]` (empty list if Yahoo has nothing).

- [ ] **Step 1: Write the failing tests**

```python
import pandas as pd
from equity_scan.financials import build_table

ENDS = [pd.Timestamp("2025-12-31"), pd.Timestamp("2024-12-31")]
INCOME = pd.DataFrame({ENDS[0]: [200.0, 50.0, 20.0, 10.0], ENDS[1]: [180.0, float("nan"), 18.0, 10.0]},
                      index=["Total Revenue", "EBITDA", "Net Income", "Diluted Average Shares"])
CASH = pd.DataFrame({ENDS[0]: [15.0]}, index=["Free Cash Flow"])
REV = pd.DataFrame({"avg": [220.0, 240.0]}, index=["0y", "+1y"])
EPS = pd.DataFrame({"avg": [2.5, 3.0]}, index=["0y", "+1y"])

def test_actuals_oldest_first_then_two_estimates():
    t = build_table(INCOME, CASH, REV, EPS)
    assert [y.label for y in t] == ["FY2024", "FY2025", "FY2026E", "FY2027E"]
    assert t[1].values["sales"].amount == 200
    assert t[1].values["eps"].amount == 2.0          # net income / diluted shares

def test_missing_values_are_none():
    t = build_table(INCOME, CASH, REV, EPS)
    assert t[0].values["ebitda"].amount is None      # NaN
    assert t[0].values["fcf"].amount is None         # year absent from cash flow

def test_estimates_and_derived_net_income():
    est = build_table(INCOME, CASH, REV, EPS)[2].values
    assert (est["sales"].amount, est["eps"].amount) == (220, 2.5)
    assert (est["net_income"].amount, est["net_income"].source) == (25, "derived")
    assert est["ebitda"].amount is None and est["fcf"].amount is None

def test_no_estimates_still_gives_columns():
    t = build_table(INCOME, CASH, None, None)
    assert len(t) == 4 and t[3].values["sales"].amount is None

def test_nothing_from_yahoo_gives_empty_table():
    assert build_table(pd.DataFrame(), pd.DataFrame(), None, None) == []
```

- [ ] **Step 2:** Run `uv run pytest tests/test_financials.py -v`; expected: FAIL.
- [ ] **Step 3:** Implement. `fetch_financials` reads `Ticker.income_stmt`, `.cashflow`, `.revenue_estimate`, `.earnings_estimate`. Derived net income = EPS estimate × latest diluted average shares.
- [ ] **Step 4:** Run the tests; expected: PASS.
- [ ] **Step 5:** Live check: print `fetch_financials("MSFT")`; expected: 4 actual and 2 estimate years with non-empty sales.
- [ ] **Step 6:** Commit: `feat: financial table from Yahoo`.

### Task 6: FMP estimates

**Files:**
- Create: `src/equity_scan/fmp.py`
- Test: `tests/test_fmp.py`

**Interfaces:**
- Consumes: `Year`, `Value` (Task 5).
- Produces: `FmpClient(api_key: str, get=requests.get)` with `estimates(symbol: str) -> list[dict] | None` (`None` = not available); `merge(table: list[Year], records: list[dict] | None) -> list[Year]`.

Third-party sources say the free plan serves estimates for only 87 sample symbols, so `None` is the normal case for most stocks. The JSON field names below are unverified: Step 1 confirms them.

- [ ] **Step 1: Probe the live API.** With the key read from keyring, call `GET https://financialmodelingprep.com/stable/analyst-estimates?symbol=<S>&period=annual&limit=10&apikey=<key>` for `AAPL` and for one small S&P 500 name (e.g. `POOL`). Print status codes and bodies, never the URL. Expected: AAPL returns a list with `date`, `revenueAvg`, `ebitdaAvg`, `netIncomeAvg`, `epsAvg`. If the names differ, use the real ones in the code and tests. Tell the user what the second symbol returned.
- [ ] **Step 2: Write the failing tests**

```python
from datetime import date
from equity_scan.financials import Value, Year
from equity_scan.fmp import FmpClient, merge

KEYS = ["sales", "ebitda", "fcf", "net_income", "eps"]

def year(y, est, **vals):
    return Year(f"FY{y}{'E' if est else ''}", date(y, 12, 31), est,
                {k: vals.get(k, Value(None)) for k in KEYS})

class Resp:
    def __init__(self, status, body=None): self.status_code, self._body = status, body
    def json(self): return self._body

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
```

- [ ] **Step 3:** Run `uv run pytest tests/test_fmp.py -v`; expected: FAIL.
- [ ] **Step 4:** Implement. Match an FMP record to an estimate year when their `date` values are within 31 days. Stop after 250 calls or the first 429. Log only symbol and status code or exception type.
- [ ] **Step 5:** Run the tests; expected: PASS.
- [ ] **Step 6:** Commit: `feat: FMP analyst estimates with Yahoo fallback`.

### Task 7: Description and story

**Files:**
- Create: `src/equity_scan/narrative.py`
- Test: `tests/test_narrative.py`

**Interfaces:**
- Consumes: `Stock` (Task 1).
- Produces: `Narrative(description: str, story: list[str])`; `build_prompt(stock: Stock, summary: str, headlines: list[str]) -> str`; `write_narrative(client, stock, summary, headlines) -> Narrative | None` (`client` is a `google.genai.Client`).

The model's own knowledge is dated, so the prompt supplies Yahoo's business summary (`Ticker.info["longBusinessSummary"]`) and recent headlines (`Ticker.news`).

- [ ] **Step 1: Write the failing tests**

```python
from types import SimpleNamespace
from equity_scan.narrative import build_prompt, write_narrative
from equity_scan.universe import Stock

S = Stock("MSFT", "Microsoft", "Information Technology")

def client(fn):
    return SimpleNamespace(models=SimpleNamespace(generate_content=fn))

def test_prompt_contains_source_material():
    p = build_prompt(S, "Makes software.", ["Cloud revenue jumps"])
    assert all(x in p for x in ["Microsoft", "MSFT", "Makes software.", "Cloud revenue jumps"])

def test_story_is_capped_at_two_paragraphs():
    reply = SimpleNamespace(text='{"description": "d", "story": ["a", "b", "c"]}')
    assert write_narrative(client(lambda **k: reply), S, "", []).story == ["a", "b"]

def test_failure_returns_none():
    def boom(**k): raise RuntimeError("quota")
    assert write_narrative(client(boom), S, "", []) is None
```

- [ ] **Step 2:** Run `uv run pytest tests/test_narrative.py -v`; expected: FAIL.
- [ ] **Step 3:** Implement with `MODEL = "gemini-3.5-flash-lite"` and JSON response output. The prompt asks for a business description and at most two paragraphs on the story, prospects and risks, for a financially trained reader, based on the supplied material, with no investment recommendation. Retry rate-limit errors 3 times with backoff before returning `None`; set the backoff so the test with `RuntimeError` does not sleep.
- [ ] **Step 4:** Run the tests; expected: PASS.
- [ ] **Step 5:** Commit: `feat: Gemini company narrative`.

### Task 8: Charts

**Files:**
- Create: `src/equity_scan/charts.py`
- Test: `tests/test_charts.py`

**Interfaces:**
- Consumes: Task 2 indicators; `resample` (Task 3).
- Produces: `chart_png(bars: pd.DataFrame, title: str, years: int, log_scale: bool = False) -> bytes`.

- [ ] **Step 1: Write the failing tests**

```python
import pandas as pd
import pytest
from equity_scan.charts import chart_png

def bars(n):
    idx = pd.date_range(end="2026-12-04", periods=n, freq="W-FRI")
    c = pd.Series(range(10, 10 + n), index=idx, dtype=float)
    return pd.DataFrame({"Open": c, "High": c + 1, "Low": c - 1, "Close": c})

@pytest.mark.parametrize("n", [300, 50, 10])  # full, short, shorter than every indicator
def test_returns_png(n):
    assert chart_png(bars(n), "T weekly", years=5).startswith(b"\x89PNG")
```

- [ ] **Step 2:** Run `uv run pytest tests/test_charts.py -v`; expected: FAIL.
- [ ] **Step 3:** Implement with matplotlib (`Agg`): three stacked panels sharing the x axis (RSI with 30/70 lines; OHLC bars with channels and SMA42; MACD, signal, histogram). Compute indicators on the full history, then cut to the last `years`. About 10×7 inches at 90 dpi. Close each figure.
- [ ] **Step 4:** Run the tests; expected: PASS.
- [ ] **Step 5:** Save a real AAPL monthly (`years=20, log_scale=True`) and weekly (`years=5`) chart to the scratch area, look at both, and compare the last RSI, MACD and SMA values with StockCharts.
- [ ] **Step 6:** Commit: `feat: monthly and weekly charts`.

### Task 9: Report, command line, end-to-end run

**Files:**
- Create: `src/equity_scan/report.py`, `src/equity_scan/template.html`, `src/equity_scan/main.py`, `README.md`
- Modify: `CLAUDE.md` ("Current state": add setup, test and run commands and the module list)
- Test: `tests/test_report.py`

**Interfaces:**
- Consumes: everything above.
- Produces: `StockReport(stock: Stock, last_close: float, table: list[Year], narrative: Narrative | None, monthly_png: bytes, weekly_png: bytes)`; `render(week_end: date, stocks: list[StockReport], scanned: int, skipped: list[str]) -> str`; `main() -> None`.

- [ ] **Step 1: Write the failing tests**

```python
from datetime import date
from equity_scan.report import StockReport, render
from equity_scan.universe import Stock

def item(sym, name="N"):
    return StockReport(Stock(sym, name, "Tech"), 12.5, [], None, b"png", b"png")

def test_alphabetical_with_placeholders():
    html = render(date(2026, 12, 4), [item("ZTS"), item("AAPL")], 503, ["NEWCO"])
    assert html.index('id="AAPL"') < html.index('id="ZTS"')
    assert "Summary unavailable" in html and "n/a" in html
    assert "NEWCO" in html and "12.50" in html

def test_text_is_escaped():
    assert "<script>" not in render(date(2026, 12, 4), [item("A", "<script>")], 1, [])

def test_no_passing_stocks():
    assert "No stocks passed" in render(date(2026, 12, 4), [], 503, [])
```

- [ ] **Step 2:** Run `uv run pytest tests/test_report.py -v`; expected: FAIL.
- [ ] **Step 3:** Implement `render` with Jinja2 (autoescape on). Single self-contained file, images as base64 data URIs. Header: week end, number scanned and passed, skipped tickers. Then a linked ticker index and one section per stock. Money in billions, EPS to 2 decimals; estimate cells marked with their source and a legend ("derived" = EPS × share count); narrative labelled as AI-generated.
- [ ] **Step 4:** Run the tests; expected: PASS.
- [ ] **Step 5:** Implement `main` with one option, `--limit N` (report only the first N passing stocks). It reads both keys from keyring and exits with the `keyring set` command to run if the Gemini key is missing (a missing FMP key just means Yahoo only). Cache FMP records and narratives as JSON under `cache/<week_end>/`; failures are not cached. A failure on one stock is logged and does not stop the run.
- [ ] **Step 6:** Write `README.md`: `uv sync`; `uv run keyring set equity-scan gemini_api_key`; `uv run keyring set equity-scan fmp_api_key`; `uv run equity-scan`. Update `CLAUDE.md`.
- [ ] **Step 7:** Ask the user to store the keys if not done, then run `uv run equity-scan --limit 3`; expected: a report path is printed and the file shows 3 stocks with text, tables and charts.
- [ ] **Step 8:** Run `uv run equity-scan` in full; expected: exit 0, all passing stocks present. Report the count, run time and file size. Run `uv run pytest`; expected: all pass.
- [ ] **Step 9:** Commit: `feat: HTML report and command line`.
