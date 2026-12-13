"""FIPS reconciliation report: FARS cache vs population files vs boundary file.

RUN LOCALLY. Inputs are aggregates only, never crash-level rows:
    python scripts/fips_reconciliation.py <download_dir> <fars_counts.csv> [--md OUT.md]

<fars_counts.csv> has columns STATE, COUNTY, YEAR, N (crash counts per raw
code and year), produced by a read-only groupby on the server cache.
<download_dir> holds the raw Census population files (boundaries/README.md).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import county_stats as cs  # noqa: E402


def read_pop(path):
    d = pd.read_csv(path, encoding="latin1", dtype={"STATE": str, "COUNTY": str, "SUMLEV": str})
    d = d[d.COUNTY.astype(int) > 0]
    return set(d.STATE.str.zfill(2) + d.COUNTY.str.zfill(3))


def main(dl, counts_csv, md_out=None):
    data = cs.load_county_data()
    units = set(data["meta"].FIPS)
    xw = data["xwalk"]
    lines = []
    say = lines.append

    agg = pd.read_csv(counts_csv)
    # expand aggregate counts to one row per crash so the exact runtime code path is used
    rows = agg.loc[agg.index.repeat(agg.N.astype(int)), ["STATE", "COUNTY", "YEAR"]].reset_index(drop=True)
    ct_years = cs.ct_region_years(rows, data)
    summ = cs.reconciliation_summary(rows, data, ct_years)
    table = cs.reconciliation_table(rows, data, ct_years)

    say("# FIPS reconciliation\n")
    say(f"FARS crashes in cache: {summ['total']:,}  |  years {int(rows.YEAR.min())}-{int(rows.YEAR.max())}")
    say(f"Connecticut planning-region years in FARS: {cs._year_span(sorted(ct_years)) or 'none'}\n")

    say("## A. Crash share by category\n")
    say("| Category | Action | Crashes | Share |\n|---|---|---:|---:|")
    for r in summ["table"].itertuples():
        say(f"| {r.LABEL} | {r.ACTION} | {r.CRASHES:,} | {r.SHARE:.3%} |")
    say(f"\n**Dropped: {summ['dropped']:,} ({summ['dropped_share']:.3%}). "
        f"Recoded: {summ['recoded']:,} ({summ['recoded_share']:.3%}). "
        f"Total affected: {summ['dropped'] + summ['recoded']:,} "
        f"({summ['dropped_share'] + summ['recoded_share']:.3%}).**\n")

    say("## B. Every FARS code that is not a direct match to a 2020 county\n")
    say("| Raw FIPS | Category | Action | Mapped to | Crashes | Years |\n|---|---|---|---|---:|---|")
    for r in table.itertuples():
        say(f"| {r.RAW_FIPS} | {r.CATEGORY} | {r.ACTION} | {r.UNIT or ''} | {r.CRASHES:,} | {r.YEARS} |")

    say("\n## C. Boundary units with no FARS crashes in any year (after mapping)\n")
    a = cs.assign_units(rows, data, ct_years)
    seen = set(a.UNIT.dropna())
    meta = data["meta"].set_index("FIPS")
    none = sorted(units - seen)
    say("| FIPS | Name | Pop 2020 |\n|---|---|---:|")
    for f in none:
        say(f"| {f} | {meta.loc[f, 'NAME']} | {int(data['pop'].loc[f, 'POP2020']):,} |")
    if not none:
        say("| (none) | | |")

    say("\n## D. Raw Census population files vs the boundary units\n")
    handled = {**{k: f"recoded to {v['to']}" for k, v in xw["recode"].items()},
               **{k: "Connecticut planning region; old-county values derived (README)" for k in xw["ct_planning_regions"]}}
    files = {"2000-2010 intercensal (used for 2001-2009)": "pop0010/co-est00int-tot.csv",
             "2010-2020 intercensal (used for 2010-2020)": "pop1020/cc-est2020int-agesex-all.csv",
             "Vintage 2024 (used for 2021-2024)": "pop2024/co-est2024-alldata.csv"}
    state_set = set(meta.STATE_FIPS)
    for label, rel in files.items():
        codes = {c for c in read_pop(Path(dl) / rel) if c[:2] in state_set}
        extra = sorted(codes - units)
        covered = {xw["recode"][c]["to"] if c in xw["recode"] else c for c in codes}
        missing = sorted(units - covered)
        say(f"**{label}**  ({len(codes)} county codes)\n")
        say("| In file, not a boundary unit | Handling |\n|---|---|")
        for c in extra:
            say(f"| {c} | {handled.get(c, 'UNHANDLED')} |")
        if not extra:
            say("| (none) | |")
        say("\n| Boundary unit with no value in file | Handling |\n|---|---|")
        for c in missing:
            h = "derived from CT state total x 2020 shares (README)" if c.startswith("09") else "UNHANDLED"
            say(f"| {c} | {h} |")
        if not missing:
            say("| (none) | |")
        say("")

    out = "\n".join(lines)
    print(out)
    if "UNHANDLED" in out or summ["table"].set_index("CATEGORY").loc["unmatched", "CRASHES"] > 0:
        print("\nWARNING: unhandled or unmatched codes present. Do not rely on the join until resolved.")
    if md_out:
        Path(md_out).write_text(out + "\n")


if __name__ == "__main__":
    args = sys.argv[1:]
    md = None
    if "--md" in args:
        i = args.index("--md"); md = args[i + 1]; del args[i:i + 2]
    main(args[0], args[1], md)
