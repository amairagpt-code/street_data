"""Header handling in build_cache.py. Tiny synthetic CSVs; no S3, no parquet."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build_cache as bc  # noqa: E402  (importable: S3 is only touched in main())

BOM = b"\xef\xbb\xbf"
ACC_HEADER = "STATE,COUNTY,ST_CASE,YEAR,MONTH,DAY,HOUR,LATITUDE,LONGITUD,FATALS,PEDS,EXTRA"
ACC_ROWS = ["6,37,60001,2021,1,2,3,34.05,-118.25,1,0,x",
            "48,201,480002,2021,5,6,22,29.76,-95.37,2,1,y"]


def write(path, header, rows, bom=False):
    data = (header + "\n" + "\n".join(rows) + "\n").encode("latin1")
    path.write_bytes((BOM if bom else b"") + data)
    return path


def test_bom_header_parses_state(tmp_path):
    f = write(tmp_path / "accident.csv", ACC_HEADER, ACC_ROWS, bom=True)
    # the bug, reproduced: the old upper-case-only matching loses STATE
    raw = pd.read_csv(f, encoding="latin1")
    assert "STATE" not in raw.columns.str.upper()
    assert raw.columns[0] == "\u00ef\u00bb\u00bfSTATE"
    # the fix
    t = bc.read_needed(f, bc.ACC_COLS)
    assert "STATE" in t.columns
    assert t["STATE"].tolist() == [6, 48]
    assert t["ST_CASE"].tolist() == [60001, 480002]
    assert "EXTRA" not in t.columns


def test_same_file_without_bom_gives_same_frame(tmp_path):
    a = bc.read_needed(write(tmp_path / "a.csv", ACC_HEADER, ACC_ROWS, bom=True), bc.ACC_COLS)
    b = bc.read_needed(write(tmp_path / "b.csv", ACC_HEADER, ACC_ROWS, bom=False), bc.ACC_COLS)
    pd.testing.assert_frame_equal(a, b)


@pytest.mark.parametrize("raw,clean", [
    ("\ufeffSTATE", "STATE"),                    # BOM decoded as UTF-8
    ("\u00ef\u00bb\u00bfSTATE", "STATE"),        # BOM decoded as latin1
    ("latitude", "LATITUDE"),                    # lower case (2001-2007 files)
    ("  ST_CASE ", "ST_CASE"),                   # surrounding whitespace
    ("\ufeff st_case", "ST_CASE"),               # combinations
    ("STATENAME", "STATENAME"),                  # unrelated names are left alone
])
def test_clean_header_variants(raw, clean):
    assert bc.clean_header(raw) == clean


def test_bom_only_stripped_at_start():
    mid = "ST\u00ef\u00bb\u00bfATE"
    assert bc.clean_header(mid) == mid.upper() != "STATE"  # not stripped, just upper-cased


def test_lowercase_and_whitespace_headers_parse(tmp_path):
    hdr = "state , county,st_case,year,month,day,hour,latitude,longitud,fatals,peds"
    t = bc.read_needed(write(tmp_path / "a.csv", hdr, [r.rsplit(",", 1)[0] for r in ACC_ROWS]), bc.ACC_COLS)
    assert t["STATE"].tolist() == [6, 48] and t["LATITUDE"].tolist() == [34.05, 29.76]


def test_missing_required_column_aborts(tmp_path):
    hdr = ACC_HEADER.replace("STATE,", "STATENAME,")
    with pytest.raises(SystemExit, match="missing required columns \\['STATE'\\]"):
        bc.read_needed(write(tmp_path / "a.csv", hdr, ACC_ROWS), bc.ACC_COLS)


def test_duplicate_after_normalizing_aborts(tmp_path):
    hdr = "ST_CASE,DR_DRINK,dr_drink"
    with pytest.raises(SystemExit, match="duplicate columns"):
        bc.read_needed(write(tmp_path / "v.csv", hdr, ["1,0,0"]), bc.VEH_COLS)


def test_vehicle_and_person_use_same_rules(tmp_path):
    v = bc.read_needed(write(tmp_path / "v.csv", "ST_CASE,X,DR_DRINK", ["1,9,1"], bom=True), bc.VEH_COLS)
    p = bc.read_needed(write(tmp_path / "p.csv", "st_case, PER_TYP,AGE", ["1,6,30"]), bc.PER_COLS)
    assert v.to_dict("list") == {"ST_CASE": [1], "DR_DRINK": [1]}
    assert p.to_dict("list") == {"ST_CASE": [1], "PER_TYP": [6], "AGE": [30]}


def test_build_year_end_to_end_with_bom(tmp_path, monkeypatch):
    """A 2021 folder whose accident file has a BOM: STATE must survive build_year."""
    d = tmp_path / "farsincidents/tempdata/FARS2021NationalCSV"
    d.mkdir(parents=True)
    write(d / "accident.csv", ACC_HEADER, ACC_ROWS, bom=True)
    write(d / "vehicle.csv", "ST_CASE,DR_DRINK", ["60001,1", "480002,0"])
    write(d / "person.csv", "ST_CASE,PER_TYP,AGE", ["60001,1,70", "480002,6,10"])
    root = str(tmp_path)
    read_csv = pd.read_csv
    monkeypatch.setattr(bc.pd, "read_csv",
                        lambda path, *a, **k: read_csv(str(path).replace("s3://", root + "/"), *a, **k))
    rel = "farsincidents/tempdata/FARS2021NationalCSV/"
    monkeypatch.setattr(bc, "vehicle_by_year", {2021: rel + "vehicle.csv"}, raising=False)
    monkeypatch.setattr(bc, "person_by_year", {2021: rel + "person.csv"}, raising=False)
    out, cols = bc.build_year(rel + "accident.csv")
    assert cols[:3] == ["ST_CASE", "YEAR", "STATE"]
    assert out["STATE"].tolist() == [6, 48] and out["STATE"].notna().all()
    if "COUNTY" in bc.ACC_COLS:
        assert out["COUNTY"].tolist() == [37, 201]
    assert out["DRUNK_DR"].tolist() == [1, 0] and out["PBICYC"].tolist() == [0, 1]
