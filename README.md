# FARS Map (street_data)

Interactive map of every fatal US traffic crash 2001 to 2024 (NHTSA FARS data), built with Bokeh.

- `app.py`          the Bokeh server app (the website)
- `build_cache.py`  reads the raw FARS CSVs from S3 and writes `/home/ubuntu/fars_cache.parquet`
- `requirements.txt` Python dependencies

See `CHEATSHEET.md` for how to edit, test, and deploy.
