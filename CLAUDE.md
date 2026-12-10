# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```powershell
uv sync                                          # install
uv run pytest                                    # all tests (no network)
uv run pytest tests/test_scan.py -k rising       # one test
uv run equity-scan --limit 3                     # quick end-to-end run (live APIs)
uv run equity-scan                               # full run, writes reports/
```

API keys come from Windows Credential Manager (`uv run keyring set equity-scan gemini_api_key`, same for `fmp_api_key`). This folder syncs to OneDrive, so never put a key in a file.

`intent.md` is the source of truth for requirements; read it before changing behavior. The v0.1 plan is `docs/superpowers/plans/2026-12-10-equity-scan-v01.md`.

## Code layout

`src/equity_scan/main.py` runs the pipeline: `universe` (Wikipedia) → `prices` (yfinance daily, cut at the last completed Friday) → `scan` (uses `indicators`) → per passing stock `financials` (Yahoo) with `fmp` merged over it, `narrative` (Gemini) and `charts` → `report` (`template.html`). A failure in one stock's financials or text must leave a gap in the report, not stop the run.

Yahoo's statement rows vary: as of December 2026 there is no `Total Revenue`, `EBITDA` or share count, so `financials.py` falls back to `Operating Revenue`, `Normalized EBITDA` and `impliedSharesOutstanding`.

## What is being built

A weekly technical scan of S&P 500 common stocks that writes an HTML report for an investor with financial training. The report supports human decisions and should be a quick read on the basics.

Pipeline:

1. **Universe**: current S&P 500 constituents, with no further filters.
2. **Price data**: downloaded using standard libraries.
3. **Scan**: technical criteria only (section 4). A stock must be reported if it passes.
4. **Enrichment**, for passing stocks: name, sector, last close, financials (past 4 years plus current and next year consensus), and LLM-written text (company description, then story, prospects and risks in at most two paragraphs).
5. **Charts**: per stock, a 20-year monthly and a 5-year weekly bar chart (section 5).
6. **Report**: one HTML file in `reports/`, stocks in alphabetical order. No email sending.

## Platform and constraints

- v0.1, the current target, runs manually on this Windows laptop. v1.0 will run on Google Cloud Platform on a schedule (Saturdays 12:00 CET). Do not build the v1.0 parts yet.
- The LLM is either a cheaper Gemini model (Google AI Studio API key) or Claude, whichever costs less.
- Use the latest weekly close.
- Do not add risk commentary beyond what is in each company's story.

## Spec points that affect implementation

- The scan mixes timeframes: a 50-day SMA on daily closes, plus 21-week and 42-week SMAs and a MACD histogram on weekly data. Section 7 mentions only weekly and monthly closes, but daily data is needed too.
- Price data and financials come from `yfinance`; analyst estimates come from FMP first, then `yfinance`. The LLM is called with the user's Google AI Studio API key.
- Price channels follow the [StockCharts definition](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-overlays/price-channels). They need highs and lows, as do the bar charts, so closes alone are not enough.
- Chart indicators need warm-up history before the visible window (for example, 42 months before the 20-year monthly chart begins).
