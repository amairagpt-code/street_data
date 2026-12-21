#!/usr/bin/env bash
# From the repo root after merging and pulling main:
#   scripts/deploy-homepage.sh --dry-run    # local checks only
#   scripts/deploy-homepage.sh              # confirm production upload
# One-time setup on Ubuntu: the SSH user needs write access to
# /var/www/crashesheatmap/ and its releases/ directory. Configure Nginx
# separately to serve / and the assets below from /var/www/crashesheatmap/current.
# Keep /app and /static on Bokeh. This script never changes server config.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/config.sh

case "${1:-}" in
  --help|-h) sed -n '2,8s/^# //p' scripts/deploy-homepage.sh; exit 0 ;;
  --dry-run|'') ;;
  *) echo "Usage: scripts/deploy-homepage.sh [--dry-run]" >&2; exit 1 ;;
esac
[[ $# -le 1 ]] || exit 1

# Only committed, regular files in this list may enter the web root.
files=(index.html favicon.svg robots.txt sitemap.xml share.png amaira-gupta.webp
       crashes-2024-{450,800,1400,2000}.webp)
commit=$(git rev-parse HEAD)
if [[ -n "$(git status --porcelain --untracked-files=all -- homepage/)" ]]; then
  echo "Commit or remove pending homepage changes first." >&2
  exit 1
fi
tree=$(git ls-tree -r --name-only "$commit:homepage")
for file in "${files[@]}"; do
  [[ -s homepage/$file && ! -L homepage/$file ]] || { echo "Missing or invalid $file" >&2; exit 1; }
done
diff -u <(printf '%s\n' "${files[@]}" | LC_ALL=C sort) \
        <(printf '%s\n' "$tree" | LC_ALL=C sort) || {
  echo "Check the homepage file list and Nginx routes before deploying." >&2
  exit 1
}

archive=$(mktemp)
trap 'rm -f "$archive"' EXIT
git archive --format=tar "$commit:homepage" -- "${files[@]}" > "$archive"
digest=$(shasum -a 256 "$archive" | cut -d' ' -f1)
echo "Homepage from $commit for $EC2_HOST"
tar -tf "$archive"
if [[ ${1:-} == --dry-run ]]; then
  echo "Dry run complete. No network connections made."
  exit 0
fi

# Run on the Ubuntu host, with the archive on stdin. Retain prior releases.
publish() {
  set -euo pipefail
  umask 022
  cd /var/www/crashesheatmap
  exec 9>.deploy.lock
  flock -n 9 || { echo "Another homepage deploy is running." >&2; exit 1; }
  local old="" release path file
  if [[ -L current ]]; then
    old=$(readlink current)
    [[ -s current/index.html ]] || { echo "Broken current release." >&2; exit 1; }
  elif [[ -e current ]]; then
    echo "Expected current to be a symlink." >&2
    exit 1
  fi
  work=$(mktemp -d .upload.XXXXXXXX)
  trap 'rm -rf "$work"' EXIT
  cat > "$work/site.tar"
  echo "$2  $work/site.tar" | sha256sum -c -
  release=$(mktemp -d "releases/${1:0:12}.XXXXXXXX")
  tar -xf "$work/site.tar" -C "$release"
  chmod 755 "$release"
  chmod 644 "$release"/*
  ln -s "$release" "$work/new"
  mv -Tf "$work/new" current

  # Check this origin over HTTPS, including the exact bytes served at /.
  for file in "$release"/*; do
    path=${file##*/}
    [[ $path != index.html ]] || path=""
    if ! curl -fsS --max-time 10 --noproxy '*' --resolve crashesheatmap.org:443:127.0.0.1 \
        "https://crashesheatmap.org/$path" | cmp -s "$file" -; then
      echo "Verification failed for /$path. Restoring the previous state." >&2
      if [[ -n $old ]]; then
        ln -s "$old" "$work/restore"
        mv -Tf "$work/restore" current
      else
        unlink current
      fi
      exit 1
    fi
  done
  echo "Verified $release at https://crashesheatmap.org/ (previous: ${old:-none})"
}

[[ -r $SSH_KEY ]] || { echo "Check SSH_KEY in scripts/config.sh." >&2; exit 1; }
[[ $commit == "$(git ls-remote --exit-code origin refs/heads/main | cut -f1)" ]] || {
  echo "Deploy only the latest origin/main. Merge and pull first." >&2
  exit 1
}
read -r -p "Deploy the homepage to PRODUCTION? Type yes: " answer
[[ $answer == yes ]] || exit 1
ssh -T -i "$SSH_KEY" -o IdentitiesOnly=yes "$EC2_HOST" \
  "$(declare -f publish); publish $commit $digest" < "$archive"
