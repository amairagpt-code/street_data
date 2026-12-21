"""Smoke tests for the Stats tab UI (bokeh only, synthetic crashes, no parquet)."""
import csv
import io
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

bokeh = pytest.importorskip("bokeh")
from bokeh.events import ButtonClick  # noqa: E402
from bokeh.models import Button, Div, RangeSlider, Select, TextInput  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import county_stats as cs  # noqa: E402
import stats_tab  # noqa: E402

STATE_CODES = {6: "California", 9: "Connecticut", 48: "Texas", 36: "New York"}


def synthetic_cache(seed=0):
    data = cs.load_county_data()
    pop = data["pop"]
    rng = np.random.default_rng(seed)
    st = data["meta"].set_index("FIPS").STATE_FIPS.astype(int)
    rows = []
    for y in (2020, 2021):
        lam = 1.2e-4 * pop[f"POP{y}"] * np.where(st < 30, 1.6, 0.7)
        n = rng.poisson(lam.values)
        f = np.repeat(pop.index.values, n)
        rows.append(pd.DataFrame({"STATE": [float(x[:2]) for x in f],
                                  "COUNTY": [float(x[2:]) for x in f], "YEAR": y}))
    df = pd.concat(rows, ignore_index=True)
    df["ST_CASE"] = np.arange(len(df))
    df["STATE_NAME"] = df.STATE.astype(int).map(STATE_CODES).fillna("Other")
    df["HOUR"] = rng.integers(0, 24, len(df))
    return df


def make_filter(df):
    """Same signature as app.filter_df; only year and state matter here."""
    def filter_df(year_str, state_val, drunk_val, ped_val, bike_val, h_min, h_max, age_val="All"):
        years = stats_tab._years_from_label(year_str)
        t = df[df.YEAR.isin(years)]
        if state_val != "All":
            t = t[t.STATE_NAME == state_val]
        return t[(t.HOUR >= h_min) & (t.HOUR <= h_max)]
    return filter_df


def widgets():
    return dict(year=Select(value="2020", options=["2020", "2021", "2020-2021"]),
                state=Select(value="All", options=["All"] + list(STATE_CODES.values())),
                drunk=Select(value="All", options=["All"]), ped=Select(value="All", options=["All"]),
                bike=Select(value="All", options=["All"]), age=Select(value="All", options=["All"]),
                hour=RangeSlider(start=0, end=23, value=(0, 23), step=1))


def find(layout, typ, label=None):
    found = [m for m in layout.select({"type": typ}) if label is None or getattr(m, "label", None) == label]
    assert found, (typ, label)
    return found[0]


def click(btn):
    btn._trigger_event(ButtonClick(btn))


def all_text(layout):
    return " ".join(d.text for d in layout.select({"type": Div}))


@pytest.fixture(scope="module")
def cache():
    return synthetic_cache()


def test_runs_and_builds_csv(cache):
    w = widgets()
    lay = stats_tab.build_stats_tab(cache, make_filter(cache), w, STATE_CODES)
    run, dl = find(lay, Button, "Run test"), find(lay, Button, "Download results CSV")
    assert dl.disabled
    click(run)
    text = all_text(lay)
    assert "Moran&#x27;s I" in text or "Moran's I" in text
    assert "Pseudo p-value" in text and "Tests run this session" in text
    assert not dl.disabled
    src = [m for m in lay.references() if getattr(m, "data", None) is not None and "csv" in m.data][0]
    body = src.data["csv"][0]
    kv = dict(r for r in csv.reader(io.StringIO(body.split("\r\n\r\n")[0])) if len(r) == 2)
    assert kv["seed"] == "12345" and kv["permutations"] == "999"
    assert kv["filter_year_range"] == "2020" and kv["test"] == "Global Moran's I"
    assert float(kv["statistic_I"]) > 0 and kv["tests_run_this_session"] == "1"
    assert "\u2014" not in body and "\u2014" not in text


def csv_blocks(body):
    """CSV text -> list of blocks (blank-line separated), each a list of rows."""
    return [list(csv.reader(io.StringIO(b))) for b in body.strip().split("\r\n\r\n")]


