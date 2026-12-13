import re                                                                                                                                                        
import pandas as pd                                                                                                                                              
import numpy as np
                                       
STATE_CODES = {                  
    1:'Alabama',2:'Alaska',4:'Arizona',5:'Arkansas',6:'California',    
    8:'Colorado',9:'Connecticut',10:'Delaware',11:'District of Columbia',
    12:'Florida',13:'Georgia',15:'Hawaii',16:'Idaho',17:'Illinois',            
    18:'Indiana',19:'Iowa',20:'Kansas',21:'Kentucky',22:'Louisiana',            
    23:'Maine',24:'Maryland',25:'Massachusetts',26:'Michigan',
    27:'Minnesota',28:'Mississippi',29:'Missouri',30:'Montana',                                                                                                  
    31:'Nebraska',32:'Nevada',33:'New Hampshire',34:'New Jersey',                                                                                                
    35:'New Mexico',36:'New York',37:'North Carolina',38:'North Dakota',        
    39:'Ohio',40:'Oklahoma',41:'Oregon',42:'Pennsylvania',                      
    44:'Rhode Island',45:'South Carolina',46:'South Dakota',47:'Tennessee',    
    48:'Texas',49:'Utah',50:'Vermont',51:'Virginia',53:'Washington',
    54:'West Virginia',55:'Wisconsin',56:'Wyoming'
}                                                                              
                                                                               
S3_BASE_PATH = "farsincidents/tempdata/"
fs = None  # S3 connection, created in main() so this file can be imported by tests
k = 6378137

ACC_COLS = ['ST_CASE','YEAR','STATE','COUNTY','MONTH','DAY','HOUR','LATITUDE','LONGITUD','FATALS','PEDS']
VEH_COLS = ['ST_CASE','DR_DRINK']
PER_COLS = ['ST_CASE','PER_TYP','AGE']

# Memory: process ONE year at a time and read only the needed columns. The
# output (rows, row order, columns, column order, dtypes, values) is meant to
# be identical to the previous all-years-at-once version; see
# scripts/compare_cache.py for the check.

def find_files(name):
    """Same glob and de-duplication as before, so file (and row) order is unchanged."""
    pat = "".join(f"[{c.upper()}{c.lower()}]" for c in name)
    return list({f.lower(): f for f in (
        fs.glob(S3_BASE_PATH + f"FARS*NationalCSV/*{pat}.csv") +
        fs.glob(S3_BASE_PATH + f"FARS*NationalCSV/*{pat}.CSV")
    )}.values())

def folder_year(f):
    m = re.search(r"FARS(\d{4})NationalCSV", f, re.IGNORECASE)
    if not m:
        raise SystemExit(f"ABORT: cannot read year from path {f}")
    return int(m.group(1))

def by_year(files, kind):
    out = {}
    for f in files:
        y = folder_year(f)
        if y in out:
            raise SystemExit(f"ABORT: two {kind} files for {y}: {out[y]} and {f}")
        out[y] = f
    return out


# CSV header names are normalized the same way for accident, vehicle and
# person files, before any column is matched:
#   1. a leading UTF-8 byte-order mark is removed, whether it arrives as U+FEFF
#      or, as happens with encoding="latin1", as the three characters
#      U+00EF U+00BB U+00BF. The 2021 and 2022 accident files start with one;
#      it was glued to "STATE", so STATE was silently dropped for those years.
#   2. surrounding whitespace is removed.
#   3. names are upper-cased (2001-2007 accident files use "latitude").
# Then a duplicate name, or a required column that is still missing, ABORTS
# the build instead of silently producing an all-NaN column.
BOM_PREFIXES = ("\ufeff", "\u00ef\u00bb\u00bf")

def clean_header(name):
    n = str(name)
    for bom in BOM_PREFIXES:
        if n.startswith(bom):
            n = n[len(bom):]
            break
    return n.strip().upper()

def read_needed(path, needed):
    """Read only the `needed` columns of a FARS CSV, matched by normalized name."""
    t = pd.read_csv(path, encoding="latin1", low_memory=False,
                    usecols=lambda c: clean_header(c) in needed)
    t.columns = [clean_header(c) for c in t.columns]
    dups = sorted(set(t.columns[t.columns.duplicated()]))
    if dups:
        raise SystemExit(f"ABORT: {path} has duplicate columns after normalizing: {dups}")
    missing = [c for c in needed if c not in t.columns]
    if missing:
        raise SystemExit(f"ABORT: {path} is missing required columns {missing}")
    return t

AGE_GROUPS = [("HAS_CHILD", 0, 15), ("HAS_YOUTH", 16, 20), ("HAS_ADULT", 21, 59), ("HAS_OLDER", 60, 120)]

