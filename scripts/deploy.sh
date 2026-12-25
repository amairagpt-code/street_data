#!/usr/bin/env bash
# Push app files to PRODUCTION. Backs up the live files first.
# Usage: scripts/deploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."; source scripts/config.sh
git diff --quiet || { echo "Uncommitted changes. Commit first so deploys match git."; exit 1; }
python3 -m compileall -q app.py fars stats_tab.py county_stats.py
FILES=""; for f in $APP_FILES; do [ -e "$f" ] && FILES="$FILES $f"; done
STAMP=$(date +%Y%m%d-%H%M%S)
echo "Deploying: $FILES boundaries/  (commit $(git rev-parse --short HEAD))"
read -r -p "Deploy to PRODUCTION? type yes: " ans; [ "$ans" = "yes" ] || exit 1
$SSH "$EC2_HOST" "mkdir -p $REMOTE_DIR/backups/$STAMP && cd $REMOTE_DIR && cp -Rp $FILES backups/$STAMP/ 2>/dev/null; [ -d boundaries ] && cp -rp boundaries backups/$STAMP/; echo $STAMP > backups/LATEST"
rsync -e "$RSYNC_SSH" -av --exclude=__pycache__ $FILES "$EC2_HOST:$REMOTE_DIR/"
rsync -e "$RSYNC_SSH" -avz boundaries/ "$EC2_HOST:$REMOTE_DIR/boundaries/"
$SSH "$EC2_HOST" "sudo systemctl restart $SERVICE; sleep 4; systemctl is-active $SERVICE; curl -s -o /dev/null -w 'HTTP %{http_code}\n' http://localhost:5006/app || true"
echo "If broken: scripts/rollback.sh"
