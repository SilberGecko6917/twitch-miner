#!/usr/bin/env bash
# Takes over settings, Twitch login and history from an existing installation: this project
# in another folder or from another machine, or the older twitch-miner-dashboard.
# Only copies: the source stays as it is, and nothing is stopped or started.
#
#   ./migrate.sh /path/to/the/old/folder
#   ./migrate.sh backup.tar.gz              # made with: tar czf backup.tar.gz config cookies analytics
set -euo pipefail

new=$(cd "$(dirname "$0")" && pwd -P)
folders=(config cookies analytics)
work=
trap '[ -z "$work" ] || rm -rf "${work:?}"' EXIT
fail() { printf 'Aborted, nothing was changed.\n%s\n' "$*" >&2; exit 1; }
content() { find "$1" -mindepth 1 ! -name .gitkeep -print 2>/dev/null | head -n 1; }

[ $# = 1 ] || fail "Usage: ./migrate.sh /path/to/the/old/folder   or   ./migrate.sh backup.tar.gz"

# --- Is everything still empty here? ---
for f in "${folders[@]}"; do
    [ -z "$(content "$new/$f")" ] ||
        fail "The new folder $f already contains data that would be overwritten. If you do not need it:
  cd '$new' && docker compose down
  mkdir aside && mv config cookies analytics aside/
Then start this script again."
done

# --- First everything into a folder in between, then into place. So nothing is ever left half done. ---
umask 077
work=$(mktemp -d "$new/.migrate.XXXXXX") || fail "Cannot write to $new. Start this with sudo."
mkdir "$work/ready"

if [ -f "$1" ]; then
    # --- A backup ---
    from_backup=yes
    mkdir "$work/archive"
    tar -xf "$1" -C "$work/archive" 2>/dev/null ||
        fail "$1 cannot be unpacked. What is needed is a .tar.gz with config, cookies and analytics."
    old=$(find "$work/archive" -maxdepth 3 -type d -name config -print | head -n 1)
    [ -n "$old" ] || fail "There is no folder config in $1."
    old=$(dirname "$old")
else
    # --- A folder ---
    from_backup=
    old=$(cd "$1" 2>/dev/null && pwd -P) || fail "There is no folder $1, or you may not open it."
    [ "$old" != "$new" ] || fail "That is this folder. What is needed is the folder of the old installation."
    # Compose remembers from which folder a container was started
    running() { docker ps -q --filter "label=com.docker.compose.project.working_dir=$1" 2>/dev/null || true; }
    if [ -n "$(running "$old")$(running "$(cd "$1" && pwd -L)")" ]; then
        fail "The old miner is still running. Copying now could mix up the data. Stop it first:
  cd '$old' && docker compose down
No data is lost by that. Then start this script again."
    fi
fi
[ -n "$(content "$old/config")$(content "$old/cookies")$(content "$old/analytics")" ] ||
    fail "There is nothing to take over in $1 (config, cookies or analytics).
If the folders do not belong to you: start this with sudo."

for f in "${folders[@]}"; do
    [ -n "$(content "$old/$f")" ] || continue
    echo "Copying $f ..."
    mkdir "$work/ready/$f"
    cp -a "$old/$f/." "$work/ready/$f/" || fail "The folder $f could not be copied completely (permissions or disk space).
If permissions are missing, start this with sudo."
done
for f in "${folders[@]}"; do
    [ -d "$work/ready/$f" ] || continue
    rm -f "${new:?}/${f:?}/.gitkeep"
    [ ! -d "$new/$f" ] || rmdir "$new/$f"
    mv "$work/ready/$f" "$new/$f"
    touch "$new/$f/.gitkeep"
done

# --- What comes next ---
printf '\nTaken over:\n'
for f in "${folders[@]}"; do
    if [ -n "$(content "$new/$f")" ]; then
        printf '  %-10s %s\n' "$f" "$(du -sh "$new/$f" | cut -f1)"
    else
        printf '  %-10s nothing there\n' "$f"
    fi
done
printf '\nNext steps:\n'
if [ -n "$from_backup" ]; then
    echo "  1. Stop the miner on the old machine, if it is still running: docker compose down"
else
    printf '%s\n' "  1. Remove the old miner, if it is only stopped (the data stays):" \
        "       cd '$old' && docker compose down"
fi
cat <<TEXT
  2. Start the new miner:
       cd '$new' && docker compose up -d --build
  3. Open the panel, same address as before with :8443.
TEXT
if [ -f "$new/config/web_auth.json" ]; then
    echo "     Your password stays the same."
fi
if [ ! -f "$new/config/settings.json" ]; then
    printf '%s\n' "     There were no settings to take over. You can read in an old run.py in the panel:" \
        "     System, Backup, choose a file."
elif grep -q '"paused": true' "$new/config/control.json" 2>/dev/null; then
    echo "     The miner was stopped in the panel and still is. Click Start there."
fi
if [ -z "$from_backup" ]; then
    if [ -f "$old/.env" ]; then
        echo "     Ports and user in $old/.env were not copied. Take over what you need."
    fi
    cat <<TEXT

Back to the old installation:
  1. cd '$new' && docker compose down
  2. cd '$old' && docker compose up -d
  What the new miner has recorded until then, and new settings, are missing there.
  Your points on Twitch are not affected.
TEXT
fi
cat <<TEXT

Never run both at the same time. Both places contain credentials now:
delete the old one as soon as the new one has been working well for a few days.
TEXT
