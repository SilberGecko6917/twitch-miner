#!/usr/bin/env bash
# Runs all tests, without a network and without changing anything in the project.
#
#   tests/run.sh                all of them
#   tests/run.sh drops panel    only tests/test_drops.py and tests/test_panel.py
#
# Builds the same layout as in the image in a temporary folder (everything flat in /app, the panel in
# /app/webui) and starts every test on its own in a throwaway container.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd -P)
image=${TEST_IMAGE:-twitch-miner:local}  # home-built, otherwise the original: only the packages are needed
docker image inspect "$image" >/dev/null 2>&1 || image=rdavidoff/twitch-channel-points-miner-v2:2.0.7

work=$(mktemp -d)
trap 'rm -rf "${work:?}"' EXIT
[ -d "$repo/upstream/TwitchChannelPointsMiner" ] || { echo "upstream is missing: git submodule update --init" >&2; exit 1; }
cp -r "$repo/upstream/TwitchChannelPointsMiner" "$work/"
find "$work" -name '*.py' -exec sed -i 's/\r$//' {} +
for file in "$repo"/patches/*.patch; do
    patch -p1 --forward --fuzz=0 --quiet -d "$work" < "$file"
done
cp "$repo"/miner/*.py "$repo/webui/miner_config.py" "$repo/webui/messages.py" "$repo/webui/discord_card.py" "$repo/migrate.sh" "$repo/Dockerfile" "$repo/CREDITS.md" "$repo/docker/miner-files" "$work/"
cp -r "$repo/webui" "$repo/tests" "$repo/tools" "$work/"
find "$work" -name __pycache__ -prune -exec rm -rf {} +
mkdir "$work"/{config,analytics,cookies,logs}

tests=("$@")
[ $# -gt 0 ] || for t in "$repo"/tests/test_*.py; do t=${t##*/test_}; tests+=("${t%.py}"); done

echo "Image: $image"
failed=0
for t in "${tests[@]}"; do
    echo "== $t"
    docker run --rm --init --network none --name "miner-test-$$-$t" -v "$work:/source:ro" --tmpfs /app:exec \
        -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONUNBUFFERED=1 -e PYTHONPATH=/app:/app/webui --entrypoint sh "$image" \
        -c "cp -r /source/. /app/ && cd /app && exec python tests/test_$t.py" || { failed=1; echo "FAILED: $t"; }
done
[ $failed = 0 ] && echo "All tests passed."
exit $failed
