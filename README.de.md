# Twitch Miner

[English guide](README.md)

Sammelt automatisch Kanalpunkte, Watch-Streaks und Drops auf Twitch, auch wenn du nicht am Rechner bist. Eingestellt wird alles im Browser, am PC oder am Handy, auf Deutsch oder Englisch.

![Übersicht am PC](docs/images/overview-desktop.png)

<p>
  <img src="docs/images/overview-phone.png" alt="Übersicht am Handy" width="260">
  <img src="docs/images/channels-phone.png" alt="Favoriten am Handy, helle Ansicht" width="260">
</p>

![Drops, helle Ansicht](docs/images/drops-desktop.png)

Die Bilder zeigen erfundene Daten. Alle Farben entstehen aus einer Startfarbe, die du selbst wählst.

- Zeigt, welche zwei Kanäle gerade geschaut werden und warum
- Punkte je Kanal mit Herkunft: Zuschauen, Bonus, Streak, Raid, Wetten
- Drops: was gerade läuft, was es noch zu holen gibt und was du schon hast
- Watch-Streaks auf einen Blick, mit Warnung, bevor einer verloren geht, und einem Filter, der die längsten nach oben stellt
- Stream verpasst? Der Miner holt ihn innerhalb von 24 Stunden mit einem Clip oder dem Video nach, damit der Streak bleibt
- Findet Kanäle für Belohnungen selbst, auch solche, denen du nicht folgst
- Zeigt, warum eine Wette gewonnen, verloren oder gar nicht gesetzt wurde, und schlägt aus deinen bisherigen Wetten bessere Einstellungen vor, auch je Kanal
- Regeln für Vorrang, Drops, Raids und Wetten, auch einzeln je Kanal
- Neue Kanäle, denen du folgst, kommen ohne Neustart dazu
- Meldungen über Telegram, Discord, Pushover, Gotify, Matrix oder Webhook. In Discord kommen sie als Karten mit Profilbild und Stream-Titel, in der Sprache, die im Panel eingestellt ist (bei „Wie das Gerät“ auf Englisch), und jeden Montag gibt es einen Wochenbericht
- Benachrichtigungen im Browser, solange das Panel in einem Tab offen ist, am Computer (die meisten Handys erlauben das nicht)
- Prüft sich jede Minute selbst und meldet, wenn etwas nicht funktioniert. Schaut er nicht mehr zu, startet er sich selbst neu

> **Bevor du anfängst:** Solche Automatik kann gegen die Regeln von Twitch verstoßen. Im schlimmsten Fall sperrt Twitch dein Konto. Du benutzt das auf eigenes Risiko.

## Was du brauchst

