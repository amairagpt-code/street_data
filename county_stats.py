"""County-level statistics for the Stats tab. numpy + pandas only.

This module has no Bokeh imports so it can be unit tested on its own.
Data files live in boundaries/ next to this file (see boundaries/README.md).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent / "boundaries"

# FARS COUNTY values meaning "not known" (0 = not reported, 997-999 = other,
# not reported, unknown in the FARS Analytical User's Manual).
UNKNOWN_COUNTY_CODES = (0, 997, 998, 999)
CT_STATE = "09"

# Category -> (action, plain-language label). Order is the display order.
CATEGORIES = {
    "matched":            ("keep",   "Matched a 2020 county directly"),
    "recoded":            ("map",    "Old code mapped to its current county (verified Census change)"),
    "unknown_county":     ("drop",   "County not recorded in FARS (code 0, 997, 998 or 999)"),
    "split_code":         ("drop",   "Alaska code split across several current units (2007-2008)"),
    "ct_planning_region": ("drop",   "Connecticut planning-region code (cannot map to old counties)"),
    "ct_year_excluded":   ("drop",   "Connecticut old-county code in a year that also uses planning regions"),
    "missing_state":      ("drop",   "State code missing"),
    "outside_50_dc":      ("drop",   "State outside the 50 states and DC"),
    "unmatched":          ("drop",   "Code not in the boundary file and not in any known change list"),
}


def load_county_data(data_dir=DATA_DIR):
    data_dir = Path(data_dir)
    meta = pd.read_csv(data_dir / "county_meta.csv", dtype={"FIPS": str, "STATE_FIPS": str})
    pop = pd.read_csv(data_dir / "county_population.csv", dtype={"FIPS": str}).set_index("FIPS")
    adj = json.loads((data_dir / "county_queen_adjacency.json").read_text())
    xwalk = json.loads((data_dir / "fars_county_crosswalk.json").read_text())
    return {"meta": meta, "pop": pop, "adj": adj, "xwalk": xwalk}


def raw_fips(state, county):
    """5-digit FIPS strings from FARS STATE/COUNTY columns. NaN -> None."""
    s = pd.to_numeric(pd.Series(state), errors="coerce")
    c = pd.to_numeric(pd.Series(county), errors="coerce")
    out = pd.Series([None] * len(s), dtype=object)
    ok = s.notna() & c.notna()
    out[ok] = [f"{int(a):02d}{int(b):03d}" for a, b in zip(s[ok], c[ok])]
    return out


def ct_region_years(df, data):
    """Years in which any Connecticut crash carries a planning-region code.

    Compute this ONCE on the full cache, not on a filtered selection, so the
    Connecticut rule does not change with the filters.
    """
    if len(df) == 0:
        return set()
    f = raw_fips(df["STATE"].values, df["COUNTY"].values)
    mask = f.isin(set(data["xwalk"]["ct_planning_regions"])).values
    return set(int(y) for y in pd.unique(df["YEAR"].values[mask]))


def assign_units(df, data, ct_years=None):
    """Return a DataFrame aligned with df: RAW_FIPS, UNIT (None if dropped), CATEGORY.

    df needs STATE, COUNTY, YEAR. ct_years: years where Connecticut is excluded;
    compute it ONCE from the full cache with ct_region_years() so the rule does not
    depend on the current filter.
    """
    xw = data["xwalk"]
    ct_regions = set(xw["ct_planning_regions"])
    units = set(data["meta"]["FIPS"])
    states = set(data["meta"]["STATE_FIPS"])
    if ct_years is None:
        ct_years = ct_region_years(df, data)

    fips = raw_fips(df["STATE"].values, df["COUNTY"].values)
    st = pd.to_numeric(pd.Series(df["STATE"].values), errors="coerce")
    co = pd.to_numeric(pd.Series(df["COUNTY"].values), errors="coerce")
    yr = pd.Series(df["YEAR"].values).astype(int)

    # classify each distinct code once (a few thousand), then broadcast
    def classify(f):
        if f is None:
            return None, "missing"
        if f[:2] not in states:
            return None, "outside_50_dc"
        if int(f[2:]) in UNKNOWN_COUNTY_CODES:
            return None, "unknown_county"
        if f in xw["recode"]:
            return xw["recode"][f]["to"], "recoded"
        if f in xw["split_drop"]:
            return None, "split_code"
        if f in ct_regions:
            return None, "ct_planning_region"
        if f in units:
            return f, "matched"
        return None, "unmatched"

    lut = {f: classify(f) for f in pd.unique(fips.values)}
    unit = fips.map(lambda f: lut[f][0])
    cat = fips.map(lambda f: lut[f][1])
    cat[(cat == "missing") & st.isna()] = "missing_state"
    cat[(cat == "missing") & st.notna() & co.isna()] = "unknown_county"

    # Connecticut: exclude every CT crash in a planning-region year
    is_ct_old = (fips.str[:2] == CT_STATE) & cat.isin(["matched", "recoded"]) & yr.isin(ct_years)
    cat[is_ct_old] = "ct_year_excluded"
    unit = unit.astype(object)
    unit[is_ct_old] = None
    unit = unit.where(unit.notna(), None)  # pandas 3 may store None as NaN

    # dtype=object: pandas 3 would infer a string dtype and turn None into NaN
    return pd.DataFrame({"RAW_FIPS": pd.Series(fips.values, index=df.index, dtype=object),
                         "UNIT": pd.Series(unit.values, index=df.index, dtype=object),
                         "CATEGORY": pd.Series(cat.values, index=df.index, dtype=object)})


def reconciliation_table(df, data, ct_years=None):
    """One row per raw FIPS code that is NOT a direct match: what happened to it."""
    a = assign_units(df, data, ct_years)
    a["YEAR"] = df["YEAR"].values
    odd = a[a.CATEGORY != "matched"]
    if len(odd) == 0:
        return pd.DataFrame(columns=["RAW_FIPS", "CATEGORY", "ACTION", "UNIT", "CRASHES", "YEARS"])
    g = odd.groupby(["RAW_FIPS", "CATEGORY"], dropna=False)
    t = g.agg(UNIT=("UNIT", "first"), CRASHES=("YEAR", "size"),
              YEARS=("YEAR", lambda s: _year_span(sorted(set(int(v) for v in s))))).reset_index()
    t["ACTION"] = t.CATEGORY.map(lambda c: CATEGORIES[c][0])
    return t[["RAW_FIPS", "CATEGORY", "ACTION", "UNIT", "CRASHES", "YEARS"]].sort_values(
        ["ACTION", "CATEGORY", "RAW_FIPS"], na_position="last").reset_index(drop=True)


def reconciliation_summary(df, data, ct_years=None):
    """Crash counts and shares per category over df."""
    a = assign_units(df, data, ct_years)
    n = len(a)
    counts = a.CATEGORY.value_counts()
    rows = []
    for c, (action, label) in CATEGORIES.items():
        k = int(counts.get(c, 0))
        rows.append({"CATEGORY": c, "ACTION": action, "LABEL": label,
                     "CRASHES": k, "SHARE": (k / n) if n else 0.0})
    s = pd.DataFrame(rows)
    dropped = int(s.loc[s.ACTION == "drop", "CRASHES"].sum())
    recoded = int(s.loc[s.ACTION == "map", "CRASHES"].sum())
    return {"table": s, "total": n, "dropped": dropped, "recoded": recoded,
            "dropped_share": dropped / n if n else 0.0,
            "recoded_share": recoded / n if n else 0.0,
            "ct_years": sorted(ct_years if ct_years is not None else ct_region_years(df, data))}


def _year_span(years):
    """[2001,2002,2003,2007] -> '2001-2003, 2007'"""
    if not years:
        return ""
    out, start, prev = [], years[0], years[0]
    for y in years[1:] + [None]:
        if y is not None and y == prev + 1:
            prev = y
            continue
        out.append(str(start) if start == prev else f"{start}-{prev}")
        if y is not None:
            start = prev = y
    return ", ".join(out)


def exposure(data, years, ct_years=()):
    """Person-years per unit over the selected years (Series indexed by FIPS).

    Connecticut units get NO person-years for years in ct_years, because their
    crashes in those years are excluded too (planning-region coding). A unit
    whose exposure ends up 0 must be dropped by the caller.
    """
    years = sorted(set(int(y) for y in years))
    pop = data["pop"]
    cols = [f"POP{y}" for y in years if f"POP{y}" in pop.columns]
    if len(cols) != len(years):
        missing = [y for y in years if f"POP{y}" not in pop.columns]
        raise ValueError(f"no population for years {missing}")
    e = pop[cols].sum(axis=1).astype(float)
    ct_cols = [f"POP{y}" for y in years if y in set(ct_years)]
    if ct_cols:
        is_ct = e.index.str[:2] == CT_STATE
        e[is_ct] = e[is_ct] - pop.loc[is_ct, ct_cols].sum(axis=1)
    return e


def reconciliation_caveat_lines(summary):
    """Plain-text lines for the Stats tab caveat box, from reconciliation_summary()."""
    t = summary["table"].set_index("CATEGORY")
    n = summary["total"]
    if n == 0:
        return ["No crashes in the cache."]
    k = lambda c: int(t.loc[c, "CRASHES"])
    other = k("missing_state") + k("outside_50_dc") + k("unmatched")
    ct = k("ct_planning_region") + k("ct_year_excluded")
    ct_years = _year_span(summary["ct_years"])
    lines = [
        f"County matching (whole cache, {n:,} crashes): {summary['dropped']:,} "
        f"({summary['dropped_share']:.2%}) cannot be placed in a county and are excluded: "
        f"county not recorded {k('unknown_county'):,}; "
        f"Connecticut {('planning-region years ' + ct_years) if ct_years else 'planning regions'} {ct:,}; "
        f"split Alaska codes {k('split_code'):,}; other {other:,}.",
        f"{summary['recoded']:,} ({summary['recoded_share']:.2%}) were recoded to their current county "
        f"(renames and mergers checked against Census county change records).",
    ]
    if ct_years:
        lines.append(f"Connecticut counties use no population for {ct_years}, matching the excluded crashes.")
    return lines


# ======================================================================
# Moran's I on empirical-Bayes-smoothed county rates (numpy only)
# ======================================================================

# Refusal thresholds: below these the test is not run and no number is shown.
MIN_COUNTIES_WITH_CRASH = 30
MIN_CRASHES_SELECTED = 100
DEFAULT_PERMUTATIONS = 999
DEFAULT_SEED = 12345
RATE_SCALE = 100_000  # rates are per 100,000 person-years


def eb_smooth(counts, exposure):
    """Global empirical Bayes rate smoothing (Marshall 1991).

    Same estimator as esda.smoothing.Empirical_Bayes. Returns (smoothed rates,
    info dict). Rates are per person-year; multiply by RATE_SCALE for display.
    """
    y = np.asarray(counts, dtype=float)
    n = np.asarray(exposure, dtype=float)
    if y.shape != n.shape or y.ndim != 1:
        raise ValueError("counts and exposure must be 1-D and the same length")
    if len(y) == 0 or np.any(~np.isfinite(y)) or np.any(~np.isfinite(n)):
        raise ValueError("counts and exposure must be finite and non-empty")
    if np.any(n <= 0):
        raise ValueError("exposure must be positive (drop zero-population units first)")
    if np.any(y < 0):
        raise ValueError("counts must be non-negative")
    m = y.sum() / n.sum()                       # global mean rate
    r = y / n                                   # raw rates
    var_between = (n * (r - m) ** 2).sum() / n.sum() - m / n.mean()
    var_between = max(var_between, 0.0)         # negative estimate -> no extra variance
    shrink = var_between / (var_between + m / n) if (var_between + m) > 0 else np.zeros_like(n)
    eb = shrink * r + (1.0 - shrink) * m
    return eb, {"global_rate": m, "between_variance": var_between}


class Weights:
    """Row-standardized queen weights over a fixed unit order, numpy only."""

    def __init__(self, ids, adj):
        self.ids = list(ids)
        pos = {u: i for i, u in enumerate(self.ids)}
        rows, cols = [], []
        for i, u in enumerate(self.ids):
            for v in adj.get(u, []):
                j = pos.get(v)
                if j is not None:
                    rows.append(i); cols.append(j)
        self.n = len(self.ids)
        self.rows = np.asarray(rows, dtype=np.int64)
        self.cols = np.asarray(cols, dtype=np.int64)
        self.cardinality = np.bincount(self.rows, minlength=self.n)
        with np.errstate(divide="ignore"):
            self.w = 1.0 / self.cardinality[self.rows]  # row standardization

    def islands(self):
        return [self.ids[i] for i in np.flatnonzero(self.cardinality == 0)]

    def lag(self, x):
        x = np.asarray(x, dtype=float)
        return np.bincount(self.rows, weights=self.w * x[self.cols], minlength=self.n)

    def s0(self):
        return float(self.w.sum())


def _moran_stat(z, w, zz):
    return (w.n / w.s0()) * float(z @ w.lag(z)) / zz


def moran(values, w, permutations=DEFAULT_PERMUTATIONS, seed=DEFAULT_SEED, rng=None):
    """Global Moran's I with a permutation test (full random relabelling).

    p is (count_extreme + 1) / (permutations + 1), where count_extreme is the
    number of permuted I at least as extreme as observed, in the direction of
    the observed value (folded at the median, as esda does). z is
    (I - mean(sims)) / sd(sims).

    rng: optional numpy Generator or RandomState. Default: default_rng(seed).
    Tests pass a RandomState to reproduce esda's exact permutation sequence.
    """
    x = np.asarray(values, dtype=float)
    if len(x) != w.n:
        raise ValueError("values and weights differ in length")
    if w.n < 3:
        raise ValueError("need at least 3 units")
    if np.any(~np.isfinite(x)):
        raise ValueError("values contain NaN or infinity")
    if w.islands():
        raise ValueError("weights contain islands; drop them first")
    z = x - x.mean()
    zz = float(z @ z)
    if zz == 0:
        raise ValueError("all values are identical; Moran's I is undefined")
    I = _moran_stat(z, w, zz)
    if rng is None:
        rng = np.random.default_rng(seed)
    sims = np.empty(permutations)
    for k in range(permutations):
        sims[k] = _moran_stat(rng.permutation(z), w, zz)
    larger = int((sims >= I).sum())
    if permutations - larger < larger:
        larger = permutations - larger
    sd = sims.std()
    return {
        "I": I,
        "EI": -1.0 / (w.n - 1),
        "p_sim": (larger + 1.0) / (permutations + 1.0),
        "count_extreme": larger,
        "z_sim": (I - sims.mean()) / sd if sd > 0 else float("nan"),
        "sims_mean": float(sims.mean()),
        "sims_sd": float(sd),
        "permutations": permutations,
        "seed": seed,
        "n": w.n,
        "sims": sims,
    }


def run_moran_test(selected, data, years, ct_years=(), state_fips=None,
                   permutations=DEFAULT_PERMUTATIONS, seed=DEFAULT_SEED):
    """Full pipeline on a filtered crash DataFrame (STATE, COUNTY, YEAR columns).

    Returns a dict. If the selection is too small or the test is undefined,
    result["refused"] is a message and no statistic is returned.
    """
    meta = data["meta"]
    out = {"refused": None, "years": sorted(set(int(y) for y in years)),
           "state_fips": state_fips, "permutations": permutations, "seed": seed,
           "weights": "queen contiguity, row-standardized",
           "smoothing": "global empirical Bayes (Marshall)",
           "rate_unit": "crashes per 100,000 person-years (average annual rate)"}
    n_selected = int(len(selected))
    out["crashes_selected"] = n_selected

    # 1. assign crashes to units
    a = assign_units(selected, data, ct_years) if n_selected else pd.DataFrame(
        {"UNIT": pd.Series([], dtype=object), "CATEGORY": pd.Series([], dtype=object)})
    out["drop_by_category"] = {c: int(k) for c, k in a.CATEGORY.value_counts().items()
                               if CATEGORIES[c][0] == "drop"}
    assigned = a.UNIT.dropna()

    # 2. candidate units: all units, or one state's
    units = meta.FIPS if state_fips is None else meta.FIPS[meta.STATE_FIPS == state_fips]
    units = pd.Index(units)
    if state_fips is not None:
        out_of_state = int((~assigned.isin(units)).sum())
        if out_of_state:
            out["drop_by_category"]["outside_selected_state"] = out_of_state
        assigned = assigned[assigned.isin(units)]
    counts = assigned.value_counts().reindex(units, fill_value=0).astype(float)
    out["crashes_assigned"] = int(counts.sum())

    expo = exposure(data, out["years"], ct_years).reindex(units)
    dropped_units = {}
    zero_pop = expo.index[~(expo > 0)]
    if len(zero_pop):
        dropped_units["no population for selected years"] = list(zero_pop)
    keep = expo.index[expo > 0]

    # 3. drop islands, repeatedly (dropping a unit can isolate a neighbor)
    islands_all = []
    while True:
        w = Weights(keep, data["adj"])
        isl = w.islands()
        if not isl:
            break
        islands_all += isl
        keep = keep.difference(isl)
        if len(keep) == 0:
            break
    if islands_all:
        dropped_units["no neighbors (island)"] = sorted(islands_all)
    island_crashes = int(counts.reindex(islands_all).sum()) if islands_all else 0
    out["crashes_in_dropped_units"] = int(counts.reindex(zero_pop).sum()) + island_crashes
    out["dropped_units"] = dropped_units
    out["n_units_dropped"] = sum(len(v) for v in dropped_units.values())

    # Per-county detail for every dropped county (name, FIPS, reason, crashes),
    # and the states whose candidate counties were ALL dropped.
    names = meta.set_index("FIPS").NAME
    detail = [{"FIPS": u, "NAME": str(names.get(u, "")), "STATE_FIPS": u[:2],
               "reason": reason, "crashes": int(counts.get(u, 0))}
              for reason, us in dropped_units.items() for u in us]
    detail.sort(key=lambda d: (d["reason"], -d["crashes"], d["FIPS"]))
    out["dropped_county_detail"] = detail
    dropped_set = {d["FIPS"] for d in detail}
    unit_state = pd.Series([u[:2] for u in units], index=units)
    out["states_fully_dropped"] = sorted(
        s for s, grp in unit_state.groupby(unit_state) if set(grp.index) <= dropped_set)

    counts, expo = counts.reindex(keep), expo.reindex(keep)
    out["n_units"] = int(len(keep))
    out["n_units_with_crash"] = int((counts > 0).sum())
    out["crashes_used"] = int(counts.sum())

    # 4. refusals
    if n_selected < MIN_CRASHES_SELECTED:
        out["refused"] = (f"Selection too small: {n_selected:,} crashes selected; "
                          f"at least {MIN_CRASHES_SELECTED} are required.")
        return out
    if out["n_units_with_crash"] < MIN_COUNTIES_WITH_CRASH:
        out["refused"] = (f"Selection too small: {out['n_units_with_crash']} counties have at least one "
                          f"crash; at least {MIN_COUNTIES_WITH_CRASH} are required.")
        return out

    eb, info = eb_smooth(counts.values, expo.values)
    out.update(info)
    if np.allclose(eb, eb[0]):
        out["refused"] = ("Smoothed rates are identical in every county (no variation between "
                          "counties beyond chance), so Moran's I is undefined.")
        return out

    w = Weights(keep, data["adj"])
    res = moran(eb * RATE_SCALE, w, permutations=permutations, seed=seed)
    out.update(res)
    out["scatter"] = pd.DataFrame({"FIPS": keep, "rate": eb * RATE_SCALE,
                                   "lag": w.lag(eb * RATE_SCALE),
                                   "crashes": counts.values, "person_years": expo.values})
    return out
