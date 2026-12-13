# Edit + Deploy Cheat Sheet (FARS Map)

## How the pieces fit
```
raw FARS CSVs  -->  S3: s3://farsincidents/tempdata/FARS<year>NationalCSV/*
                         |
                 build_cache.py   (run on EC2)
                         v
          /home/ubuntu/fars_cache.parquet   (this file is NOT in git and NOT on your laptop)
                         |
                      app.py      (Bokeh server, run on EC2)
                         v
                    the website
```
- `app.py` line ~60 hardcodes the parquet path `/home/ubuntu/fars_cache.parquet`.
- `build_cache.py` hardcodes the S3 bucket path and the same output path.
- Map tiles come from CARTO, geocoding from Nominatim, Street View from Google. Those need internet, not your server.

## FILL IN (I could not find these anywhere in your files)
- EC2 address / SSH key: `ssh -i ~/path/to/key.pem ubuntu@<EC2-HOST>`
- Where the repo lives on EC2: `~/<FOLDER>`
- How the app is started on EC2 (systemd service? screen/tmux? plain `bokeh serve`?): `<COMMAND>`
- Public URL: `<URL>`
- AWS credentials for S3: IAM role on the EC2 instance, or keys in `~/.aws`?

## A. Edit the site
1. Open `website/app.py` in your editor. Change it.
2. Test it locally first (see B). Do not edit live on the server.
3. Commit and push:
   ```bash
   cd ~/Documents/Amaira-DS/website
   git status
   git add app.py build_cache.py requirements.txt
   git commit -m "describe the change"
   git push origin main
   ```

## B. Test locally
`app.py` needs the parquet cache, which only exists on EC2.
```bash
# one-time: copy the cache down
scp -i ~/path/to/key.pem ubuntu@<EC2-HOST>:/home/ubuntu/fars_cache.parquet ~/fars_cache.parquet
```
Then temporarily change line ~60 of `app.py` to `~/fars_cache.parquet` (full path), and run:
```bash
cd ~/Documents/Amaira-DS/website
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
bokeh serve app.py --show
```
Change the path back before you commit. (A cleaner fix is reading the path from an environment variable. Ask Claude to do it.)

## C. Deploy (typical flow, confirm against your EC2 setup)
```bash
ssh -i ~/path/to/key.pem ubuntu@<EC2-HOST>
cd ~/<FOLDER>
git pull origin main
pip install -r requirements.txt        # only if requirements changed
<RESTART COMMAND>                      # e.g. sudo systemctl restart <service>
```
Then load the public URL and check the map renders and the tabs work.

## D. Add a new year of data
1. Download the FARS National CSV zip from NHTSA, unzip to `../data/fars-s3-mirror/FARS<year>NationalCSV/`.
2. Upload: `aws s3 sync ../data/fars-s3-mirror s3://farsincidents/tempdata/`
3. On EC2: `python3 build_cache.py` (rebuilds the parquet).
4. Restart the app. Update the "2001 to 2024" text in `app.py` (search for `2001 to 2024`).

## Known issues to deal with
1. **Google Maps API key is hardcoded in `app.py` (search `apiKey`) and is in your git history on GitHub.**
   In Google Cloud Console, restrict that key by HTTP referrer to your site's domain and to the Maps JavaScript and Street View Static APIs only. If the GitHub repo is public, rotate the key.
2. **GitHub is behind your laptop.** Last known state: local is 44 commits ahead and 2 behind `origin/main` (stale, I could not fetch). Run `git fetch && git status`, pull or rebase the 2 remote commits, then push. Until then, anything that deploys from GitHub gets old code.
3. **`app.py` had uncommitted edits** when I reorganized. They are still there. Review with `git diff app.py` and commit them.
4. **`ML .ipynb` shows as deleted in git** because I moved it to `../archive/street_data-extras/`. Commit the deletion with `git rm "ML .ipynb"` if you do not want it tracked, or move it back.
5. **2024 data is only in `../data/fars-working/`**, not in `fars-s3-mirror/`. Unless S3 already has 2024, the site is missing it despite the "to 2024" text. Check with `aws s3 ls s3://farsincidents/tempdata/`.
6. `build_cache.py` and `app.py` both contain the same state-code and color logic. Change one, change the other.
