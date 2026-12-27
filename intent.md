# Intent: Equity Scans

Populate each section below. Delete any section that does not apply, and mark unknowns as `TBD` rather than leaving them blank.

## 1. Purpose

The scans support human decision making. The result will be read by a human.

## 2. Scope of the universe
<!-- Which equities are scanned? -->
- Markets / exchanges: target univers is the stocks in the S&P 500 index.
- Included asset types: common stocks only.
- No other exclusion or filter.

## 3. Schedule
<!-- When do scans run, and how often? -->
- Frequency: weekly.
- Run time and time zone: on Saturdays at 12:PM CET.
- Start on December 5, 2026. No end date.

## 4. Scan criteria
<!-- What does the scan look for? Be specific about thresholds and data sources. -->
- Technicals only
- Last daily close in the week > 50-day simple moving average (SMA)
- 21-week SMA > previous week's 21-week SMA
- 21-week SMA > 42-week SMA
- Weekly MACD Histogram(12,26,9) > 0
- Last week's weekly MACD Histogram(12,26,9) > 2 weeks ago weekly MACD Histogram(12,26,9)

## 5. Report output
<!-- What should the detailed report contain and look like? -->
- Format: a HTML file

### Required sections:

- A short summary for each ticker in alphabetical order
- The content of the summary sections:
  - Ticker, name, sector, last closing price.
  - Description of the company and its business.
  - The short description of what is the story in the company, what are the prospects and the risks. (Two paragraphs max.)
  - Table of financials: sales, EBITDA, free cash flow, net income: past 4 years + current and next year consensus estimate
  - A monthly bar chart with the following chart elements:
    - Overlay: 21-period proce channels (see documentation: <https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-overlays/price-channels>)
    - Overlay: 42-period simple moving average
    - Above: RSI(14)
    - Below: MACD(12,26,9) lines and histogram
    - Lookback period: 20 years
  - A weekly bar chart with the following chart elements:
    - Overlay: 21-period proce channels (see documentation: <https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-overlays/price-channels>)
    - Overlay: 42-period simple moving average
    - Above: RSI(14)
    - Below: MACD(12,26,9) lines and histogram
    - Lookback period: 5 years
  - A daily bar chart with the same elements as the weekly chart, plus above them the StockCharts Technical Rank (SCTR, <https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/stockcharts-technical-rank-sctr>), ranked against the scanned S&P 500 stocks; lookback period: 1 year
    - Include all stocks which have been filtered by the scan in the  report

## 6. Delivery and audience

- Who reads the report: an investor with financial education and practice.
- Where it should appear: an HTML file saved in the `reports/` subdirectory. No email sending.
- Level of detail: a quick report on the basics

## 7. Tools and platform

- The solution can use standard libraries to download historical data. Calculate the technical indicators from weekly and monthly closing prices.
- Use llm service for the description of the company and its business, the story, the prospects and the risks. This can be a cheaper Gemini model through an api key to Google AI Studio or Claude, whichever is financially optimal.
- Financial data: `yfinance`; analyst estimates from the FMP API (free tier, 250 calls per day), falling back to `yfinance` where FMP has no data.
- Platform: version 0.1: it should run on this laptop manually; version 1.0 will be run on Google Cloud Platform. Go for the v0.1 now.

## 8. Constraints and standards

- Must avoid: no need to highlight risks beyond what is included in the short story in the companies
- Use latest weekly close.

## 9. Success criteria
<!-- How will you know the scans are working? -->
- A HTML report saved in the `reports/` subdirectory.

## 10. Open questions

- Ask your questions.
