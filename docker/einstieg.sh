#!/bin/sh
# Startet als root, gibt die eingebundenen Ordner dem richtigen Benutzer und läuft
# danach ohne root weiter. Der Benutzer ist PUID aus der .env, sonst der Besitzer des
# Ordners config, und wenn der root gehört (von Docker angelegt), die 1000.
set -eu
umask 077  # Anmeldung und Einstellungen gehen sonst niemanden auf dem Server etwas an

if [ "$(id -u)" != 0 ]; then
    exec "$@"
fi

if [ -n "${PUID:-}" ]; then
    uid=$PUID gid=${PGID:-$PUID}
else
    uid=$(stat -c %u /app/config) gid=$(stat -c %g /app/config)
    [ "$uid" != 0 ] || uid=1000 gid=1000
fi

als_benutzer() {
    setpriv --reuid "$uid" --regid "$gid" --clear-groups "$@"
}

for ordner in config cookies logs analytics; do
    ordner="/app/$ordner"
    [ -w "$ordner" ] || continue  # nur lesend eingebunden
    find "$ordner" ! -uid "$uid" -exec chown -h "$uid:$gid" {} + 2>/dev/null || true
    if ! als_benutzer test -w "$ordner"; then
        echo "Benutzer $uid darf nicht in $ordner schreiben. Hilfe: README, Abschnitt Fehlersuche." >&2
        exit 1
    fi
done

exec setpriv --reuid "$uid" --regid "$gid" --clear-groups "$@"  # exec kennt keine Funktionen