def build_year(acc_file):
    yr = folder_year(acc_file)
    print("Reading accident:", acc_file)
    a = read_needed(f"s3://{acc_file}", ACC_COLS)
    a = a[ACC_COLS]
    acc_cols = list(a.columns)
    # Per-year merging equals the old global merge only if every crash's YEAR
    # matches its folder year (vehicle/person YEAR comes from the folder).
    if (a["YEAR"] != yr).any():
        raise SystemExit(f"ABORT: YEAR values in {acc_file} differ from folder year {yr}")

    veh_file = vehicle_by_year.get(yr)
    if veh_file:
        v = read_needed(f"s3://{veh_file}", VEH_COLS)
        v["YEAR"] = yr
        drunk_counts = v[v["DR_DRINK"]==1].groupby(["YEAR","ST_CASE"]).size().reset_index(name="DRUNK_DR")
        del v
        a = pd.merge(a, drunk_counts, on=["YEAR","ST_CASE"], how="left")
    else:
        a["DRUNK_DR"] = np.nan
    a["DRUNK_DR"] = a["DRUNK_DR"].fillna(0).astype(int)

    per_file = person_by_year.get(yr)
    if per_file:
        print("Reading person:", per_file)
        per = read_needed(f"s3://{per_file}", PER_COLS)
        per["YEAR"] = yr
    else:
        per = pd.DataFrame({"ST_CASE": pd.Series(dtype="int64"), "PER_TYP": pd.Series(dtype="int64"),
                            "AGE": pd.Series(dtype="int64"), "YEAR": pd.Series(dtype="int64")})

    # cyclists
    cyclist_counts = per[per["PER_TYP"]==6].groupby(["YEAR","ST_CASE"]).size().reset_index(name="PBICYC")
    a = pd.merge(a, cyclist_counts, on=["YEAR","ST_CASE"], how="left")
    a["PBICYC"] = a["PBICYC"].fillna(0).astype(int)

    # age groups -- flag if ANY person in crash belongs to each group
    # unknown/invalid ages are 998, 999 -- exclude
    per_age = per[per["AGE"] < 998].copy()
    del per
    for col, lo, hi in AGE_GROUPS:
        grp = per_age[(per_age["AGE"] >= lo) & (per_age["AGE"] <= hi)]
        flags = grp.groupby(["YEAR","ST_CASE"]).size().reset_index(name=col)
        flags[col] = 1
        a = pd.merge(a, flags, on=["YEAR","ST_CASE"], how="left")
    # KNOWN QUIRK kept for identical output: as before, only the LAST group
    # (HAS_OLDER) is filled with 0 and cast to int; the others keep NaN.
    a[col] = a[col].fillna(0).astype(int)

    # coordinates
    a = a[
        (a["LATITUDE"].notna()) & (a["LONGITUD"].notna()) &
        (a["LATITUDE"] != 0)    & (a["LONGITUD"] != 0)
    ]
    continental = ((a["LONGITUD"]>=-130)&(a["LONGITUD"]<=-65)&(a["LATITUDE"]>=23)&(a["LATITUDE"]<=50))
    alaska      = ((a["LONGITUD"]>=-180)&(a["LONGITUD"]<=-129)&(a["LATITUDE"]>=50)&(a["LATITUDE"]<=73))
    hawaii      = ((a["LONGITUD"]>=-162)&(a["LONGITUD"]<=-153)&(a["LATITUDE"]>=17)&(a["LATITUDE"]<=23))
    return a[continental|alaska|hawaii], acc_cols

def main():
    global fs, vehicle_by_year, person_by_year
    import s3fs
    fs = s3fs.S3FileSystem()
    accident_files = find_files("accident")
    vehicle_by_year = by_year(find_files("vehicle"), "vehicle")
    person_by_year = by_year(find_files("person"), "person")
    by_year(accident_files, "accident")  # same duplicate check

    frames, acc_col_lists = [], []
    for f in accident_files:
        part, cols = build_year(f)
        frames.append(part)
        acc_col_lists.append(cols)
    df = pd.concat(frames, ignore_index=True)
    del frames
    # Column order exactly as the old global concat produced it.
    acc_order = list(pd.concat([pd.DataFrame(columns=c) for c in acc_col_lists]).columns)
    df = df[acc_order + ["DRUNK_DR", "PBICYC"] + [c for c, _, _ in AGE_GROUPS]]

    df["x"] = df["LONGITUD"] * (k * 3.141592653589793 / 180)
    df["y"] = np.log(np.tan((90 + df["LATITUDE"]) * 3.141592653589793 / 360)) * k
    df["STATE_NAME"] = df["STATE"].map(STATE_CODES).fillna("Unknown")
    df["YEAR_STR"]   = df["YEAR"].astype(str)
    # Same rule as the old row-wise assign_color, vectorized (the old apply was the memory peak).
    df["color"]      = np.select([df["DRUNK_DR"] > 0, df["PBICYC"] > 0, df["PEDS"] > 0],
                                 ["#ff4444", "#00d4ff", "#ffd700"], default="#ff8c00")
    df["HOUR_STR"]   = df["HOUR"].apply(lambda h: f"{int(h):02d}:00" if pd.notna(h) and 0<=h<=23 else "Unknown")
    if "PEDS" not in df.columns: df["PEDS"] = 0
    df["PEDS"] = pd.to_numeric(df["PEDS"], errors="coerce").fillna(0).astype(int)

    print("Final rows:", len(df))
    print("Columns:", df.columns.tolist())
    # Writes to a NEW file. Production reads fars_cache.parquet; swap only after verifying.
    df.to_parquet("/home/ubuntu/fars_cache_new.parquet", index=False)
    print("Cache saved!")


if __name__ == "__main__":
    main()
