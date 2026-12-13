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

## One-time setup (do these once)
1. mkdir -p ~/.ssh && mv ~/Documents/myquestprojectkey.pem ~/.ssh/ && chmod 400 ~/.ssh/myquestprojectkey.pem
2. scripts/pull_live.sh  then  diff _server_snapshot/app.py app.py
   The server file is the truth. Copy it over app.py (after reviewing), commit it as the new baseline.
3. Put the Maps key in the service env only. Remove it from app.py. Restrict it by referrer in Google Cloud.
4. git fetch; reconcile with origin/main (2 remote commits you do not have). Do not force push.
5. Rebase feature/stats-tab onto the new baseline before merging.

## Not verified yet
- scripts were syntax-checked only, never run (the cloud sandbox could not reach the server).
- staging.sh assumes /home/ubuntu/venv/bin/bokeh and the app URL path /app. Check on first run.
- deploy.sh health check assumes the app is on localhost:5006. Check nginx/service config.
