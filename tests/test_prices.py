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
