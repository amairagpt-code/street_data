# Where to edit and how to deploy (usaccidentheatmap.org)

ONE folder: ~/Documents/Amaira-DS/website   (git repo, origin = github amairagpt-code/street_data)
Edit ONLY files in here. Nothing else on the Mac is part of the site.

## Map
| What                  | Where                                              |
|-----------------------|----------------------------------------------------|
| The app               | app.py (+ stats_tab.py for the Stats tab)          |
| Data rebuild          | build_cache.py (runs on EC2, writes the parquet)   |
| County boundaries     | boundaries/ (for Moran's I)                        |
| Scripts               | scripts/ (config, staging, deploy, rollback)       |
| Old copies, reference | _old/  (staging_copy/, app.py.save). Never edited. |
| Live server snapshot  | _server_snapshot/ (made by scripts/pull_live.sh)   |
| Server                | ubuntu@3.145.145.45, files flat in /home/ubuntu    |
| Service               | systemd "bokeh" behind nginx                       |
| Data on server        | /home/ubuntu/fars_cache.parquet (NOT in git)       |
| Secrets               | env vars in the bokeh service: FARS_DATA_PATH, GOOGLE_MAPS_API_KEY |
| SSH key               | ~/.ssh/myquestprojectkey.pem (chmod 400)           |

## The loop
1. Edit app.py / stats_tab.py.
2. scripts/staging.sh   then open http://localhost:5007/app  (production untouched)
   scripts/staging.sh stop   when done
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

## Still open
1. Restrict the Google Maps key by HTTP referrer in Google Cloud (it is in old GitHub history).
2. Test scripts/rollback.sh once, on purpose, while the site is quiet.
3. The server's /home/ubuntu is itself a git repo. NEVER commit or pull there. Flow is Mac -> GitHub -> deploy.sh.
4. app.py defines SAT_URL / STREET_URL / TILE_OPTIONS twice (harmless). Delete one copy on your next edit.
5. app.py still hardcodes /home/ubuntu/fars_cache.parquet. Only the Maps key comes from the environment.

## Verified vs not
- Verified by running: pull_live.sh, staging.sh (start, stop), deploy.sh (no-op).
- Not run yet: rollback.sh, deploy.sh with a real change, build_cache.py from this folder.
