#!/usr/bin/env bash
# Copy what is ACTUALLY running on the server into _server_snapshot/ (read-only on the server).
set -euo pipefail
cd "$(dirname "$0")/.."; source scripts/config.sh
mkdir -p _server_snapshot
rsync -e "$RSYNC_SSH" -av "$EC2_HOST:$REMOTE_DIR/app.py" "$EC2_HOST:$REMOTE_DIR/app_staging.py" "$EC2_HOST:$REMOTE_DIR/build_cache.py" _server_snapshot/ || true
echo "Now: diff _server_snapshot/app.py app.py"
