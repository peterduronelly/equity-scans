# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Current state

Pre-implementation: the repository holds the spec, `intent.md`, and the implementation plan, `docs/superpowers/plans/2026-12-10-equity-scan-v01.md`. There is no code, build, lint or test tooling, and no git repository yet. No language or libraries have been chosen. Add the commands here once they exist.

`intent.md` is the source of truth for requirements; read it before designing or changing anything. Its section 10 invites questions, so ask about ambiguities instead of resolving them silently.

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
