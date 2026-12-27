# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- Primär: der Betreiber selbst. Er schaut meist kurz am Handy nach, was der Miner gerade tut, und stellt am PC in Ruhe Regeln ein.
- Sekundär: Freunde, die das Projekt aus dem Repo selbst aufsetzen und noch nichts darüber wissen.

## Product Purpose

Ein selbst gehosteter Miner sammelt Twitch-Kanalpunkte, Watch-Streaks und Drops. Das Panel zeigt, was er gerade schaut und was es bringt, und stellt alles ohne Dateien und Terminal ein. Erfolg: Ein Blick beantwortet „läuft er, was schaut er, was kam rein?“.

## Positioning

Twitch zählt höchstens zwei Kanäle gleichzeitig. Das Panel macht diese zwei Plätze sichtbar: wer sie hat und warum.

## Operating Context

Docker auf einem eigenen Server, Zugriff über HTTPS mit selbst signiertem Zertifikat, oft über Tailscale. Läuft monatelang durch; das Panel wird mehrmals täglich für wenige Sekunden geöffnet.

## Capabilities and Constraints

- Acht Bereiche: Übersicht, Kanäle, Drops, Wetten, Sammeln, Meldungen, Protokoll, System. Alle vorhandenen Funktionen bleiben erhalten.
- Vanilla JavaScript als ES-Module, kein Build-Schritt, keine externen Quellen zur Laufzeit. Die CSP erlaubt nur `'self'` und `data:`-Bilder, keine Inline-Skripte und keine Inline-Styles im HTML (Styles über das CSSOM sind erlaubt).
- Oberfläche auf Deutsch, Anrede „du“.
- Hunderte Kanäle müssen flüssig bleiben.

## Brand Commitments

- Verbindlich: das ganze Panel in Material 3 Expressive mit Material You (dynamische Farben).
- Name und Logo sind je Installation einstellbar.

## Evidence on Hand

Nur Demo-Daten aus `tools/demo.py` für Screenshots verwenden, keine echten Kontodaten.

## Product Principles

1. Erst der Zustand, dann die Einstellung.
2. Ein Neustart darf keine Zahlen zurücksetzen.
3. Jede Einstellung erklärt in einem Satz, was sie bewirkt.
4. Nichts, was Zugangsdaten enthält, verlässt den Server.

## Accessibility & Inclusion

Bedienbar mit Tastatur und Screenreader, Kontrast nach WCAG AA, `prefers-reduced-motion` wird beachtet.
