#!/usr/bin/env bash
# Gets the latest version, builds the image and restarts both services.
# Settings, login and history are not touched.
# If something fails, the current version keeps running.
set -euo pipefail
cd "$(dirname "$0")"

IMAGE=twitch-miner:local
fail() { printf '\nAborted: %s\n' "$*" >&2; exit 1; }

git rev-parse --git-dir >/dev/null 2>&1 ||
    fail "This folder was not made with git clone and cannot update itself."

# The folders with your data do not count as changes
changed=$(git status --porcelain --untracked-files=no --ignore-submodules=all -- . \
    ':!config' ':!cookies' ':!logs' ':!analytics')
if [ -e upstream/.git ]; then
    changed+=$(git -C upstream status --porcelain --untracked-files=no | sed 's/^\(..\) /\1 upstream\//')
fi
if [ -n "$changed" ]; then
    printf '%s\n' "$changed" >&2
    fail "These files were changed here. Put your changes aside with \"git stash\"
(in upstream: \"git -C upstream stash\"), then start again. Your own ports and user belong
in the file .env, other adjustments in docker-compose.override.yml."
fi

before=$(git rev-parse HEAD)
git pull --ff-only --recurse-submodules || fail "git pull did not work, see the message above."
git submodule update --init --recursive
if [ "$before" = "$(git rev-parse HEAD)" ]; then
    echo "Already up to date."
else
    echo "New since last time:"
    git --no-pager log --oneline "$before..HEAD"
fi

# Build first, restart afterwards: this way the miner is only down for a moment
old_image=$(docker image inspect -f '{{.Id}}' "$IMAGE" 2>/dev/null || true)
docker compose build || fail "The build did not work. The miner keeps running with the current version."
docker compose up -d
if [ -n "$old_image" ] && [ "$old_image" != "$(docker image inspect -f '{{.Id}}' "$IMAGE")" ]; then
    docker image rm "$old_image" >/dev/null 2>&1 || true  # otherwise old images pile up
fi
docker image rm twitch-miner:lokal >/dev/null 2>&1 || true  # the name until December 2026

docker compose ps
echo "Done. It takes a few minutes until all channels are loaded."