def run_and_read(cache, year="2020"):
    w = widgets()
    w["year"].value = year
    lay = stats_tab.build_stats_tab(cache, make_filter(cache), w, STATE_CODES)
    click(find(lay, Button, "Run test"))
    src = [m for m in lay.references() if getattr(m, "data", None) is not None and "csv" in m.data][0]
    return all_text(lay), csv_blocks(src.data["csv"][0])


def raw_fips(df):
    return df.STATE.astype(int).map("{:02d}".format) + df.COUNTY.astype(int).map("{:03d}".format)


def test_panel_and_csv_list_dropped_counties(cache):
    text, blocks = run_and_read(cache, "2020")
    meta = cs.load_county_data()["meta"].set_index("FIPS")
    islands = sorted(meta.index[meta.N_NEIGHBORS == 0])
    assert len(islands) == 8
    sel = cache[cache.YEAR == 2020]
    expected = {f: int((raw_fips(sel) == f).sum()) for f in islands}   # counted independently
    total = sum(expected.values())
    assert total > 0
    # panel: total row, per-reason summary, one line per county with name, FIPS, count
    assert f"Crashes in dropped counties</td>" in text
    assert f">{total:,}</td>" in text.split("Crashes in dropped counties")[1][:200]
    assert f"no neighbors (island): 8 counties, {total:,} crashes" in text
    for f in islands:
        assert f"{meta.NAME[f]} ({f}): {expected[f]:,} crashes" in text, f
    assert "Every county in" not in text
    # CSV: key/value total, state line, and a dropped-county section
    kv = dict(r for r in blocks[0] if len(r) == 2)
    assert kv["crashes_in_dropped_counties"] == str(total)
    assert kv["states_with_every_county_dropped"] == "none"
    assert blocks[1][0] == ["dropped_county_FIPS", "NAME", "reason", "crashes"]
    rows = {r[0]: r for r in blocks[1][1:]}
    assert set(rows) == set(islands)
    for f in islands:
        assert rows[f][1:] == [meta.NAME[f], "no neighbors (island)", str(expected[f])]
    assert blocks[2][0][:2] == ["FIPS", "NAME"]                         # per-county table still last


def test_state_with_every_county_dropped_is_named(cache):
    """Planning-region codes in 2021 exclude all of Connecticut for a 2021 selection."""
    extra = pd.DataFrame({"STATE": 9.0, "COUNTY": [110.0, 120.0, 130.0], "YEAR": 2021,
                          "ST_CASE": [10**9, 10**9 + 1, 10**9 + 2], "STATE_NAME": "Connecticut", "HOUR": 5})
    df = pd.concat([cache, extra], ignore_index=True)
    text, blocks = run_and_read(df, "2021")
    assert "Every county in Connecticut (09) was dropped, so this state is not represented in this test." in text
    kv = dict(r for r in blocks[0] if len(r) == 2)
    assert kv["states_with_every_county_dropped"] == "Connecticut (09)"
    assert kv["connecticut_excluded_years"] == "2021"
    ct_rows = [r for r in blocks[1][1:] if r[0].startswith("09")]
    assert len(ct_rows) == 8 and all(r[2] == "no population for selected years" for r in ct_rows)
    assert "no population for selected years: 8 counties" in text
    # crashes column of the dropped section adds up to the reported total
    assert sum(int(r[3]) for r in blocks[1][1:]) == int(kv["crashes_in_dropped_counties"])


def test_same_seed_same_result_and_counter(cache):
    w = widgets()
    lay = stats_tab.build_stats_tab(cache, make_filter(cache), w, STATE_CODES)
    run = find(lay, Button, "Run test")
    src = [m for m in lay.references() if getattr(m, "data", None) is not None and "csv" in m.data][0]
    get = lambda: dict(r for r in csv.reader(io.StringIO(src.data["csv"][0].split("\r\n\r\n")[0])) if len(r) == 2)
    click(run); a = get()
    click(run); b = get()
    assert (a["statistic_I"], a["p_pseudo"], a["z_permutation"]) == (b["statistic_I"], b["p_pseudo"], b["z_permutation"])
    assert b["tests_run_this_session"] == "2"
    find(lay, TextInput).value = "999"
    click(run); c = get()
    assert c["statistic_I"] == a["statistic_I"] and c["seed"] == "999"


