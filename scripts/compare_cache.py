"""Prove two FARS cache parquets are identical (optionally ignoring added columns).

Usage:
    python scripts/compare_cache.py REFERENCE.parquet CANDIDATE.parquet [--ignore-extra COUNTY,...]

Checks, in order (stops at the first failure, exit code 1):
  1. column list and order (candidate minus ignored extras == reference)
  2. dtypes of every shared column
  3. row count per YEAR, and total
  4. every value, row by row in file order (NaN == NaN), one year at a time

Read-only. Loads one year at a time to keep memory low.
"""
import sys

import pandas as pd
import pyarrow.parquet as pq


def main(ref_path, cand_path, ignore):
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

    ref = pd.read_parquet(ref_path, columns=["YEAR"]).YEAR
    cand = pd.read_parquet(cand_path, columns=["YEAR"]).YEAR
    rc, cc = ref.value_counts().sort_index(), cand.value_counts().sort_index()
    table = pd.DataFrame({"reference": rc, "candidate": cc}).fillna(0).astype(int)
    table["diff"] = table.candidate - table.reference
    print(table.to_string())
    print(f"total reference {len(ref):,}  candidate {len(cand):,}")

    ref_years = list(dict.fromkeys(ref.tolist()))  # file order of years
    cand_years = list(dict.fromkeys(cand.tolist()))
    del ref, cand

    first_dtypes = True
    for y in sorted(set(table.index)):
        r = pd.read_parquet(ref_path, filters=[("YEAR", "==", y)])
        c = pd.read_parquet(cand_path, filters=[("YEAR", "==", y)])[ref_cols]
        if first_dtypes:
            dr, dc = r.dtypes.astype(str), c.dtypes.astype(str)
            if not (dr == dc).all():
                print("FAIL 2 dtypes:\n", pd.DataFrame({"reference": dr, "candidate": dc})[dr != dc])
                return 1
            print("PASS 2 dtypes")
            first_dtypes = False
        if len(r) != len(c):
            print(f"FAIL 3 row count {y}: reference {len(r):,} candidate {len(c):,}")
            return 1
        try:
            pd.testing.assert_frame_equal(r.reset_index(drop=True), c.reset_index(drop=True),
                                          check_exact=True, check_dtype=True)
        except AssertionError as e:
            print(f"FAIL 4 values in {y}: {str(e)[:500]}")
            return 1
    print("PASS 3 row counts per year")
    print("PASS 4 all values equal, row by row, every year")
    if ref_years != cand_years:
        print("NOTE year blocks appear in a different order in the two files:",
              ref_years, cand_years)
        return 1
    print("PASS row order of year blocks matches")
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    ignore = []
    if "--ignore-extra" in args:
        i = args.index("--ignore-extra")
        ignore = args[i + 1].split(",")
        del args[i:i + 2]
    sys.exit(main(args[0], args[1], ignore))
