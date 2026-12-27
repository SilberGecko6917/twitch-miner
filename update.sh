#!/usr/bin/env bash
# Holt die neueste Version, baut das Image und startet beide Dienste neu.
# Einstellungen, Anmeldung und Verläufe bleiben unberührt.
# Schlägt etwas fehl, läuft die bisherige Version weiter.
set -euo pipefail
cd "$(dirname "$0")"

IMAGE=twitch-miner:lokal
fehler() { printf '\nAbgebrochen: %s\n' "$*" >&2; exit 1; }

git rev-parse --git-dir >/dev/null 2>&1 ||
    fehler "Dieser Ordner wurde nicht mit git clone geholt und kann sich nicht selbst aktualisieren."

# Die Ordner mit deinen Daten zählen nicht als Änderung
geaendert=$(git status --porcelain --untracked-files=no --ignore-submodules=all -- . \
    ':!config' ':!cookies' ':!logs' ':!analytics')
if [ -e upstream/.git ]; then
    geaendert+=$(git -C upstream status --porcelain --untracked-files=no | sed 's/^\(..\) /\1 upstream\//')
fi
if [ -n "$geaendert" ]; then
    printf '%s\n' "$geaendert" >&2
    fehler "Diese Dateien wurden hier geändert. Eigene Änderungen mit „git stash“ beiseitelegen
(in upstream: „git -C upstream stash“), dann noch mal starten. Eigene Ports und Benutzer
gehören in die Datei .env, andere Anpassungen in docker-compose.override.yml."
fi

vorher=$(git rev-parse HEAD)
git pull --ff-only --recurse-submodules || fehler "git pull hat nicht geklappt, siehe Meldung oben."
git submodule update --init --recursive
if [ "$vorher" = "$(git rev-parse HEAD)" ]; then
    echo "Schon aktuell."
else
    echo "Neu seit dem letzten Mal:"
    git --no-pager log --oneline "$vorher..HEAD"
fi

# Erst bauen, dann neu starten: so steht der Miner nur kurz
altes_image=$(docker image inspect -f '{{.Id}}' "$IMAGE" 2>/dev/null || true)
docker compose build || fehler "Der Bau hat nicht geklappt. Der Miner läuft mit der bisherigen Version weiter."
docker compose up -d
if [ -n "$altes_image" ] && [ "$altes_image" != "$(docker image inspect -f '{{.Id}}' "$IMAGE")" ]; then
    docker image rm "$altes_image" >/dev/null 2>&1 || true  # sonst sammeln sich alte Images an
fi

docker compose ps
echo "Fertig. Bis alle Kanäle geladen sind, dauert es ein paar Minuten."
