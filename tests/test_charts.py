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
