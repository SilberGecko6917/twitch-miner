#!/usr/bin/env bash
# Gets the latest version, builds the image and restarts what has changed: the panel, and the miner only
# if something of the miner is new (docker/miner-files). Settings, login and history are not touched.
# If something fails, the current version keeps running.
#
#   ./update.sh               update now
#   ./update.sh --button on   lets the panel start the update as well (Linux with systemd, as root)
#   ./update.sh --button off  takes that back
set -euo pipefail
cd "$(dirname "$0")"

IMAGE=twitch-miner:local
UNIT=twitch-miner-update
UNITS=/etc/systemd/system
REQUEST=config/runtime/update-request  # written by the panel (webui/updates.py)
fail() { printf '\nAborted: %s\n' "$*" >&2; exit 1; }

# --- The button in the panel --------------------------------------------------
# The panel gets no access to Docker. It only leaves an empty file, systemd sees it and starts this script.

# tell_panel true|false STATE [MESSAGE]: written inside the container, so that a link planted in the
# folder config cannot lead this script, which may run as root, to files of the server
tell_panel() {
    local text
    text=$(printf '%s' "${3:-}" | tr '\n\t' '  ' | tr -d '\000-\037"\\' | cut -c1-1500)
    printf '{"button": %s, "state": "%s", "at": %s, "message": "%s"}\n' "$1" "$2" "$(date +%s)" "$text" |
        docker compose exec -T webui sh -c \
            'cd /app/config/runtime && umask 022 && cat > .update.new && mv -f .update.new update.json'
}

button_on() {
    [ "$(id -u)" = 0 ] || fail "Please run this with sudo."
    [ -d /run/systemd/system ] || fail "The button needs systemd. Without it, update with ./update.sh."
    local owner
    owner=$(stat -c %U .)
    [ "$owner" = root ] || runuser -u "$owner" -- docker info >/dev/null 2>&1 ||
        fail "The folder belongs to $owner, who may not use Docker. Add them to the group docker first."
    [[ $PWD =~ ^[A-Za-z0-9/._-]+$ ]] || fail "The button does not work in a folder with special characters: $PWD"
    cat > "$UNITS/$UNIT.service" <<END
[Unit]
Description=Update of the Twitch Miner, started from its panel

[Service]
Type=oneshot
User=$owner
WorkingDirectory=$PWD
ExecStart=$PWD/update.sh --from-panel
END
    cat > "$UNITS/$UNIT.path" <<END
[Unit]
Description=Waits for the update button in the panel of the Twitch Miner

[Path]
PathExists=$PWD/$REQUEST

[Install]
WantedBy=multi-user.target
END
    rm -f "$REQUEST"
    systemctl daemon-reload
    systemctl enable "$UNIT.path"
    systemctl restart "$UNIT.path"
    tell_panel true ready || fail "The panel is not running. Start it with \"docker compose up -d\", then try again."
    echo "Done. From now on the panel has a button when there is an update."
}

button_off() {
    [ "$(id -u)" = 0 ] || fail "Please run this with sudo."
    systemctl disable --now "$UNIT.path" 2>/dev/null || true
    rm -f "$UNITS/$UNIT.path" "$UNITS/$UNIT.service" "$REQUEST"
    systemctl daemon-reload
    tell_panel false ready || true
    echo "Done. The panel can no longer start updates."
}

from_panel() {
    local output
    tell_panel true running || true
    rm -f "$REQUEST"  # otherwise systemd would start this again and again
    if output=$(./update.sh 2>&1); then
        printf '%s\n' "$output"
        tell_panel true ready
    else
        printf '%s\n' "$output"
        # The address of the repository may contain a token
        tell_panel true failed "$(printf '%s\n' "$output" | tail -n 6 | sed 's#://[^/@ ]*@#://#g')"
        exit 1
    fi
}

case "${1:-} ${2:-}" in
    " ") ;;
    "--button on") button_on; exit ;;
    "--button off") button_off; exit ;;
    "--from-panel ") from_panel; exit ;;
    *) fail "Usage: ./update.sh [--button on|off]" ;;
esac

# --- Update -------------------------------------------------------------------
if command -v flock >/dev/null; then  # not on a Mac
    exec 9< update.sh
    flock -n 9 || fail "Another update is already running."
fi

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

# Is the running miner the same as the new one? If in doubt, no: then it is restarted.
miner_is_current() {
    local id built
    id=$(docker compose ps -q miner 2>/dev/null) && [ -n "$id" ] || return 1
    [ "$(docker inspect -f '{{.State.Health.Status}}' "$id" 2>/dev/null)" = healthy ] || return 1
    # Ports, user and other settings from .env and docker-compose.override.yml
    [ "$(docker compose config --hash miner | cut -d ' ' -f 2)" = \
      "$(docker inspect -f '{{index .Config.Labels "com.docker.compose.config-hash"}}' "$id")" ] || return 1
    built=$(docker compose exec -T miner cat /app/commit 2>/dev/null) || return 1
    [[ $built =~ ^[0-9a-f]{40}$ ]] || return 1
    # shellcheck disable=SC2046  # one path per line, without spaces
    git diff --quiet "$built" HEAD -- $(cat docker/miner-files) 2>/dev/null
}

images() { docker compose ps -aq | xargs -r docker inspect -f '{{.Image}}' | sort -u; }

# Build first, restart afterwards: this way the miner is only down for a moment
old_images=$({ images; docker image inspect -f '{{.Id}}' "$IMAGE" 2>/dev/null; } | sort -u || true)
docker compose build || fail "The build did not work. The miner keeps running with the current version."
if miner_is_current; then
    echo "Nothing new for the miner, it keeps running. Only the panel restarts."
    docker compose up -d --no-deps webui
else
    docker compose up -d
fi
# Otherwise old images pile up. The one of a miner that kept running stays until its next restart
needed=$(images; docker image inspect -f '{{.Id}}' "$IMAGE")
for image in $old_images; do
    grep -qxF "$image" <<<"$needed" || docker image rm "$image" >/dev/null 2>&1 || true
done
docker image rm twitch-miner:lokal >/dev/null 2>&1 || true  # the name until December 2026

docker compose ps
echo "Done. After a restart of the miner it takes a few minutes until all channels are loaded."