- Einen Rechner, der immer läuft: Server, NAS, Mini-PC oder Raspberry Pi mit 64-Bit-System. 512 MB freier Arbeitsspeicher und 2 GB Speicherplatz reichen.
- [Docker](https://docs.docker.com/engine/install/) mit Docker Compose. Unter Windows und auf dem Mac ist beides in [Docker Desktop](https://docs.docker.com/get-started/get-docker/) enthalten. Windows braucht zusätzlich Ubuntu über [WSL](https://learn.microsoft.com/de-de/windows/wsl/install).
- [Git](https://git-scm.com/downloads). Bitte nicht als ZIP herunterladen, darin fehlt der eigentliche Miner.
- Ein Twitch-Konto.

Unter Linux muss `docker ps` ohne `sudo` funktionieren. Falls nicht: `sudo usermod -aG docker $USER`, dann ab- und wieder anmelden.

## Von einer KI einrichten lassen

Du musst die Befehle nicht selbst eintippen. Eine KI, die im Terminal arbeiten kann, zum Beispiel Claude Code oder Codex, nimmt dir das ab. Starte sie auf dem Rechner, auf dem der Miner laufen soll, und gib ihr diesen Prompt. In einem normalen Chat klappt er auch, dann nennt dir die KI die Befehle einzeln.

Gibt es schon einen Miner, fragt die KI, ob du ein Backup willst und ob deine Daten bleiben sollen oder alles neu aufgesetzt wird. Am Ende erklärt sie dir, wie du den Miner benutzt.

<details>
<summary><b>Prompt anzeigen</b></summary>

```text
Richte mir auf diesem Rechner den Twitch Miner ein: https://github.com/silbergecko6917/twitch-miner
Er sammelt Kanalpunkte, Watch-Streaks und Drops auf Twitch, läuft mit Docker Compose und wird im
Browser eingestellt.

Regeln
- Sprich Deutsch mit mir, in einfachen Worten. Stell immer nur eine Frage und warte auf die Antwort.
- Kannst du hier keine Befehle ausführen, gib mir einen nach dem anderen und warte auf die Ausgabe.
- Lösche nie Daten einer vorhandenen Installation. Leg sie stattdessen zur Seite.
- In config, cookies, logs, analytics, .env und Backups stecken Zugangsdaten. Öffne und zeige ihren
  Inhalt nicht und lade nichts davon hoch. Frag mich nie nach meinem Twitch-Passwort, der Miner
  braucht es nicht.
- Frag mich, bevor du etwas installierst, sudo benutzt oder etwas Laufendes anhältst.
- Klappt ein Schritt nicht, halte an, lies "Fehlersuche" in der README und sag mir, was los ist.

1. Umsehen, ohne etwas zu ändern
- System, freier Arbeitsspeicher und Speicherplatz (nötig sind 512 MB und 2 GB), docker,
  docker compose, git. Unter Windows muss alles in Ubuntu über WSL laufen.
- Gibt es schon einen Miner? Such in "docker ps -a" nach twitch-channel-points-miner und
  twitch-miner-webui, finde ihren Ordner mit
  docker inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' NAME
  und such auch nach Ordnern von diesem Projekt, von twitch-miner-dashboard oder vom ursprünglichen
  Twitch-Channel-Points-Miner-v2 (der hat eine run.py und läuft vielleicht ohne Docker).
- Ist das ein gemieteter Server, der aus dem Internet erreichbar ist, oder ein Rechner zu Hause?
  Frag mich, wenn du nicht sicher bist.
Sag mir dann kurz, was du gefunden hast. Weise mich darauf hin, dass solche Automatik gegen die
Regeln von Twitch verstoßen und Twitch dafür Konten sperren kann. Mach nur weiter, wenn ich zustimme.

2. Wenn schon ein Miner da ist, frag mich zwei Dinge
a) Soll vorher ein Backup gemacht werden? Empfiehl es. Wenn ja: Miner anhalten, dann in seinem Ordner
   (umask 077; tar czf ~/twitch-miner-backup-$(date +%F-%H%M).tar.gz DATEIEN)
   ausführen. DATEIEN sind config, cookies, analytics, run.py und .env, soweit vorhanden. Prüf das
   Archiv mit "tar tzf" und sag mir, wo es liegt. Mach nur weiter, wenn das geklappt hat.
b) Einstellungen und Verläufe behalten oder komplett neu aufsetzen?
   - Behalten, und es ist dieses Projekt: aktuellen Commit merken, dann in seinem Ordner ./update.sh
     ausführen. Meldet es geänderte Dateien, zeig mir welche und frag. Danach weiter mit Schritt 4.
   - Behalten, und es ist ein anderer Miner: Schritt 3 in einen neuen Ordner, aber vor dem Start den
     alten Miner anhalten und im neuen Ordner ./migrate.sh /pfad/zum/alten/ordner ausführen.
   - Neu aufsetzen: Lass es dir noch einmal bestätigen. Dann im alten Ordner "docker compose down",
     den Ordner in NAME-old-DATUM umbenennen und Schritt 3 machen.
Es dürfen nie zwei Miner gleichzeitig laufen. Entscheide ich mich dagegen, starte den alten wieder.

3. Installieren
- Installiere, was fehlt, nachdem du mich gefragt hast. Ein GitHub-Konto ist nicht nötig.
- git clone --recurse-submodules https://github.com/silbergecko6917/twitch-miner.git
  Lies dann README.de.md im neuen Ordner. Steht dort etwas anderes als hier, gilt die README.
- Hatte eine alte Installation eine .env, nimm dieselben Ports und denselben Benutzer, aber zeig mir
  keine anderen Werte daraus.
- Auf einem gemieteten Server darf das Panel nicht offen im Internet stehen: Schreib vor dem ersten
  Start PANEL_PORT=127.0.0.1:8443 in .env. Ist Port 8443 oder 5000 belegt, nimm dort einen anderen.
- docker compose up -d --build

4. Prüfen
- "docker compose ps" muss beide Dienste als healthy zeigen, das dauert ein bis zwei Minuten.
- "curl -kI https://localhost:8443" muss antworten (oder der Port aus .env).
- Stimmt etwas nicht, sieh in "docker compose logs --tail 50" nach.

5. Mit mir zusammen fertig machen
- Gib mir die Adresse des Panels. Der Browser warnt vor dem Zertifikat, das ist hier normal.
  Auf einem gemieteten Server erklär mir den Weg über Tailscale aus der README, oder für den Anfang:
  ssh -L 8443:localhost:8443 BENUTZER@SERVER, dann https://localhost:8443
- Neue Installation: Lass mich das erste Passwort selbst anzeigen, damit es nicht im Chat landet:
  docker compose exec webui cat /app/config/initial_password.txt
  Ich ändere es unter System > Konto und trage dort meinen Twitch-Namen ein. Dann erscheint im Panel
  ein Code, den ich auf https://www.twitch.tv/activate eingebe.
- Umstieg vom ursprünglichen Miner: Ich lese seine run.py unter System > Sicherung > Datei wählen ein.
- Frag mich, ob die Übersicht meine Kanäle zeigt. Das Laden kann ein paar Minuten dauern.

6. Erklär mir kurz, wie ich ihn benutze, höchstens 15 Zeilen, nach der README
- Was die Übersicht zeigt und warum höchstens zwei Kanäle gleichzeitig geschaut werden.
- Was ich zuerst einstelle: Favoriten und ihre Reihenfolge, Vorrang, Drops, Meldungen. Mit Wetten
  kann man Punkte verlieren.
- Wie ich ihn anhalte, starte und aktualisiere, wie ich ein Backup mache und wo der Ordner liegt.
- Wurde etwas Altes zur Seite gelegt: wo es liegt, wie ich zurückkomme, und dass Zugangsdaten darin
  stecken und es weg kann, wenn der neue Miner ein paar Tage gut gelaufen ist.
```

</details>

## Einrichten

Dauert etwa zehn Minuten. Alle Befehle gehören in ein Terminal auf dem Rechner, auf dem der Miner laufen soll. Unter Windows ist das ein Ubuntu-Fenster, nicht die Eingabeaufforderung.

1. **Herunterladen.** Der Zusatz `--recurse-submodules` holt den eigentlichen Miner gleich mit:

   ```
   git clone --recurse-submodules https://github.com/silbergecko6917/twitch-miner.git
   cd twitch-miner
   ```

   Zusatz vergessen? Dann im Ordner `git submodule update --init` ausführen.

2. **Starten.** Beim ersten Mal wird das Image gebaut, das dauert ein paar Minuten:

   ```
   docker compose up -d --build
   ```

3. **Passwort anzeigen.** Es wird beim ersten Start zufällig erzeugt:

   ```
   docker compose exec webui cat /app/config/initial_password.txt
   ```

4. **Panel öffnen:** `https://localhost:8443`, von einem anderen Gerät im Heimnetz `https://` und die Adresse des Rechners mit `:8443`. Der Browser warnt vor dem Zertifikat, weil es auf deinem Rechner selbst erstellt wurde. Das kannst du bestätigen.

5. **Twitch-Namen eintragen:** anmelden, unter **System → Konto** deinen Twitch-Benutzernamen eintragen und speichern.

6. **Twitch verbinden:** Oben im Panel erscheint ein Code. Gib ihn auf [twitch.tv/activate](https://www.twitch.tv/activate) ein und bestätige. Dein Twitch-Passwort braucht der Miner nie.

Danach lädt er deine Kanäle. Bei vielen gefolgten Kanälen dauert das ein paar Minuten.

## Was du einstellen solltest

Der Miner läuft auch ohne diese Schritte. Mit ihnen bringt er mehr und verspielt nichts.

**Das Wichtigste vorweg: Twitch zählt höchstens zwei Kanäle gleichzeitig.** Ein dritter brächte keine Punkte, deshalb schaut der Miner nie mehr als zwei. Es kommt also darauf an, wer diese beiden Plätze bekommt.

1. **Lieblingskanäle eintragen** (Kanäle → Favoriten). Die Kanäle, deren Punkte du wirklich ausgibst, nach oben. Je weiter oben, desto eher bekommt ein Kanal einen Platz. Alle anderen, denen du folgst, füllen die Lücken, solange „Alle gefolgten Kanäle laden“ an ist.

2. **Dauersender ans Ende, nicht auf die Ignorierliste.** Kanäle, die rund um die Uhr laufen, würden weiter oben ständig einen Platz belegen. Am Ende der Liste stören sie nicht: Sie sammeln, wenn sonst niemand live ist, und bringen oft Drops, weil sie viele Spiele zeigen. Auf die Ignorierliste gehören nur Kanäle, die du nie schauen willst.

3. **Vorrang: Watch-Streaks, Drops, Reihenfolge** (Sammeln → Wer Vorrang hat). Die Regeln gelten von oben nach unten, bis beide Plätze vergeben sind.
   - *Watch-Streaks* zuerst: Der Bonus für mehrere Streams hintereinander braucht nur ein paar Minuten je Stream und ist danach verloren. Gefährdete Streaks kommen zuerst dran.
   - *Drops* danach: Sie laufen ab. Es zählen nur Drops, die man durch Zuschauen bekommt, und nur ein Platz geht dafür weg. Der andere bleibt für Punkte frei.
   - *Reihenfolge* zuletzt: füllt, was übrig ist, nach deiner Liste. Ohne diese Regel bleiben Plätze leer.

   Willst du vor allem Drops, setz sie an die erste Stelle.

4. **Den Drop-Jäger anlassen** (Drops). Manche Belohnungen gibt es nur auf bestimmten Kanälen. Der Miner sucht sich einen teilnehmenden und schaut dort als Gast: ohne Chat, ohne Wetten, nur auf dem Platz für Drops und nie vor einem offenen Streak. Angefangene Drops macht er woanders fertig, wenn der Kanal das Spiel nicht mehr zeigt. Was du nicht willst, überspringst du. Du kannst bevorzugte Sprachen festlegen und dir Spiele vorschlagen lassen, bei denen gerade Drops laufen. Bei jedem Drop steht, ob er noch zu schaffen ist, was Twitch dafür zählt und was du selbst tun musst, zum Beispiel ein Abo, das Spielkonto oder ein Abzeichen, das du auf Twitch auswählen musst.

5. **Wetten ausschalten oder klein halten** (Wetten). Ehrlich: Du spielst gegen die anderen Zuschauer und **kannst damit Punkte verlieren, auch auf Dauer**. Kein Filter ändert das sicher. Am besten „Automatisch wetten“ ausschalten. Wenn du es trotzdem willst:

   | Einstellung | Vorschlag | Warum |
   | --- | --- | --- |
   | Einsatz | 1 bis 2 % | Eine Pechsträhne kostet dann nicht das halbe Guthaben |
   | Höchster Einsatz | 1.000 bis 5.000 Punkte | Sonst werden die Einsätze mit dem Guthaben immer größer |
   | Mindestguthaben | so viel, wie du behalten willst | Darunter wird nicht gewettet |
   | Filter | „Quote der Wahl“ mindestens 1,5 | Bei klaren Favoriten riskierst du viel für wenig Gewinn |

   Schalte es lieber nur bei einzelnen Kanälen ein (Kanäle → Favoriten → Kanal). Nach einigen Wochen zeigt die Bilanz unter Wetten, ob es sich lohnt. Steht dort ein Minus, schalte es aus.

6. **Meldungen aufs Handy** (Meldungen). Sinnvoll sind „Drop oder Belohnung“ und, falls du wettest, „Wette gewonnen“ und „Wette verloren“. Punkte und „Kanal geht live“ lieber auslassen, das werden schnell hunderte Nachrichten am Tag. Mit „Test senden“ siehst du sofort, ob es klappt.

7. **Passwortschutz anlassen** (System → Konto). Wer das Panel öffnen kann, kann deine Punkte verwetten und Einstellungen ändern. Ändere das zufällige Passwort in eines, das du dir merken kannst.

8. **Farbe wählen** (System → Aussehen). Aus einer Farbe entsteht das ganze Design. Hell und dunkel richten sich nach deinem Gerät.

## Von unterwegs zugreifen

Gib den Port 8443 nicht im Router frei. Einfacher und sicherer ist [Tailscale](https://tailscale.com/download), ein privates Netz zwischen deinen Geräten, für den Eigenbedarf kostenlos:

1. Tailscale auf dem Rechner mit dem Miner und auf dem Handy installieren, beide mit demselben Konto anmelden.
2. Am Handy `https://` und die Tailscale-Adresse des Rechners (beginnt mit `100.`) mit `:8443` öffnen. `tailscale ip -4` zeigt sie an.

**Der Miner läuft auf einem gemieteten Server?** Dann ist der Port sonst für das ganze Internet offen, denn Docker umgeht einfache Firewalls wie `ufw`. So ist das Panel nur noch über Tailscale erreichbar, und die Zertifikatswarnung verschwindet auch:

```
echo "PANEL_PORT=127.0.0.1:8443" >> .env
docker compose up -d
sudo tailscale serve --bg https+insecure://localhost:8443
```

Der letzte Befehl zeigt die neue Adresse an. Beim ersten Mal verlinkt er eine Seite, auf der du HTTPS für dein Tailscale-Netz erlaubst.

## Umziehen von einer alten Installation

Klappt mit diesem Projekt auf einem anderen Rechner, mit dem [twitch-miner-dashboard](https://github.com/x10Lukas/twitch-miner-dashboard) und mit dem ursprünglichen Miner.

1. Dieses Projekt herunterladen (Schritt 1 oben), aber noch nicht starten. Mit `docker compose build` schon mal bauen, dann steht der Miner nur kurz.
2. Im **alten** Ordner: `docker compose down`. Deine Daten bleiben dabei erhalten.
3. Im **neuen** Ordner die Daten übernehmen. Gehören die alten Dateien root, davor `sudo` schreiben:

   ```
   ./migrate.sh /pfad/zur/alten/installation
   ./migrate.sh sicherung.tar.gz         # oder eine Sicherung von einem anderen Rechner
   ```

4. Im neuen Ordner: `docker compose up -d`

Das Skript kopiert Einstellungen, Twitch-Anmeldung und Verläufe. Der alte Ordner bleibt unverändert, zurück geht es also jederzeit: im neuen Ordner `docker compose down`, im alten `docker compose up -d`. Lass nie beide gleichzeitig laufen.

Beim ursprünglichen Miner stehen die Einstellungen in der `run.py`. Die liest du danach im Panel ein: **System → Sicherung → Datei wählen**.

## Aktualisieren

```
./update.sh
```

Holt die neue Version, baut sie und startet neu, was sich geändert hat. Ist nur das Panel neu, läuft der Miner weiter. Schlägt etwas fehl, läuft die alte Version weiter. Eigene Einstellungen, Punkte und die Laufzeit bleiben erhalten.

Das Panel schaut alle sechs Stunden auf GitHub nach einer neuen Version, oder sofort mit **Nach Updates suchen** im Menü neben dem Status. Gibt es eine, steht das auf der Übersicht, zusammen mit den Neuerungen und ob der Miner dafür neu starten muss.

**Update-Knopf im Panel:** Unter Linux mit systemd schaltest du ihn einmalig ein, im Projektordner:

```
sudo ./update.sh --button on
```

Das Panel bekommt dabei keinen Zugriff auf Docker. Es legt nur eine leere Datei ab, dein Server sieht sie und führt `./update.sh` aus. `sudo ./update.sh --button off` nimmt das zurück. Verschiebst du den Ordner, schalte ihn noch mal ein.

## Sichern

Alles Wichtige liegt in drei Ordnern:

```
sudo tar czf ~/twitch-miner-sicherung.tar.gz config cookies analytics
```

Zurückspielen: `docker compose down`, das Archiv mit `sudo tar xzf ~/twitch-miner-sicherung.tar.gz` im Projektordner auspacken, `docker compose up -d`.

**Darin stecken Zugangsdaten.** Die Ordner `config`, `cookies`, `logs` und jede Sicherung davon nicht weitergeben und nicht hochladen. Zum Teilen gibt es im Panel **System → Sicherung → Vorlage**, darin fehlen Konto, Passwörter und Meldungen.

## Fehlersuche

Zuerst nachsehen, was los ist:

```
docker compose ps
docker compose logs --tail 50
```

| Problem | Ursache | Lösung |
| --- | --- | --- |
| Bau bricht ab: „Der Ordner upstream ist leer“ | Submodul fehlt | `git submodule update --init`, dann noch mal starten |
| „permission denied“ bei `docker` | Dein Benutzer darf Docker nicht benutzen | Siehe [Was du brauchst](#was-du-brauchst) |
| „container name … is already in use“ | Eine alte Installation ist noch da | Im alten Ordner `docker compose down` |
| „port is already allocated“ bei 8443 | Ein anderes Programm nutzt den Port | `PANEL_PORT=9443` in die Datei `.env` schreiben, `docker compose up -d`, Panel mit `:9443` öffnen |
| Dasselbe bei 5000, vor allem am Mac (AirPlay) | Port des alten Dashboards ist belegt | `OLD_DASHBOARD_PORT=5001` in `.env` |
| Seite lädt nicht | Mit `http://` geöffnet, falscher Port oder Firewall | `https://` und `:8443` prüfen, auf dem Rechner selbst mit `localhost` testen |
| Passwort vergessen | Kommt vor | `docker compose exec webui rm /app/config/web_auth.json`, dann `docker compose restart webui` und das neue anzeigen wie beim Einrichten |
| Er sammelt nichts, im Panel steht „Fast fertig“ | Der Twitch-Name fehlt noch | Unter System → Konto eintragen und speichern |
| Der Code ist abgelaufen | Er gilt 30 Minuten | Im Hinweis oben auf „Neuen Code holen“ klicken |
| Drops zählen nicht | Drop-Konto nicht verknüpft, oder der Drop verlangt ein Abo | Auf [twitch.tv/drops](https://www.twitch.tv/drops/campaigns) nachsehen, ob das Spielkonto verbunden ist |
| Belohnung geschafft, aber nicht im Spiel | Belohnungen mit Code verschickt Twitch nicht von selbst | Auf der Seite Drops das Inventar auf Twitch öffnen, dort auf „Erhalten“ klicken und den Code auf der Einlöseseite eingeben |
| Keine Punkte, obwohl Kanäle live sind | Zwei andere Kanäle haben Vorrang, oder du schaust selbst schon zwei | Übersicht: Dort steht, wer die zwei Plätze hat und warum |
| „Benutzer … darf nicht in … schreiben“ | Der Ordner liegt auf einem Laufwerk mit eigenen Rechten, z. B. einer Netzfreigabe | Nummer des Besitzers mit `id -u` herausfinden und als `PUID=…` in `.env` schreiben |

**Einstellungen für Docker** stehen in einer Datei `.env` im Projektordner, eine je Zeile. Danach `docker compose up -d`:

| Zeile | Bedeutung |
| --- | --- |
| `PANEL_PORT=8443` | Port des Panels. Mit `127.0.0.1:8443` ist es nur auf dem Rechner selbst erreichbar |
| `OLD_DASHBOARD_PORT=5000` | Port des alten Dashboards, immer nur auf dem Rechner selbst erreichbar |
| `PUID=1000` | Benutzer, dem die Dateien gehören sollen. Sonst gilt der Besitzer des Ordners `config`, bei root die 1000 |

## Für Neugierige

| Ordner | Inhalt |
| --- | --- |
| `upstream/` | der [ursprüngliche Miner](https://github.com/rdavydov/Twitch-Channel-Points-Miner-v2), unverändert |
| `patches/` | Korrekturen daran, werden beim Bau angewendet |
| `miner/` | Erweiterungen: Drops, Drop-Jäger, Streaks, Kanalliste ohne Neustart |
| `webui/` | das Panel |
| `tests/` | Prüfungen ohne Twitch, starten mit `bash tests/run.sh` |
| `tools/demo.py` | das Panel mit erfundenen Daten zum Ausprobieren |

Beschädigte Dateien in `config/` werden nie überschrieben, sondern als `….corrupt-<Zeit>` daneben gelegt.

Lizenz: [GPL-3.0](LICENSE). Woher die Teile stammen, steht in [CREDITS.md](CREDITS.md). Kein offizielles Angebot von Twitch.
