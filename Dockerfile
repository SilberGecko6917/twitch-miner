# One image for both services: miner (default) and panel (python /app/webui/app.py).
# Runs on amd64 and arm64.
FROM python:3.12.16-slim-trixie AS base

# --- Load packages, patch the original, put everything into /app ---
FROM base AS build
WORKDIR /build
RUN apt-get update \
 && apt-get install -y --no-install-recommends patch \
 && rm -rf /var/lib/apt/lists/*

# Ready-made packages only, so that no compiler is needed (millify only exists as source)
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore \
        --prefix=/packages --only-binary=:all: --no-binary=millify -r requirements.txt \
 && find /packages -type d -name tests -prune -exec rm -rf {} +

COPY upstream ./upstream
COPY patches ./patches
RUN set -eu; \
    cd upstream; \
    if [ ! -d TwitchChannelPointsMiner ]; then \
        echo "ERROR: the folder upstream is empty. Please run this in the project folder:" >&2; \
        echo "       git submodule update --init" >&2; \
        exit 1; \
    fi; \
    find TwitchChannelPointsMiner -name '*.py' -exec sed -i 's/\r$//' {} +; \
    for file in ../patches/*.patch; do \
        echo "Patch: $file"; \
        patch -p1 --forward --fuzz=0 < "$file"; \
    done; \
    mkdir /app; \
    mv TwitchChannelPointsMiner assets /app/

COPY miner/*.py webui/miner_config.py webui/messages.py webui/discord_card.py docker/entrypoint.sh /app/
COPY webui /app/webui
COPY docker/miner-files /app/
# Which version this is, for the update check. The brackets make these files optional: a download as ZIP has none
COPY docker/miner-files .git/HEA[D] .git/packed-ref[s] ./git/
COPY docker/miner-files .git/ref[s] ./git/refs/
RUN cd git && ref=$(sed -n 's/^ref: //p' HEAD 2>/dev/null || true) \
 && if [ -z "$ref" ]; then cat HEAD; elif [ -f "$ref" ]; then cat "$ref"; \
    else awk -v ref="$ref" '$2 == ref { print $1 }' packed-refs; fi > /app/commit 2>/dev/null || true
RUN python -m compileall -q /app \
 && chmod -R u=rwX,go=rX /app \
 && chmod 755 /app/entrypoint.sh

# --- Finished image ---
FROM base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp \
    CONFIG_DIR=/app/config ANALYTICS_DIR=/app/analytics
COPY --from=build /packages /usr/local
COPY --from=build /app /app
WORKDIR /app
RUN install -d -o 1000 -g 1000 config cookies logs analytics
EXPOSE 5000 8443
ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["python", "/app/start.py"]
