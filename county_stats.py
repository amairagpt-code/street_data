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
