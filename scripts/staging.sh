#!/usr/bin/env bash
# Run your local code on the server at port $STAGING_PORT (5007) WITHOUT touching production.
#
# Usage:
#   scripts/staging.sh start    rsync app files + boundaries/, start staging detached, show log
#   scripts/staging.sh tunnel   open ssh tunnel to localhost:$STAGING_PORT (Ctrl-C closes it)
#   scripts/staging.sh stop     kill whatever listens on $STAGING_PORT (by port, never by name)
#   scripts/staging.sh status   show what listens on $STAGING_PORT and the last 5 log lines
#
# Optional: STAGING_CACHE=/abs/path/on/server.parquet scripts/staging.sh start
#   runs staging with FARS_CACHE_PATH set to that file (checked to exist first).
#   Unset: staging reads the live cache, like production.
#
# Environment values from the bokeh service are passed through to the staging
# process but never printed (they include GOOGLE_MAPS_API_KEY).
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck source=scripts/config.sh
source scripts/config.sh

LOG=/tmp/staging.log
PORT="${STAGING_PORT:-}"

usage() { sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }

case "$PORT" in
  ''|*[!0-9]*) echo "STAGING_PORT must be a number (got '$PORT')." >&2; exit 1 ;;
esac
if [ "$PORT" = "5006" ]; then
  echo "Refusing: STAGING_PORT is 5006, the production port." >&2; exit 1
fi

# Run a command on the server. -n: never read local stdin, so ssh cannot hang on it.
remote() {
  # shellcheck disable=SC2086  # $SSH is intentionally a multi-word command
  $SSH -n "$EC2_HOST" "$1"
}

# Remote snippet: PIDs listening on $PORT (empty if none). Port-based only.
PIDS_ON_PORT="ss -ltnpH 'sport = :$PORT' | grep -o 'pid=[0-9]*' | cut -d= -f2 | sort -u"

do_stop() {
  remote "
    pids=\$($PIDS_ON_PORT)
    if [ -z \"\$pids\" ]; then
      if ss -ltnH 'sport = :$PORT' | grep -q .; then
        echo 'Something listens on port $PORT but its PID is not visible to this user. Not killing.'; exit 1
      fi
      echo 'Nothing listens on port $PORT.'; exit 0
    fi
    for p in \$pids; do
      echo \"Killing PID \$p (\$(ps -o comm= -p \$p)) listening on port $PORT\"
      kill \$p
    done
    for i in 1 2 3 4 5 6 7 8 9 10; do
      [ -z \"\$($PIDS_ON_PORT)\" ] && { echo 'Stopped. Port $PORT is free.'; exit 0; }
      sleep 1
    done
    echo 'Port $PORT is still in use after 10 s. Check with: scripts/staging.sh status'; exit 1
  "
}

do_start() {
  local cache_env=""
  if [ -n "${STAGING_CACHE:-}" ]; then
    case "$STAGING_CACHE" in
      /*) ;;
      *) echo "STAGING_CACHE must be an absolute path on the server." >&2; exit 1 ;;
    esac
    case "$STAGING_CACHE" in
      *[!A-Za-z0-9._/-]*) echo "STAGING_CACHE may only contain letters, digits, . _ / -" >&2; exit 1 ;;
    esac
    if ! remote "test -f '$STAGING_CACHE'"; then
      echo "Aborting: STAGING_CACHE file not found on server: $STAGING_CACHE" >&2; exit 1
    fi
    echo "Staging will use cache: $STAGING_CACHE"
    cache_env="FARS_CACHE_PATH=$STAGING_CACHE"
  else
    echo "Staging will use the live cache (STAGING_CACHE not set)."
  fi

  local files="" f
  for f in $APP_FILES; do [ -e "$f" ] && files="$files $f"; done
  remote "mkdir -p $REMOTE_DIR/staging"
  # shellcheck disable=SC2086  # $files is a space-separated list of plain file names
  rsync -e "$RSYNC_SSH" -av --exclude=__pycache__ $files "$EC2_HOST:$REMOTE_DIR/staging/"
  rsync -e "$RSYNC_SSH" -avz boundaries/ "$EC2_HOST:$REMOTE_DIR/staging/boundaries/"

  echo "Stopping any previous staging process on port $PORT..."
  do_stop

  echo "Starting staging on port $PORT (detached)..."
  remote "
    cd $REMOTE_DIR/staging || exit 1
    setsid nohup env \$(sudo systemctl show $SERVICE -p Environment --value) \
      ENABLE_STATS_TAB=1 $cache_env \
      $REMOTE_DIR/venv/bin/bokeh serve app.py --port $PORT --allow-websocket-origin='*' \
      < /dev/null > $LOG 2>&1 &
    sleep 8
    echo '--- last lines of $LOG ---'
    tail -n 15 $LOG
    echo '--- listening on port $PORT ---'
    ss -ltnH 'sport = :$PORT' | grep -q . && echo yes || echo 'NO (see log above)'
  "
  echo
  echo "Next: scripts/staging.sh tunnel   then open http://localhost:$PORT/app"
}

do_tunnel() {
  echo "Tunnel: http://localhost:$PORT/app   (Ctrl-C closes the tunnel; staging keeps running)"
  # shellcheck disable=SC2086
  $SSH -N -L "$PORT:localhost:$PORT" "$EC2_HOST"
}

do_status() {
  remote "
    echo '--- listening on port $PORT ---'
    out=\$(ss -ltnpH 'sport = :$PORT')
    if [ -n \"\$out\" ]; then echo \"\$out\"; else echo 'nothing'; fi
    echo '--- last 5 lines of $LOG ---'
    tail -n 5 $LOG 2>/dev/null || echo '(no log)'
  "
}

case "${1:-}" in
  start)  do_start ;;
  stop)   do_stop ;;
  tunnel) do_tunnel ;;
  status) do_status ;;
  *)      usage ;;
esac
