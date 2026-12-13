# County data for the Stats tab

These small files are read by `stats_tab.py` at runtime with pandas only.
They were built on a Mac by `scripts/build_county_data.py` (geopandas +
libpysal in a throwaway venv). The server never needs geopandas.

| File | Contents |
|---|---|
| `county_population.csv` | `FIPS`, `POP2001` ... `POP2024` (resident population, July 1 estimates) |
| `county_meta.csv` | `FIPS`, `NAME`, `STATE_FIPS`, `N_NEIGHBORS` |
| `county_queen_adjacency.json` | `{FIPS: [neighbor FIPS, ...]}`, queen contiguity, symmetric |
| `fars_county_crosswalk.json` | FARS county codes that changed, mapped to the analysis units |

Analysis units: the 3,143 counties and county equivalents of the 50 states
plus DC in the 2020 Census cartographic boundary file, with Chugach (02063) and
Copper River (02066) merged back into one unit `02261` (Valdez-Cordova).
Total: 3,142 units. Territories are excluded.

## Sources

All downloaded from the U.S. Census Bureau on 2026-12-13 03:51 UTC
(2026-12-12 local time).

| Use | URL | SHA-256 |
|---|---|---|
| Population 2001-2009 (2000-2010 intercensal estimates) | https://www2.census.gov/programs-surveys/popest/datasets/2000-2010/intercensal/county/co-est00int-tot.csv | `273e56203b61c2ccfb05a54c9b2b025b0521e3764b175469ca22bcad4b6ae8f6` |
| Population 2010-2020 (2010-2020 intercensal estimates, column `POPESTIMATE`, `YEAR` codes 2-12 = July 1 2010-2020) | https://www2.census.gov/programs-surveys/popest/datasets/2010-2020/intercensal/county/asrh/cc-est2020int-agesex-all.csv | `c32ec8c76125c795946066da3b371d9a67c7afe83765cb56bf4557ca49797a88` |
| Population 2021-2024 (Vintage 2024 postcensal estimates) | https://www2.census.gov/programs-surveys/popest/datasets/2020-2024/counties/totals/co-est2024-alldata.csv | `abcc8720d669e793bbfdcd440eeec37a78db3b452adbe4ccd1eadf7c72b522b9` |
| County boundaries (2020 cartographic boundary file, 1:500,000) | https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_county_500k.zip | `1a45c87a5a0c322514c9d5c9ebcba5eb9df313bd38962f6db56107ba0ccacc6f` |

The raw downloads are not committed. Re-download them from the URLs above and
check the SHA-256 values to rebuild.

## How years are handled

Each year 2001 to 2024 has its own July 1 estimate. For a filter that selects
several years, crash counts are summed over the selected years and the
exposure is person-years: the SUM of the yearly populations over the same
years (equal to number of years x average population). The reported rate is
therefore crashes per 100,000 person-years, which is the average annual rate
per 100,000 residents.

This matters for the empirical Bayes step: its shrinkage depends on the
exposure, so using the plain average population with multi-year crash totals
would under-shrink small counties. Person-years is the correct exposure.

## Code changes and adjustments (all documented in the build script)

- Valdez-Cordova, AK (02261) was split in 2019 into 02063 and 02066. These are
  merged back into one unit so no population had to be split by assumption.
- Renamed: Wade Hampton 02270 to Kusilvak 02158 (2015); Shannon 46113 to
  Oglala Lakota 46102 (2015).
- Merged: Bedford city 51515 into Bedford County 51019 (2013); Clifton Forge
  51560 into Alleghany 51005 (2001).
- Pre-2010 Alaska codes 02201, 02232, 02280 were split across several current
  units. FARS crashes with these codes cannot be placed in one unit; the Stats
  tab drops them and reports the count.
- **Connecticut 2021-2024 is an estimate made here, not a Census number.**
  Vintage 2024 publishes Connecticut only by its 9 new planning regions. The 8
  old counties are kept as units (they match the 2020 boundaries). For each of
  2021-2024, the official Connecticut state total from Vintage 2024 is split
  across the 8 old counties in proportion to their July 1 2020 intercensal
  populations.
- Counties with no queen neighbors in the 500k boundary file (shorelines do not
  touch across water): Aleutians West AK, Hawaii, Honolulu, Kauai HI, Dukes and
  Nantucket MA, Richmond NY (Staten Island), San Juan WA. They are excluded
  from Moran's I and reported as dropped (no neighbors).

## Sanity checks run at build time

- US total, 2020: 331,449,390 (expected about 331 million). 2001: 284,968,955.
  2024: 340,110,986.
- Every unit has a positive population in every year; the population and
  boundary unit lists match exactly; adjacency is symmetric.
- Spot checks: Los Angeles 06037 has 4 neighbors (06029, 06059, 06071, 06111);
  the Four Corners corner-only link (Apache AZ to Montezuma CO) is present;
  Loving TX 2020 population is 64.
