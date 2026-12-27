#!/usr/bin/env bash
# Übernimmt Einstellungen, Twitch-Anmeldung und Verläufe aus einer bestehenden Installation.
# Kopiert nur: Der alte Ordner bleibt, wie er ist, und nichts wird gestoppt oder gestartet.
#
#   ./umzug.sh /pfad/zur/alten/installation
set -euo pipefail

neu=$(cd "$(dirname "$0")" && pwd -P)
ordner=(config cookies analytics)
fehler() { printf 'Abgebrochen, es wurde nichts verändert.\n%s\n' "$*" >&2; exit 1; }

[ $# = 1 ] || fehler "Aufruf: ./umzug.sh /pfad/zur/alten/installation"
alt=$(cd "$1" 2>/dev/null && pwd -P) || fehler "Den Ordner $1 gibt es nicht, oder du darfst ihn nicht öffnen."
[ "$alt" != "$neu" ] || fehler "Das ist dieser Ordner hier. Gemeint ist der Ordner der alten Installation."

inhalt() { find "$1" -mindepth 1 ! -name .gitkeep -print 2>/dev/null | head -n 1; }

# --- Ist die alte Installation brauchbar? ---
[ -n "$(inhalt "$alt/config")$(inhalt "$alt/cookies")$(inhalt "$alt/analytics")" ] ||
    fehler "In $alt liegt nichts zum Übernehmen (config, cookies oder analytics).
Falls dir die Ordner nicht gehören: mit sudo starten."

# Compose merkt sich, aus welchem Ordner ein Container gestartet wurde
laeuft() { docker ps -q --filter "label=com.docker.compose.project.working_dir=$1" 2>/dev/null || true; }
if [ -n "$(laeuft "$alt")$(laeuft "$(cd "$1" && pwd -L)")" ]; then
    fehler "Der alte Miner läuft noch. Beim Kopieren könnten Daten durcheinanderkommen. Erst stoppen:
  cd '$alt' && docker compose down
Dabei gehen keine Daten verloren. Danach dieses Skript noch mal starten."
fi

# --- Ist hier noch alles leer? ---
for o in "${ordner[@]}"; do
    [ -z "$(inhalt "$neu/$o")" ] ||
        fehler "Im neuen Ordner $o liegen schon Daten, die überschrieben würden. Wenn du sie nicht brauchst:
  cd '$neu' && docker compose down
  mkdir beiseite && mv config cookies analytics beiseite/
Danach dieses Skript noch mal starten."
done

# --- Erst alles in einen Zwischenordner, dann an den Platz. So bleibt nie etwas Halbes liegen. ---
umask 077
zwischen=$(mktemp -d "$neu/.umzug.XXXXXX") || fehler "In $neu darf nicht geschrieben werden. Mit sudo starten."
trap 'rm -rf "$zwischen"' EXIT
for o in "${ordner[@]}"; do
    [ -n "$(inhalt "$alt/$o")" ] || continue
    echo "Kopiere $o …"
    mkdir "$zwischen/$o"
    cp -a "$alt/$o/." "$zwischen/$o/" ||
        fehler "Der Ordner $o ließ sich nicht vollständig kopieren (Rechte oder Speicherplatz). Bei fehlenden Rechten mit sudo starten."
done
for o in "${ordner[@]}"; do
    [ -d "$zwischen/$o" ] || continue
    rm -f "$neu/$o/.gitkeep"
    [ ! -d "$neu/$o" ] || rmdir "$neu/$o"
    mv "$zwischen/$o" "$neu/$o"
    touch "$neu/$o/.gitkeep"
done

# --- Wie es weitergeht ---
printf '\nÜbernommen:\n'
for o in "${ordner[@]}"; do
    if [ -n "$(inhalt "$neu/$o")" ]; then
        printf '  %-10s %s\n' "$o" "$(du -sh "$neu/$o" | cut -f1)"
    else
        printf '  %-10s nichts vorhanden\n' "$o"
    fi
done
cat <<TEXT

So geht es weiter:
  1. Alten Miner entfernen, falls er noch läuft oder nur gestoppt ist (Daten bleiben):
       cd '$alt' && docker compose down
  2. Neuen Miner starten:
       cd '$neu' && docker compose up -d --build
  3. Panel öffnen, Adresse wie gewohnt mit :8443.
TEXT
if [ -f "$neu/config/web_auth.json" ]; then
    echo "     Dein bisheriges Passwort gilt weiter."
fi
if [ ! -f "$neu/config/settings.json" ]; then
    cat <<TEXT
     Einstellungen gab es nicht zu übernehmen. Eine alte run.py kannst du im Panel
     einlesen: System, Sicherung, Datei wählen.
TEXT
elif grep -q '"paused": true' "$neu/config/control.json" 2>/dev/null; then
    echo "     Der Miner war im Panel gestoppt und ist es noch. Dort auf Starten klicken."
fi
cat <<TEXT

Zurück zur alten Installation:
  1. cd '$neu' && docker compose down
  2. cd '$alt' && docker compose up -d
  Was der neue Miner bis dahin aufgezeichnet hat und neue Einstellungen fehlen dort.
  Deine Punkte auf Twitch betrifft das nicht.

Nie beide gleichzeitig laufen lassen. In beiden Ordnern liegen jetzt Zugangsdaten:
Den alten löschen, sobald der neue ein paar Tage gut läuft.
TEXT
