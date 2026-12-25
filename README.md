# FARS Map

Interactive Bokeh map of fatal US traffic crashes from NHTSA FARS.

## Local development

The local dependency snapshot includes Bokeh 3.9.0, pytest and the reference
libraries used by the spatial statistics tests. It was tested with Python 3.15
on macOS. Production dependencies remain in `requirements.txt`.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-local.txt
.venv/bin/python -m pytest -q
```

Tests create synthetic data and use the checked-in county boundaries.
To preview the full site, put the cache at `fars_cache.parquet` in the repository root
or set `FARS_CACHE_PATH` to an existing file. Run the following command and open
[the static homepage](http://127.0.0.1:5006/) or [the map](http://127.0.0.1:5006/app).

```sh
.venv/bin/python preview.py
```

Running `bokeh serve app.py` alone redirects `/` to `/app`. In production,
Nginx serves the homepage separately. The preview uses the same homepage files
and keeps the map and its WebSocket under `/app`.

Set `ENABLE_STATS_TAB=1` to include Stats. County analysis requires the
`COUNTY` column. Street View uses `GOOGLE_MAPS_API_KEY`. Only use a
browser-restricted key because the map sends it to the client.

## Code guide

- `app.py` assembles one Bokeh document per session. Tests can call
  `build_app(doc, dataset)` without reading production data.
- `fars/data.py` indexes the cache by year and applies `CrashFilters`.
  Use `dataset.rows` for chart totals that include unknown hours and
  `dataset.select` for the map's inclusive time range.
- `fars/tabs/` contains the five main tab builders. Each creates its own
  controls and callbacks. The comparison tab builds the same panel twice.
- `fars/components.py` builds shared controls and translates their values
  into filters. `fars/maps.py` samples points for rendering after totals
  have been calculated. Search and summaries have their own modules.
- `fars/assets/` contains HTML, CSS and the JavaScript for crash details.
- `stats_tab.py` reads the heatmap controls and calls `county_stats.py`.
- `build_cache.py` uses S3 and writes a candidate cache on the server.
  See [the deployment guide](docs/DEPLOY.md) for cache checks and deployment.
