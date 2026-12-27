# Herkunft und Lizenzen

Das Projekt als Ganzes steht unter der [GPL-3.0](LICENSE). Es baut auf diesen Arbeiten auf:

| Teil | Wo | Quelle | Lizenz |
| --- | --- | --- | --- |
| Miner | `upstream/` (Submodul, Version 2.0.7, Commit `8a35f87`) | [rdavydov/Twitch-Channel-Points-Miner-v2](https://github.com/rdavydov/Twitch-Channel-Points-Miner-v2) | GPL-3.0 |
| Änderungen am Miner | `patches/` | eigene (Dezember 2026), der Kopf jeder Datei erklärt sie | GPL-3.0 |
| Wiedergabe für Drops | `miner/hls_playback.py` | [bobrik322/Twitch-Channel-Points-Miner-v2](https://github.com/bobrik322/Twitch-Channel-Points-Miner-v2) (Commit `d1d06bd`), angepasst im Dezember 2026 | GPL-3.0 |
| Grundlage des Panels | `webui/`, `miner/run.py` | [x10Lukas/twitch-miner-dashboard](https://github.com/x10Lukas/twitch-miner-dashboard) (Commit `e194941`), stark verändert im Dezember 2026 | GPL-3.0 |
| Schrift Google Sans Flex | `webui/static/fonts/` | [googlefonts/googlesans-flex](https://github.com/googlefonts/googlesans-flex) | [OFL 1.1](webui/static/fonts/OFL.txt) |
| Symbole Material Symbols | `webui/static/vendor/icons.js` | [google/material-design-icons](https://github.com/google/material-design-icons) | [Apache-2.0](webui/static/vendor/material-color.LICENSE.txt) |
| Farbberechnung material-color-utilities | `webui/static/vendor/material-color.js` | [material-foundation/material-color-utilities](https://github.com/material-foundation/material-color-utilities) | [Apache-2.0](webui/static/vendor/material-color.LICENSE.txt) |

Die Python-Pakete aus `requirements.txt` und das Python-Grundimage lädt Docker beim Bau aus den
offiziellen Quellen. Sie liegen nicht in diesem Repo und haben eigene Lizenzen.

Wer das Projekt weitergibt, auch verändert, gibt es unter der GPL-3.0 mit Quellcode weiter und lässt
diese Hinweise und die Lizenzdateien stehen.

Twitch ist eine Marke von Twitch Interactive, Inc. Das Projekt hat mit Twitch nichts zu tun.
