# Where to edit and how to deploy (usaccidentheatmap.org)

ONE folder: ~/Documents/Amaira-DS/website   (git repo, origin = github amairagpt-code/street_data)
Edit ONLY files in here. Nothing else on the Mac is part of the site.

## Map
| What                  | Where                                              |
|-----------------------|----------------------------------------------------|
| The app               | app.py, fars/ (including assets), stats_tab.py and county_stats.py          |
| Data rebuild          | build_cache.py (runs on EC2, writes the parquet). NOT shipped by deploy.sh, see "Cache" below |
| County boundaries     | boundaries/ (for Moran's I)                        |
| Scripts               | scripts/ (config, staging, deploy, rollback)       |
| Old copies, reference | _old/  (staging_copy/, app.py.save). Never edited. |
| Live server snapshot  | _server_snapshot/ (made by scripts/pull_live.sh)   |
| Server                | ubuntu@3.145.145.45, files flat in /home/ubuntu    |
| Service               | systemd "bokeh" behind nginx                       |
| Data on server        | /home/ubuntu/fars_cache.parquet (live, NOT in git). See "Cache" below |
| Env vars (app.py)     | GOOGLE_MAPS_API_KEY (secret, in the bokeh service env). FARS_CACHE_PATH (optional, default /home/ubuntu/fars_cache.parquet). ENABLE_STATS_TAB (Stats tab shown only when set to 1; staging sets it, production does not) |
| SSH key               | ~/.ssh/myquestprojectkey.pem (chmod 400)           |

## Every new terminal
    source scripts/config.sh
$SSH is a multi-word string and only works unquoted in bash. In zsh use:
    ssh -i "$SSH_KEY" "$EC2_HOST"

## The loop
1. Edit the relevant module under fars/ or the top-level app or statistics files.
2. Staging on port 5007 (production on 5006 untouched):
       scripts/staging.sh start    rsync app files + boundaries/, start detached, print log tail
       scripts/staging.sh tunnel   ssh tunnel, then open http://localhost:5007/app (Ctrl-C closes it)
       scripts/staging.sh status   what listens on 5007, last 5 log lines
       scripts/staging.sh stop     kill the PID listening on 5007 (by port, never by name; refuses 5006)
   start never opens a tunnel and returns to the prompt by itself. Staging always sets ENABLE_STATS_TAB=1.
   To test another cache: STAGING_CACHE=/home/ubuntu/fars_cache_new.parquet scripts/staging.sh start
   (absolute server path; checked to exist before starting; sets FARS_CACHE_PATH. Unset = live cache.)
   This rewritten script has not been run against the server yet.
3. git add -A && git commit -m "what changed"
4. scripts/deploy.sh    (asks "yes", backs up live files, restarts, health check)
5. Broken? scripts/rollback.sh

## Setup status (done 2026-12-12)
- SSH key lives in ~/.ssh (chmod 400). DONE
- Mac repo baseline = live server code (app.py, build_cache.py identical). DONE
- Mac, GitHub origin/main and the server all at the same commit. DONE
- Old Mac history (47 commits, includes data files) is kept OFF GitHub:
  local branch `mac-history-backup` plus ~/Documents/mac-history-backup.bundle. Do not push it.
- First no-op deploy through scripts/deploy.sh: active, HTTP 200. DONE

## Cache

The local cache builder imports state codes from `fars/constants.py`. Keep the package alongside `build_cache.py` when running this version.
- Live: /home/ubuntu/fars_cache.parquet
  sha256 a66dbe04d7a3af86c80b9d461499c69eb7bce54b1b67d05737f4969e9261e6ff. No COUNTY column.
- COUNTY build, NOT yet swapped in: /home/ubuntu/fars_cache_new.parquet
  sha256 51f826be7a13692468e052dc4b8ff10a98ccaf8ba3a688a7ca173c669ac36822, 821,002 rows.
- build_cache.py is NOT shipped by deploy.sh. The server copy has sha256
  d1046d4d6d4d0cc3af9c96db4daab97cb5debaa9541c463400037f386134feb5.
  The old copy is build_cache.py.old-20261213 (it wrote the LIVE file).

Cache swap procedure:
1. Build to /home/ubuntu/fars_cache_new.parquet (never directly to the live file).
2. Compare, live as reference and _new as candidate:
       python scripts/compare_cache.py /home/ubuntu/fars_cache.parquet /home/ubuntu/fars_cache_new.parquet --ignore-extra COUNTY
   Do NOT continue the swap unless the exit status is 0 (check with: echo $?).
3. If the file was built or edited on the Mac, copy it with rsync --inplace.
4. Check sha256 on both ends; they must match.
5. cp -p a timestamped backup of the live file (e.g. fars_cache.parquet.bak-YYYYMMDD-HHMMSS).
6. mv fars_cache_new.parquet fars_cache.parquet.
7. sudo systemctl restart bokeh.
8. Check systemctl is-active bokeh and HTTP 200 on http://localhost:5006/app.
9. Check the live file's sha256 equals the _new hash from step 4.

## Still open
1. Google Maps key: rotate it and check billing. The GitHub history contains the old key.
2. The server's /home/ubuntu is itself a git repo. NEVER commit or pull there. Flow is Mac -> GitHub -> deploy.sh.

## Verified vs not
- Verified by running: pull_live.sh; deploy.sh no-op; deploy.sh with a real change (commit 799fe41,
  service active, HTTP 200); rollback.sh, tested on purpose (works; it does not restore boundaries/,
  which is harmless); the OLD staging.sh (start, stop); build_cache.py, the server copy.
- Not run yet: the rewritten staging.sh (only passed bash -n, never run against the server);
  build_cache.py from this folder.
