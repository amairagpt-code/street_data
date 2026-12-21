Generated 2026-12-13 from the 821,002-crash COUNTY cache (2001 to 2024).
Command: python3 scripts/fips_reconciliation.py ~/Documents/Amaira-DS/data/census_raw ~/Documents/Amaira-DS/data/county_build/fars_counts.csv --md ~/Documents/Amaira-DS/data/county_build/FIPS_RECONCILIATION_full.md
Not shipped to the server.

# FIPS reconciliation

FARS crashes in cache: 821,002  |  years 2001-2024
Connecticut planning-region years in FARS: none

## A. Crash share by category

| Category | Action | Crashes | Share |
|---|---|---:|---:|
| Matched a 2020 county directly | keep | 820,730 | 99.967% |
| Old code mapped to its current county (verified Census change) | map | 187 | 0.023% |
| County not recorded in FARS (code 0, 997, 998 or 999) | drop | 63 | 0.008% |
| Alaska code split across several current units (2007-2008) | drop | 22 | 0.003% |
| Connecticut planning-region code (cannot map to old counties) | drop | 0 | 0.000% |
| Connecticut old-county code in a year that also uses planning regions | drop | 0 | 0.000% |
| State code missing | drop | 0 | 0.000% |
| State outside the 50 states and DC | drop | 0 | 0.000% |
| Code not in the boundary file and not in any known change list | drop | 0 | 0.000% |

**Dropped: 85 (0.010%). Recoded: 187 (0.023%). Total affected: 272 (0.033%).**

## B. Every FARS code that is not a direct match to a 2020 county

| Raw FIPS | Category | Action | Mapped to | Crashes | Years |
|---|---|---|---|---:|---|
| 02201 | split_code | drop |  | 13 | 2004, 2007-2010, 2012-2013, 2015-2019 |
| 02232 | split_code | drop |  | 3 | 2002, 2016-2017 |
| 02280 | split_code | drop |  | 6 | 2001, 2003-2004, 2016, 2018 |
| 02000 | unknown_county | drop |  | 4 | 2003-2004, 2019 |
| 02997 | unknown_county | drop |  | 1 | 2019 |
| 06000 | unknown_county | drop |  | 1 | 2001 |
| 06999 | unknown_county | drop |  | 1 | 2001 |
| 10000 | unknown_county | drop |  | 5 | 2002, 2006-2007, 2012-2013 |
| 12000 | unknown_county | drop |  | 7 | 2002-2004 |
| 12999 | unknown_county | drop |  | 1 | 2005 |
| 13000 | unknown_county | drop |  | 3 | 2001, 2004-2005 |
| 16000 | unknown_county | drop |  | 2 | 2002 |
| 17000 | unknown_county | drop |  | 1 | 2001 |
| 19000 | unknown_county | drop |  | 5 | 2003, 2005, 2013-2014 |
| 20000 | unknown_county | drop |  | 1 | 2002 |
| 22000 | unknown_county | drop |  | 1 | 2002 |
| 25997 | unknown_county | drop |  | 1 | 2005 |
| 26000 | unknown_county | drop |  | 3 | 2001-2002, 2004 |
| 28000 | unknown_county | drop |  | 1 | 2003 |
| 30000 | unknown_county | drop |  | 3 | 2002-2003, 2019 |
| 30999 | unknown_county | drop |  | 1 | 2005 |
| 35000 | unknown_county | drop |  | 5 | 2001, 2004-2005 |
| 39000 | unknown_county | drop |  | 1 | 2002 |
| 39999 | unknown_county | drop |  | 1 | 2002 |
| 42000 | unknown_county | drop |  | 3 | 2004-2005, 2013 |
| 45000 | unknown_county | drop |  | 1 | 2001 |
| 48000 | unknown_county | drop |  | 3 | 2001-2002, 2005 |
| 48999 | unknown_county | drop |  | 1 | 2001 |
| 51000 | unknown_county | drop |  | 4 | 2001-2002, 2016 |
| 55000 | unknown_county | drop |  | 2 | 2012 |
| 02063 | recoded | map | 02261 | 1 | 2023 |
| 02066 | recoded | map | 02261 | 3 | 2023-2024 |
| 02270 | recoded | map | 02158 | 11 | 2007, 2009, 2011, 2013-2015, 2017, 2020 |
| 46113 | recoded | map | 46102 | 167 | 2001-2018, 2020-2023 |
| 51515 | recoded | map | 51019 | 5 | 2002, 2008, 2010-2011 |

## C. Boundary units with no FARS crashes in any year (after mapping)

| FIPS | Name | Pop 2020 |
|---|---|---:|
| 02013 | Aleutians East | 3,417 |
| 02105 | Hoonah-Angoon | 2,363 |
| 02230 | Skagway | 1,242 |
| 02275 | Wrangell | 2,124 |
| 15005 | Kalawao | 81 |

## D. Raw Census population files vs the boundary units

**2000-2010 intercensal (used for 2001-2009)**  (3143 county codes)

| In file, not a boundary unit | Handling |
|---|---|
| 02270 | recoded to 02158 |
| 46113 | recoded to 46102 |
| 51515 | recoded to 51019 |

| Boundary unit with no value in file | Handling |
|---|---|
| (none) | |

**2010-2020 intercensal (used for 2010-2020)**  (3143 county codes)

| In file, not a boundary unit | Handling |
|---|---|
| 02063 | recoded to 02261 |
| 02066 | recoded to 02261 |

| Boundary unit with no value in file | Handling |
|---|---|
| (none) | |

**Vintage 2024 (used for 2021-2024)**  (3144 county codes)

| In file, not a boundary unit | Handling |
|---|---|
| 02063 | recoded to 02261 |
| 02066 | recoded to 02261 |
| 09110 | Connecticut planning region; old-county values derived (README) |
| 09120 | Connecticut planning region; old-county values derived (README) |
| 09130 | Connecticut planning region; old-county values derived (README) |
| 09140 | Connecticut planning region; old-county values derived (README) |
| 09150 | Connecticut planning region; old-county values derived (README) |
| 09160 | Connecticut planning region; old-county values derived (README) |
| 09170 | Connecticut planning region; old-county values derived (README) |
| 09180 | Connecticut planning region; old-county values derived (README) |
| 09190 | Connecticut planning region; old-county values derived (README) |

| Boundary unit with no value in file | Handling |
|---|---|
| 09001 | derived from CT state total x 2020 shares (README) |
| 09003 | derived from CT state total x 2020 shares (README) |
| 09005 | derived from CT state total x 2020 shares (README) |
| 09007 | derived from CT state total x 2020 shares (README) |
| 09009 | derived from CT state total x 2020 shares (README) |
| 09011 | derived from CT state total x 2020 shares (README) |
| 09013 | derived from CT state total x 2020 shares (README) |
| 09015 | derived from CT state total x 2020 shares (README) |

