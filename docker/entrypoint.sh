#!/bin/sh
# Starts as root, gives the mounted folders to the right user and goes on without root.
# The user is PUID from the .env, otherwise the owner of the folder config, and 1000 if
# that one belongs to root (created by Docker).
set -eu
umask 077  # login and settings are nobody else's business on this server

if [ "$(id -u)" != 0 ]; then
    exec "$@"
fi

if [ -n "${PUID:-}" ]; then
    uid=$PUID gid=${PGID:-$PUID}
else
    uid=$(stat -c %u /app/config) gid=$(stat -c %g /app/config)
    [ "$uid" != 0 ] || uid=1000 gid=1000
fi

as_user() {
    setpriv --reuid "$uid" --regid "$gid" --clear-groups "$@"
}

for folder in config cookies logs analytics; do
    folder="/app/$folder"
    [ -w "$folder" ] || continue  # mounted read-only
    find "$folder" ! -uid "$uid" -exec chown -h "$uid:$gid" {} + 2>/dev/null || true
    if ! as_user test -w "$folder"; then
        echo "User $uid may not write to $folder. Help: README, section Troubleshooting." >&2
        exit 1
    fi
done

exec setpriv --reuid "$uid" --regid "$gid" --clear-groups "$@"  # exec does not know functions
