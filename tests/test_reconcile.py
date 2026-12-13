"""FIPS reconciliation tests. Synthetic crash rows, real boundaries/ files."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import county_stats as cs  # noqa: E402


@pytest.fixture(scope="module")
def data():
    return cs.load_county_data()


def crashes(rows):
    """rows: list of (STATE, COUNTY, YEAR); floats like the real cache."""
    return pd.DataFrame(rows, columns=["STATE", "COUNTY", "YEAR"]).astype(
        {"STATE": float, "COUNTY": float})


def cat_of(data, rows, ct_years=None):
    a = cs.assign_units(crashes(rows), data, ct_years)
    return list(zip(a.UNIT, a.CATEGORY))


def test_direct_match(data):
    assert cat_of(data, [(6, 37, 2020)]) == [("06037", "matched")]


@pytest.mark.parametrize("st,co,unit", [
    (2, 270, "02158"),   # Wade Hampton -> Kusilvak
    (46, 113, "46102"),  # Shannon -> Oglala Lakota
    (51, 515, "51019"),  # Bedford city -> Bedford County
    (51, 560, "51005"),  # Clifton Forge -> Alleghany
    (2, 63, "02261"),    # Chugach -> merged Valdez-Cordova unit
    (2, 66, "02261"),    # Copper River -> merged Valdez-Cordova unit
])
def test_verified_recodes(data, st, co, unit):
    assert cat_of(data, [(st, co, 2010)]) == [(unit, "recoded")]


def test_02261_itself_matches(data):
    assert cat_of(data, [(2, 261, 2005)]) == [("02261", "matched")]


@pytest.mark.parametrize("co", [201, 232, 280])
def test_split_alaska_codes_dropped(data, co):
    assert cat_of(data, [(2, co, 2005)]) == [(None, "split_code")]


@pytest.mark.parametrize("co", [0, 997, 998, 999])
def test_unknown_county_dropped(data, co):
    assert cat_of(data, [(6, co, 2015)]) == [(None, "unknown_county")]


def test_missing_values(data):
    out = cat_of(data, [(np.nan, 37, 2015), (6, np.nan, 2015)])
    assert out == [(None, "missing_state"), (None, "unknown_county")]


def test_outside_50_dc(data):
    assert cat_of(data, [(72, 1, 2015)]) == [(None, "outside_50_dc")]


def test_unmatched_code_is_reported_not_guessed(data):
    assert cat_of(data, [(6, 555, 2015)]) == [(None, "unmatched")]


def test_ct_region_years_drop_all_ct_that_year(data):
    rows = [(9, 1, 2021), (9, 110, 2022), (9, 1, 2022), (9, 3, 2023)]
    df = crashes(rows)
    ct_years = cs.ct_region_years(df, data)
    assert ct_years == {2022}
    out = list(zip(*cs.assign_units(df, data, ct_years)[["UNIT", "CATEGORY"]].values.T))
    assert out == [("09001", "matched"), (None, "ct_planning_region"),
                   (None, "ct_year_excluded"), ("09003", "matched")]


def test_ct_rule_fixed_by_full_cache_not_selection(data):
    # selection has no region code, but full cache says 2022 is a region year
    out = cat_of(data, [(9, 1, 2022)], ct_years={2022})
    assert out == [(None, "ct_year_excluded")]


def test_summary_shares_add_up(data):
    rows = [(6, 37, 2020)] * 90 + [(6, 999, 2020)] * 6 + [(2, 270, 2010)] * 4
    s = cs.reconciliation_summary(crashes(rows), data, set())
    assert s["total"] == 100 and s["dropped"] == 6 and s["recoded"] == 4
    assert s["dropped_share"] == pytest.approx(0.06)
    assert s["table"].CRASHES.sum() == 100


def test_table_lists_codes_years(data):
    rows = [(2, 270, y) for y in (2001, 2002, 2003, 2007)] + [(6, 37, 2020)]
    t = cs.reconciliation_table(crashes(rows), data, set())
    assert len(t) == 1
    r = t.iloc[0]
    assert (r.RAW_FIPS, r.UNIT, r.CRASHES, r.YEARS) == ("02270", "02158", 4, "2001-2003, 2007")


def test_empty_selection(data):
    s = cs.reconciliation_summary(crashes([]), data, set())
    assert s["total"] == 0 and s["dropped_share"] == 0.0
    assert len(cs.reconciliation_table(crashes([]), data, set())) == 0


def test_crosswalk_targets_are_units(data):
    units = set(data["meta"].FIPS)
    for old, v in data["xwalk"]["recode"].items():
        assert v["to"] in units, old
        assert old not in units, old
    for old in data["xwalk"]["split_drop"]:
        assert old not in units


def test_exposure_person_years(data):
    e = cs.exposure(data, [2019, 2020])
    p = data["pop"]
    assert e["06037"] == p.loc["06037", "POP2019"] + p.loc["06037", "POP2020"]


def test_exposure_removes_ct_years(data):
    p = data["pop"]
    e = cs.exposure(data, [2021, 2022], ct_years={2022})
    assert e["09001"] == p.loc["09001", "POP2021"]          # CT: 2022 removed
    assert e["06037"] == p.loc["06037", ["POP2021", "POP2022"]].sum()  # others unchanged
    e2 = cs.exposure(data, [2022], ct_years={2022})
    assert (e2[e2.index.str[:2] == "09"] == 0).all()        # caller must drop these


def test_exposure_rejects_unknown_year(data):
    with pytest.raises(ValueError):
        cs.exposure(data, [1999])


def test_caveat_lines(data):
    rows = [(6, 37, 2020)] * 90 + [(6, 999, 2020)] * 6 + [(2, 270, 2010)] * 2 + [(9, 110, 2022)] * 2
    df = crashes(rows)
    s = cs.reconciliation_summary(df, data, cs.ct_region_years(df, data))
    text = " ".join(cs.reconciliation_caveat_lines(s))
    assert "8 (8.00%)" in text and "county not recorded 6" in text
    assert "planning-region years 2022 2" in text and "2 (2.00%) were recoded" in text
    assert "\u2014" not in text  # no em dashes
