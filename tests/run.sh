#!/usr/bin/env bash
# Führt alle Tests aus, ohne Netz und ohne etwas am Projekt zu ändern.
#
#   tests/run.sh                alle
#   tests/run.sh drops panel    nur tests/test_drops.py und tests/test_panel.py
#
# Baut in einem temporären Ordner denselben Aufbau wie im Image (alles flach unter /app, dazu das
# Panel unter /app/webui) und startet jeden Test für sich in einem Wegwerf-Container.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd -P)
image=${TEST_IMAGE:-twitch-miner:lokal}  # selbst gebaut, sonst das Original: gebraucht werden nur die Pakete
docker image inspect "$image" >/dev/null 2>&1 || image=rdavidoff/twitch-channel-points-miner-v2:2.0.7

ablage=$(mktemp -d)
trap 'rm -rf "$ablage"' EXIT
[ -d "$repo/upstream/TwitchChannelPointsMiner" ] || { echo "upstream fehlt: git submodule update --init" >&2; exit 1; }
cp -r "$repo/upstream/TwitchChannelPointsMiner" "$ablage/"
find "$ablage" -name '*.py' -exec sed -i 's/\r$//' {} +
for datei in "$repo"/patches/*.patch; do
    [ -e "$datei" ] || { echo "Kein Patch in patches/" >&2; exit 1; }
    patch -p1 --forward --fuzz=0 --quiet -d "$ablage" < "$datei"
done
cp "$repo"/miner/*.py "$repo/webui/miner_config.py" "$ablage/"
cp -r "$repo/webui" "$repo/tests" "$repo/tools" "$ablage/"
find "$ablage" -name __pycache__ -prune -exec rm -rf {} +
mkdir "$ablage"/{config,analytics,cookies,logs}

tests=("$@")
[ $# -gt 0 ] || for t in "$repo"/tests/test_*.py; do t=${t##*/test_}; tests+=("${t%.py}"); done

echo "Image: $image"
fehler=0
for t in "${tests[@]}"; do
    echo "== $t"
    docker run --rm --init --network none --name "miner-test-$$-$t" -v "$ablage:/quelle:ro" --tmpfs /app:exec \
        -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONUNBUFFERED=1 -e PYTHONPATH=/app:/app/webui --entrypoint sh "$image" \
        -c "cp -r /quelle/. /app/ && cd /app && exec python tests/test_$t.py" || { fehler=1; echo "FEHLER in $t"; }
done
[ $fehler = 0 ] && echo "Alle Tests bestanden."
exit $fehler