def test_tiny_selection_refused(cache):
    w = widgets()
    lay = stats_tab.build_stats_tab(cache, make_filter(cache), w, STATE_CODES)
    w["hour"].value = (3, 3)
    w["state"].value = "Connecticut"
    click(find(lay, Button, "Run test"))
    text = all_text(lay)
    assert "Not run." in text and "Selection too small" in text
    assert "Pseudo p-value" not in text
    assert find(lay, Button, "Download results CSV").disabled
    assert "Refused (too small): 1" in text


def test_bad_seed_refused(cache):
    lay = stats_tab.build_stats_tab(cache, make_filter(cache), widgets(), STATE_CODES)
    find(lay, TextInput).value = "abc"
    click(find(lay, Button, "Run test"))
    assert "seed must be a whole number" in all_text(lay)


def test_without_county_column_shows_message(cache):
    lay = stats_tab.build_stats_tab(cache.drop(columns=["COUNTY"]), make_filter(cache), widgets(), STATE_CODES)
    assert "County data is not available" in all_text(lay)
    assert not [b for b in lay.select({"type": Button})]


def test_years_from_label():
    assert stats_tab._years_from_label("2020-2024") == [2020, 2021, 2022, 2023, 2024]
    assert stats_tab._years_from_label("2001") == [2001]


def attached(w):
    """Python change handlers on each Heatmap widget (Bokeh keeps them in _callbacks)."""
    return {k: sum(len(v) for v in m._callbacks.values()) for k, m in w.items()}


def test_success_attaches_one_handler_per_widget(cache):
    w = widgets()
    stats_tab.build_stats_tab(cache, make_filter(cache), w, STATE_CODES)
    assert attached(w) == {k: 1 for k in w}


def test_failure_while_building_layout_leaves_no_handlers(cache, monkeypatch):
    """The tab fails late (while assembling the layout): app widgets stay untouched."""
    w = widgets()
    def boom(*a, **k):
        raise RuntimeError("layout failed")
    monkeypatch.setattr(stats_tab, "row", boom)
    with pytest.raises(RuntimeError, match="layout failed"):
        stats_tab.build_stats_tab(cache, make_filter(cache), w, STATE_CODES)
    assert attached(w) == {k: 0 for k in w}


def test_missing_widget_key_leaves_no_handlers(cache):
    """A missing widget fails before the FIRST handler is attached, not halfway."""
    w = widgets()
    del w["hour"]
    with pytest.raises(KeyError):
        stats_tab.build_stats_tab(cache, make_filter(cache), w, STATE_CODES)
    assert attached(w) == {k: 0 for k in w}


CT_CAVEAT = ("Connecticut: Census population data switched Connecticut from counties to planning "
             "regions, but FARS still reports the old county codes through 2024. Connecticut "
             "population for 2021 to 2024 is therefore estimated here (state total split by 2020 "
             "county shares) and is not a Census count.")
NOISY_CAVEAT = ("Units with very few crashes (some Alaska areas, small independent cities in Virginia) "
                "give noisy rates. Smoothing reduces this but does not remove it.")


def test_caveats_include_connecticut_and_noisy_units():
    assert CT_CAVEAT in stats_tab.FIXED_CAVEATS
    assert NOISY_CAVEAT in stats_tab.FIXED_CAVEATS


def test_caveats_rendered_in_tab(cache):
    lay = stats_tab.build_stats_tab(cache, make_filter(cache), widgets(), STATE_CODES)
    import html as _html
    for line in (CT_CAVEAT, NOISY_CAVEAT):
        assert _html.escape(line) in all_text(lay)
    click(find(lay, Button, "Run test"))
    for line in (CT_CAVEAT, NOISY_CAVEAT):
        assert _html.escape(line) in all_text(lay)


def test_tab_text_has_no_em_dash(cache):
    assert not any("\u2014" in t for t in stats_tab.FIXED_CAVEATS)
    lay = stats_tab.build_stats_tab(cache, make_filter(cache), widgets(), STATE_CODES)
    assert "\u2014" not in all_text(lay) and "&mdash;" not in all_text(lay)
    click(find(lay, Button, "Run test"))
    assert "\u2014" not in all_text(lay) and "&mdash;" not in all_text(lay)
