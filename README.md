# Equity Scan

Scans the S&P 500 on weekly technicals and writes an HTML report of the stocks that pass. The rules and report contents are specified in `intent.md`.

## Setup (once)

```powershell
uv sync
uv run keyring set equity-scan gemini_api_key   # Google AI Studio key, required
uv run keyring set equity-scan fmp_api_key      # Financial Modeling Prep key, optional
```

Each `keyring set` command prompts for the key and stores it in Windows Credential Manager.

## Run

Run from this folder:

```powershell
uv run equity-scan             # full report
uv run equity-scan --limit 3   # quick check with the first 3 passing stocks
```

The report is saved to `reports/equity-scan-<week ending date>.html`. A full run takes several minutes.

It always scans the latest completed week (a week completes on Friday at 17:00 New York time).

Company texts and FMP responses are cached under `cache/<week ending date>/`. Delete that folder to fetch them again.
