"""Prove two FARS cache parquets are identical, or differ ONLY where expected.

Usage:
    python scripts/compare_cache.py REFERENCE.parquet CANDIDATE.parquet
        [--ignore-extra COUNTY,...]
        [--expect-changes STATE,STATE_NAME --in-years 2021,2022 [--require-changes]]

Checks, in order (stops at the first failure, exit code 1):
  1. column list and order (candidate minus ignored extras == reference)
  2. dtypes of every shared column (expected-change columns are reported, not failed)
  3. row count per YEAR, and total
  4. every value, row by row in file order (NaN == NaN), one year at a time.
     With --expect-changes, the listed columns may differ ONLY in --in-years;
     everywhere else they must hold the same values. Every other column must
     be exactly equal in every year. Changed cells are counted and summarized.
  5. order of the year blocks in the file
  6. with --require-changes: every --expect-changes column must actually
     change in every --in-years year (an absent expected change FAILS;
     without this flag, "expected" only means "allowed")

Read-only. Loads one year at a time to keep memory low.
"""
import sys

import pandas as pd
import pyarrow.parquet as pq


def same(a, b):
    """Element-wise equality with NaN == NaN, tolerant of int vs float dtype."""
    return (a == b) | (a.isna() & b.isna())


def label(s):
    """Values as text with missing shown as <missing> (pandas 3 keeps NA through astype(str))."""
    return s.astype(object).where(s.notna(), "<missing>").map(str)


def main(ref_path, cand_path, ignore, expect, in_years, require=False):
    ref_cols = pq.read_schema(ref_path).names
    cand_cols = pq.read_schema(cand_path).names
    extra = [c for c in cand_cols if c not in ref_cols]
    print("reference columns:", ref_cols)
    print("candidate columns:", cand_cols)
    bad_extra = [c for c in extra if c not in ignore]
    cand_shared = [c for c in cand_cols if c not in ignore]
    if bad_extra or cand_shared != ref_cols:
        print("FAIL 1 columns: unexpected extra", bad_extra,
              "| missing", [c for c in ref_cols if c not in cand_cols],
              "| order matches:", cand_shared == ref_cols)
        return 1
    print("PASS 1 columns (ignored extras:", extra, ")")
    unknown = [c for c in expect if c not in ref_cols]
    if unknown:
        print("FAIL --expect-changes names unknown columns:", unknown)
        return 1

    ref = pd.read_parquet(ref_path, columns=["YEAR"]).YEAR
    cand = pd.read_parquet(cand_path, columns=["YEAR"]).YEAR
    rc, cc = ref.value_counts().sort_index(), cand.value_counts().sort_index()
    table = pd.DataFrame({"reference": rc, "candidate": cc}).fillna(0).astype(int)
    table["diff"] = table.candidate - table.reference
    print(table.to_string())
    print(f"total reference {len(ref):,}  candidate {len(cand):,}")
    ref_years = list(dict.fromkeys(ref.tolist()))
    cand_years = list(dict.fromkeys(cand.tolist()))
    del ref, cand

    fixed = [c for c in ref_cols if c not in expect]
    changes = {c: {} for c in expect}
    transitions = {c: {} for c in expect}
    first = True
    for y in sorted(set(table.index)):
        r = pd.read_parquet(ref_path, filters=[("YEAR", "==", y)]).reset_index(drop=True)
        c = pd.read_parquet(cand_path, filters=[("YEAR", "==", y)])[ref_cols].reset_index(drop=True)
        if first:
            dr, dc = r.dtypes.astype(str), c.dtypes.astype(str)
            bad = [k for k in fixed if dr[k] != dc[k]]
            if bad:
                print("FAIL 2 dtypes:\n", pd.DataFrame({"reference": dr, "candidate": dc}).loc[bad])
                return 1
            for k in expect:
                if dr[k] != dc[k]:
                    print(f"NOTE 2 dtype of expected-change column {k}: {dr[k]} -> {dc[k]}")
            print("PASS 2 dtypes (all non-expected columns identical)")
            first = False
        if len(r) != len(c):
            print(f"FAIL 3 row count {y}: reference {len(r):,} candidate {len(c):,}")
            return 1
        try:
            pd.testing.assert_frame_equal(r[fixed], c[fixed], check_exact=True, check_dtype=True)
        except AssertionError as e:
            print(f"FAIL 4 values in {y}: {str(e)[:500]}")
            return 1
        for k in expect:
            eq = same(r[k], c[k])
            n = int((~eq).sum())
            if n and y not in in_years:
                print(f"FAIL 4 expected-change column {k} differs in {y} ({n:,} rows), "
                      f"outside the allowed years {sorted(in_years)}")
                return 1
            if n:
                changes[k][y] = n
                pairs = pd.DataFrame({"from": label(r.loc[~eq, k]), "to": label(c.loc[~eq, k])})
                for (a, b), m in pairs.value_counts().items():
                    transitions[k][(a, b)] = transitions[k].get((a, b), 0) + int(m)
    print("PASS 3 row counts per year")
    if expect:
        print(f"PASS 4 all values equal except {expect}, and those differ only in {sorted(in_years)}")
        for k in expect:
            per_year = ", ".join(f"{y}: {n:,}" for y, n in changes[k].items()) or "none"
            print(f"     {k}: changed cells by year: {per_year}")
            top = sorted(transitions[k].items(), key=lambda t: -t[1])[:6]
            for (a, b), m in top:
                print(f"        {a!r} -> {b!r}: {m:,}")
            if len(transitions[k]) > 6:
                print(f"        ... {len(transitions[k]) - 6} more distinct changes")
    else:
        print("PASS 4 all values equal, row by row, every year")
    if ref_years != cand_years:
        print("FAIL 5 year blocks appear in a different order:", ref_years, cand_years)
        return 1
    print("PASS 5 row order of year blocks matches")
    if require:
        absent = [(k, y) for k in expect for y in sorted(in_years) if not changes[k].get(y)]
        if absent:
            print("FAIL 6 expected changes absent:",
                  ", ".join(f"{k} in {y}" for k, y in absent))
            return 1
        print(f"PASS 6 every expected-change column changed in every year {sorted(in_years)}")
    return 0


def opt(args, name):
    if name in args:
        i = args.index(name)
        val = args[i + 1].split(",")
        del args[i:i + 2]
        return val
    return []


if __name__ == "__main__":
    args = sys.argv[1:]
    ignore = opt(args, "--ignore-extra")
    expect = opt(args, "--expect-changes")
    in_years = {int(y) for y in opt(args, "--in-years")}
    require = "--require-changes" in args
    if require:
        args.remove("--require-changes")
    if expect and not in_years:
        print("usage error: --expect-changes needs --in-years")
        sys.exit(2)
    if require and not expect:
        print("usage error: --require-changes needs --expect-changes and --in-years")
        sys.exit(2)
    if len(args) != 2:
        print("usage error: need exactly REFERENCE.parquet and CANDIDATE.parquet")
        sys.exit(2)
    sys.exit(main(args[0], args[1], ignore, expect, in_years, require))
