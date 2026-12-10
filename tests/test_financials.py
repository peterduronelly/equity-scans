from datetime import date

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


# Row names Yahoo actually returned on 2026-12-10: no totals, EPS or share counts
SPARSE = pd.DataFrame({ENDS[0]: [200.0, 50.0, 20.0], ENDS[1]: [180.0, 40.0, 18.0]},
                      index=["Operating Revenue", "Normalized EBITDA", "Net Income"])


def balance(shares_2025, shares_2024):
    return pd.DataFrame({ENDS[0]: [shares_2025], ENDS[1]: [shares_2024]}, index=["Ordinary Shares Number"])


def test_falls_back_to_operating_revenue_and_normalized_ebitda():
    year = build_table(SPARSE, CASH, None, None)[1].values
    assert (year["sales"].amount, year["ebitda"].amount) == (200, 50)


def test_current_share_count_drives_derived_net_income():
    est = build_table(SPARSE, CASH, REV, EPS, shares_now=8.0)[2].values
    assert (est["net_income"].amount, est["net_income"].source) == (20, "derived")


def test_past_eps_from_balance_sheet_shares():
    eps = build_table(SPARSE, CASH, None, None, balance(10.0, 9.0), shares_now=10.0)[1].values["eps"]
    assert (eps.amount, eps.source) == (2.0, "derived")


def test_past_eps_omitted_when_share_count_is_for_another_share_class():
    # Berkshire: the balance sheet counts A-equivalent shares, the price is for B shares
    t = build_table(SPARSE, CASH, None, None, balance(0.01, 0.01), shares_now=10.0)
    assert t[1].values["eps"].amount is None


def test_estimates_move_on_a_year_when_the_new_year_is_reported_but_not_yet_in_statements():
    # Q4 of FY2026 is out, the annual statement still ends FY2025: Yahoo's "0y" is now FY2027
    t = build_table(INCOME, CASH, REV, EPS, last_quarter=date(2026, 12, 31))
    assert [y.label for y in t] == ["FY2024", "FY2025", "FY2027E", "FY2028E"]


def test_estimates_stay_put_while_the_current_year_is_still_running():
    t = build_table(INCOME, CASH, REV, EPS, last_quarter=date(2026, 9, 30))
    assert [y.label for y in t][2:] == ["FY2026E", "FY2027E"]
