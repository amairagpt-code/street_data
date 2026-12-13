#!/usr/bin/env bash
# Run your local code on the server at port 5007 WITHOUT touching production.
# Usage: scripts/staging.sh        start + open tunnel (Ctrl-C closes tunnel)
#        scripts/staging.sh stop   stop the staging process
set -euo pipefail
cd "$(dirname "$0")/.."; source scripts/config.sh
if [ "${1:-}" = "stop" ]; then
  $SSH "$EC2_HOST" 'kill $(cat /tmp/staging.pid) 2>/dev/null; rm -f /tmp/staging.pid; echo stopped'; exit 0
fi
FILES=""; for f in $APP_FILES; do [ -f "$f" ] && FILES="$FILES $f"; done
$SSH "$EC2_HOST" "mkdir -p $REMOTE_DIR/staging"
rsync -e "$RSYNC_SSH" -av $FILES "$EC2_HOST:$REMOTE_DIR/staging/"
rsync -e "$RSYNC_SSH" -avz boundaries/ "$EC2_HOST:$REMOTE_DIR/staging/boundaries/"
$SSH "$EC2_HOST" "kill \$(cat /tmp/staging.pid) 2>/dev/null; cd $REMOTE_DIR/staging && \
  env \$(sudo systemctl show $SERVICE -p Environment --value) ENABLE_STATS_TAB=1 \
  nohup $REMOTE_DIR/venv/bin/bokeh serve app.py --port $STAGING_PORT --allow-websocket-origin='*' \
  > /tmp/staging.log 2>&1 & echo \$! > /tmp/staging.pid; sleep 3; tail -5 /tmp/staging.log"
echo "Open http://localhost:$STAGING_PORT/app  (Ctrl-C to close the tunnel)"
$SSH -N -L $STAGING_PORT:localhost:$STAGING_PORT "$EC2_HOST"
