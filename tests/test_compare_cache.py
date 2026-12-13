"""scripts/compare_cache.py, run as a command, on tiny synthetic parquet files."""
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

TOOL = str(Path(__file__).resolve().parent.parent / "scripts" / "compare_cache.py")


def base():
    """Two crashes per year 2020-2023; STATE missing in 2021 and 2022, like the live bug."""
    years = [2020, 2020, 2021, 2021, 2022, 2022, 2023, 2023]
    state = [6.0, 48.0, np.nan, np.nan, np.nan, np.nan, 12.0, 36.0]
    name = ["California", "Texas", "Unknown", "Unknown", "Unknown", "Unknown", "Florida", "New York"]
    return pd.DataFrame({"ST_CASE": range(1, 9), "YEAR": years, "STATE": state,
                         "FATALS": [1, 2, 1, 1, 3, 1, 1, 2], "STATE_NAME": name})


def fixed(years=(2021, 2022)):
    d = base()
    fill = {2021: ([6, 48], ["California", "Texas"]), 2022: ([12, 36], ["Florida", "New York"])}
    for y in years:
        m = d.YEAR == y
        d.loc[m, "STATE"] = fill[y][0]
        d.loc[m, "STATE_NAME"] = fill[y][1]
    if d.STATE.notna().all():
        d["STATE"] = d.STATE.astype("int64")
    return d


def run(tmp_path, ref, cand, *flags):
    r, c = tmp_path / "ref.parquet", tmp_path / "cand.parquet"
    ref.to_parquet(r, index=False)
    cand.to_parquet(c, index=False)
    p = subprocess.run([sys.executable, TOOL, str(r), str(c), *flags], capture_output=True, text=True)
    return p.returncode, p.stdout


EXPECT = ["--expect-changes", "STATE,STATE_NAME", "--in-years", "2021,2022"]


def test_full_fix_passes_with_require(tmp_path):
    code, out = run(tmp_path, base(), fixed(), *EXPECT, "--require-changes")
    assert code == 0, out
    assert "PASS 6 every expected-change column changed in every year [2021, 2022]" in out


def test_unchanged_file_passes_without_require_but_fails_with_it(tmp_path):
    """The gap that let an unfixed rebuild pass: no changes at all."""
    code, out = run(tmp_path, base(), base(), *EXPECT)
    assert code == 0                                   # 'expected' alone only means 'allowed'
    code, out = run(tmp_path, base(), base(), *EXPECT, "--require-changes")
    assert code == 1
    assert "FAIL 6 expected changes absent: STATE in 2021, STATE in 2022, " \
           "STATE_NAME in 2021, STATE_NAME in 2022" in out


def test_change_in_only_one_year_fails_with_require(tmp_path):
    code, out = run(tmp_path, base(), fixed(years=(2021,)), *EXPECT, "--require-changes")
    assert code == 1
    assert "FAIL 6 expected changes absent: STATE in 2022, STATE_NAME in 2022" in out


def test_change_outside_allowed_years_still_fails(tmp_path):
    cand = fixed()
    cand.loc[cand.YEAR == 2020, "STATE_NAME"] = "Nevada"
    code, out = run(tmp_path, base(), cand, *EXPECT, "--require-changes")
    assert code == 1 and "outside the allowed years" in out


def test_unexpected_column_change_still_fails(tmp_path):
    cand = fixed()
    cand.loc[cand.YEAR == 2021, "FATALS"] = 9
    code, out = run(tmp_path, base(), cand, *EXPECT, "--require-changes")
    assert code == 1 and "FAIL 4" in out


@pytest.mark.parametrize("flags", [
    ["--require-changes"],                                   # without --expect-changes
    ["--expect-changes", "STATE", "--require-changes"],      # without --in-years
])
def test_require_usage_errors(tmp_path, flags):
    code, out = run(tmp_path, base(), fixed(), *flags)
    assert code == 2 and "usage error" in out
