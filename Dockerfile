# Ein Image für beide Dienste: Miner (Standard) und Panel (python /app/webui/app.py).
# Läuft auf amd64 und arm64.
FROM python:3.12.16-slim-trixie AS basis

# --- Pakete laden, Original patchen, alles nach /app legen ---
FROM basis AS bau
WORKDIR /bau
RUN apt-get update \
 && apt-get install -y --no-install-recommends patch \
 && rm -rf /var/lib/apt/lists/*

# Nur fertige Pakete, damit kein Compiler nötig ist (millify gibt es nur als Quelltext)
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore \
        --prefix=/pakete --only-binary=:all: --no-binary=millify -r requirements.txt \
 && find /pakete -type d -name tests -prune -exec rm -rf {} +

COPY upstream ./upstream
COPY patches ./patches
RUN set -eu; \
    cd upstream; \
    if [ ! -d TwitchChannelPointsMiner ]; then \
        echo "FEHLER: Der Ordner upstream ist leer. Bitte im Projektordner ausführen:" >&2; \
        echo "        git submodule update --init" >&2; \
        exit 1; \
    fi; \
    find TwitchChannelPointsMiner -name '*.py' -exec sed -i 's/\r$//' {} +; \
    for datei in ../patches/*.patch; do \
        echo "Patch: $datei"; \
        patch -p1 --forward --fuzz=0 < "$datei"; \
    done; \
    mkdir /app; \
    mv TwitchChannelPointsMiner assets /app/

COPY miner/*.py webui/miner_config.py docker/einstieg.sh /app/
COPY webui /app/webui
RUN python -m compileall -q /app \
 && chmod -R u=rwX,go=rX /app \
 && chmod 755 /app/einstieg.sh

# --- Fertiges Image ---
FROM basis
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp \
    CONFIG_DIR=/app/config ANALYTICS_DIR=/app/analytics
COPY --from=bau /pakete /usr/local
COPY --from=bau /app /app
WORKDIR /app
RUN install -d -o 1000 -g 1000 config cookies logs analytics
EXPOSE 5000 8443
ENTRYPOINT ["/app/einstieg.sh"]
CMD ["python", "/app/start.py"]
