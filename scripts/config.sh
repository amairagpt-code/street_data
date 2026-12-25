# Shared settings. Edit here only. No secrets in this file.
EC2_HOST="ubuntu@3.145.145.45"
SSH_KEY="${SSH_KEY:-$HOME/.ssh/myquestprojectkey.pem}"
SERVICE="bokeh"
REMOTE_DIR="/home/ubuntu"          # live app.py lives flat here
STAGING_PORT=5007
SSH="ssh -i $SSH_KEY -o StrictHostKeyChecking=accept-new"
RSYNC_SSH="ssh -i $SSH_KEY -o StrictHostKeyChecking=accept-new"
# Files that make up the app. Add new .py modules here.
APP_FILES="app.py stats_tab.py county_stats.py fars"
