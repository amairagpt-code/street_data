"""Build the county data files used by stats_tab.py. RUN LOCALLY ONLY.

Needs geopandas + libpysal (local throwaway venv). The server never runs this;
it only reads the small outputs in boundaries/.

Usage:
    python scripts/build_county_data.py <download_dir>

<download_dir> must contain (see boundaries/README.md for source URLs):
    pop0010/co-est00int-tot.csv
    pop1020/cc-est2020int-agesex-all.csv
    pop2024/co-est2024-alldata.csv
    cb2020/cb_2020_us_county_500k.zip

Outputs (in boundaries/):
    county_population.csv        FIPS + POP2001..POP2024
    county_meta.csv              FIPS, NAME, STATE_FIPS, N_NEIGHBORS
    county_queen_adjacency.json  {FIPS: [neighbor FIPS, ...]} queen contiguity
    fars_county_crosswalk.json   old FARS county codes -> analysis unit
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
from libpysal.weights import Queen

YEARS = list(range(2001, 2025))
STATES_50_DC = {f"{s:02d}" for s in [
    1, 2, 4, 5, 6, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24,
    25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 44,
    45, 46, 47, 48, 49, 50, 51, 53, 54, 55, 56]}

# Code changes between 2001 and 2024, mapped onto 2020-vintage analysis units.
# Source: Census "Substantial Changes to Counties and County Equivalent Entities".
CROSSWALK = {
    "02063": "02261",  # Chugach (2019 split of Valdez-Cordova): merged back
    "02066": "02261",  # Copper River (2019 split of Valdez-Cordova): merged back
    "02270": "02158",  # Wade Hampton renamed Kusilvak (2015)
    "46113": "46102",  # Shannon renamed Oglala Lakota (2015)
    "51515": "51019",  # Bedford city merged into Bedford County (2013)
    "51560": "51005",  # Clifton Forge city merged into Alleghany County (2001)
}
# Pre-2010 Alaska codes that were SPLIT across current units. A crash coded
# with these cannot be assigned to one unit, so stats_tab drops and counts it.
AMBIGUOUS = ["02201", "02232", "02280"]

CT_OLD = [f"090{c:02d}" for c in range(1, 16, 2)]  # 09001..09015


def read(path):
    d = pd.read_csv(path, encoding="latin1",
                    dtype={"STATE": str, "COUNTY": str, "SUMLEV": str})
    d["FIPS"] = d.STATE.str.zfill(2) + d.COUNTY.str.zfill(3)
    return d


def main(dl):
    dl = Path(dl)
    out = Path(__file__).resolve().parent.parent / "boundaries"

    # ---------- population ----------
    a = read(dl / "pop0010/co-est00int-tot.csv")
    a = a[a.COUNTY.astype(int) > 0]
    p0010 = a.set_index("FIPS")[[f"POPESTIMATE{y}" for y in range(2001, 2010)]]
    p0010.columns = [f"POP{y}" for y in range(2001, 2010)]

    b = read(dl / "pop1020/cc-est2020int-agesex-all.csv")
    b = b[b.COUNTY.astype(int) > 0]
    # YEAR codes: 1 = 4/1/2010 base, 2..12 = July 1 2010..2020
    b = b[b.YEAR.between(2, 12)].assign(Y=lambda d: d.YEAR + 2008)
    p1020 = b.pivot(index="FIPS", columns="Y", values="POPESTIMATE")
    p1020.columns = [f"POP{y}" for y in p1020.columns]

    c = read(dl / "pop2024/co-est2024-alldata.csv")
    ct_state = c[(c.SUMLEV == "040") & (c.STATE == "09")].iloc[0]
    c = c[c.COUNTY.astype(int) > 0]
    p2124 = c.set_index("FIPS")[[f"POPESTIMATE{y}" for y in range(2021, 2025)]]
    p2124.columns = [f"POP{y}" for y in range(2021, 2025)]

    # Connecticut 2021-2024: V2024 has planning regions only. Allocate the
    # official CT state total by each old county's July 2020 intercensal share.
    ct2020 = p1020.loc[CT_OLD, "POP2020"]
    share = ct2020 / ct2020.sum()
    ct_rows = pd.DataFrame({f"POP{y}": (share * ct_state[f"POPESTIMATE{y}"]).round()
                            for y in range(2021, 2025)})
    p2124 = pd.concat([p2124[~p2124.index.str.startswith("09")], ct_rows])

    def to_units(p):
        p = p.copy()
        p.index = [CROSSWALK.get(f, f) for f in p.index]
        return p.groupby(level=0).sum(min_count=1)

    pop = to_units(p0010).join(to_units(p1020), how="outer").join(to_units(p2124), how="outer")
    pop = pop[pop.index.str[:2].isin(STATES_50_DC)][[f"POP{y}" for y in YEARS]]

    # ---------- boundaries + queen contiguity ----------
    g = gpd.read_file(f"zip://{dl / 'cb2020/cb_2020_us_county_500k.zip'}")
    g = g[g.STATEFP.isin(STATES_50_DC)].copy()
    g["UNIT"] = [CROSSWALK.get(f, f) for f in g.GEOID]
    names = g.groupby("UNIT").NAME.agg(lambda s: " + ".join(sorted(s)) if len(s) > 1 else s.iloc[0])
    g = g.dissolve(by="UNIT", as_index=False)[["UNIT", "STATEFP", "geometry"]]
    g = g.sort_values("UNIT").reset_index(drop=True)

    w = Queen.from_dataframe(g, ids=g.UNIT.tolist(), use_index=False, silence_warnings=True)
    adj = {u: sorted(w.neighbors[u]) for u in g.UNIT}

    # ---------- checks: never ship silently broken data ----------
    units = set(g.UNIT)
    assert set(pop.index) == units, (sorted(set(pop.index) ^ units))[:20]
    assert pop.notna().all().all(), "missing population values"
    assert (pop > 0).all().all(), "non-positive population"
    for u, nb in adj.items():
        for v in nb:
            assert u in adj[v], f"asymmetric adjacency {u}-{v}"
    tot2020 = pop.POP2020.sum()
    assert 325e6 < tot2020 < 335e6, tot2020

    # ---------- write ----------
    pop.astype("int64").rename_axis("FIPS").to_csv(out / "county_population.csv")
    meta = pd.DataFrame({
        "FIPS": g.UNIT,
        "NAME": [names[u] if u != "02261" else "Valdez-Cordova (Chugach + Copper River)" for u in g.UNIT],
        "STATE_FIPS": g.STATEFP,
        "N_NEIGHBORS": [len(adj[u]) for u in g.UNIT],
    })
    meta.to_csv(out / "county_meta.csv", index=False)
    (out / "county_queen_adjacency.json").write_text(json.dumps(adj, separators=(",", ":")))
    (out / "fars_county_crosswalk.json").write_text(json.dumps(
        {"map": CROSSWALK, "ambiguous_drop": AMBIGUOUS}, indent=1))

    print("units", len(g), "| islands", sum(1 for v in adj.values() if not v),
          "| links", sum(len(v) for v in adj.values()) // 2)
    for y in (2001, 2010, 2020, 2024):
        print(f"US total {y}: {pop[f'POP{y}'].sum():,}")
    print("islands:", ", ".join(f"{u} {names[u] if u in names else ''}" for u, v in adj.items() if not v))


if __name__ == "__main__":
    main(sys.argv[1])
