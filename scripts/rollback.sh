#!/usr/bin/env bash
# Restore the files saved by the most recent deploy.
set -euo pipefail
cd "$(dirname "$0")/.."; source scripts/config.sh
$SSH "$EC2_HOST" "cd $REMOTE_DIR && S=\$(cat backups/LATEST) && echo restoring \$S && cp -p backups/\$S/*.py . && if [ -d backups/\$S/fars ]; then cp -Rp backups/\$S/fars .; fi && sudo systemctl restart $SERVICE && sleep 3 && systemctl is-active $SERVICE"
