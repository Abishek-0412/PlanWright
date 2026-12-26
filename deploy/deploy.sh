#!/usr/bin/env bash
# Release a version of Planwright on this server:   ./deploy.sh sha-1a2b3c4
#
# 1. checks the settings   2. backs up the database   3. swaps the container and waits until it answers
#
# It never deletes ./data or ./qdrant. Going back (./deploy.sh <old tag>) changes only the app.
set -euo pipefail
cd "$(dirname "$0")"

export PLANWRIGHT_VERSION="${1:?Usage: ./deploy.sh <version tag, e.g. sha-1a2b3c4>}"
export PLANWRIGHT_IMAGE="${PLANWRIGHT_IMAGE:-ghcr.io/abishek-0412/planwright}"
PLANWRIGHT_USER="$(id -u):$(id -g)"
export PLANWRIGHT_USER
BACKUPS="${PLANWRIGHT_BACKUPS:-/data/backups/planwright}"
KEEP_BACKUPS=30

step() { printf '\n== %s\n' "$*"; }
die() { printf '✗ %s\n' "$*" >&2; exit 1; }
in_image() { docker run --rm --user "$PLANWRIGHT_USER" --env-file app.env "$@"; }

[[ -f app.env ]] || die "app.env is missing (copy app.env.example and fill it in)"
[[ $(stat -c %a app.env) == 600 ]] || die "app.env must be readable only by you: chmod 600 app.env"
PLANWRIGHT_QDRANT_API_KEY="$(sed -n 's/^PLANWRIGHT_QDRANT_API_KEY=//p' app.env)"
export PLANWRIGHT_QDRANT_API_KEY
[[ -n $PLANWRIGHT_QDRANT_API_KEY ]] || die "PLANWRIGHT_QDRANT_API_KEY is empty in app.env"
mkdir -p data qdrant "$BACKUPS" && chmod 700 data qdrant "$BACKUPS"
image="$PLANWRIGHT_IMAGE:$PLANWRIGHT_VERSION"

step "Getting $image"
docker pull "$image" || docker image inspect "$image" > /dev/null # tags are per commit, so a local copy is the same image

step "Checking app.env"
in_image "$image" python -c '
from planwright.core.config import get_settings
if not get_settings().public_host: raise SystemExit("PLANWRIGHT_PUBLIC_HOST is empty")
print("✓ settings are valid")' || die "fix app.env and run again (nothing was changed)"

if [[ -f data/planwright.db ]]; then
  step "Backing up the database"
  name="pre-$PLANWRIGHT_VERSION-$(date -u +%Y%m%dT%H%M%SZ).db"
  in_image -v "$PWD/data:/data" -v "$BACKUPS:/backups" "$image" python -c '
import sqlite3, sys
copy = sqlite3.connect(sys.argv[1])
sqlite3.connect("/data/planwright.db").backup(copy)
assert copy.execute("pragma integrity_check").fetchone() == ("ok",)' "/backups/$name" \
    || die "the backup failed; stopping before any change"
  chmod 600 "$BACKUPS/$name"
  echo "✓ $BACKUPS/$name"
fi

step "Starting the app"
docker compose -f compose.yml up -d --wait --wait-timeout 90
[[ -f .version ]] && cp .version .previous-version
echo "$PLANWRIGHT_VERSION" > .version

find "$BACKUPS" -name 'pre-*.db' -printf '%T@ %p\n' | sort -rn | tail -n +$((KEEP_BACKUPS + 1)) | cut -d' ' -f2- | xargs -r rm --
step "Released $PLANWRIGHT_VERSION (previous: $(cat .previous-version 2>/dev/null || echo none))"
