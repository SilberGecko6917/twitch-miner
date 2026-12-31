# Web panel

The panel is plain HTML, CSS and JavaScript modules in `webui/static`, without a build step and without outside sources. The look follows Material 3 Expressive, see `DESIGN.md`.

## Rules

- Everything in the code is English. What people read lives in `js/locales/de` and `js/locales/en`, nowhere else.
- The Content Security Policy forbids `style` attributes and foreign hosts. Set custom properties with `h(tag, { vars: { '--x': '3px' } })` and do the rest in CSS.
- Pages do not build their own buttons, rows or dialogs, they use `ui.js`. A CSS class that several pages need belongs into `components.css`.
- `update()` runs every 5 seconds. Change only what is different (`patch(box, key, build)` or a component with `.set()`), so that focus, scrolling and animations survive.
- Every control works with a keyboard, has a name for screen readers and is at least 48px high on touch screens. Animations respect `prefers-reduced-motion`.

## Modules

| file | what for |
|---|---|
| `app.js` | Frame: navigation, status, banners, save bar, addresses, start and sign-in. `control(action, text)` starts and stops the miner. |
| `dom.js` | `h()`, `svg()`, `patch()`, `api()`, small helpers for objects. |
| `i18n.js` | `t()`, `rich()`, `has()`, `setLang()`, `lang()`, numbers, dates and durations. |
| `prefs.js` | `pref()`: settings of this device in `localStorage`. |
| `store.js` | `S` with the state of the miner (`S.state`), the saved settings (`S.saved`) and the ones being edited (`S.draft`). Events, saving, channels. |
| `fields.js` | `field()` turns the description of a setting into a row that writes to `S.draft`. `track()` keeps any element up to date with the draft. |
| `labels.js` | Names for everything Twitch and the miner call by a key, the descriptions of all settings, `say()` for log lines. |
| `ui.js` | Components: `button`, `iconButton`, `segmented`, `chip`, `tag`, `channelPill`, `toggle`, `select`, `slider`, `searchField`, `section`, `card`, `list`, `row`, `notice`, `empty`, `ask`, `formDialog`, `sheet`, `menu`, `toast`. |
| `shapes.js` | Shapes of M3 Expressive: `shapePath`, `shapeOf(name)`, `iconShape`, `loader`, `wave`. |
| `avatar.js` | Channel pictures with the flame badge of the watch streak. |
| `logo.js` | The little miner and uploaded logos, icon of the browser tab. |
| `color.js` | Color scheme from one seed color. |
| `charts.js` | Source bar, points per day, points history, tables. |
| `browser-alerts.js` | Notifications of this browser while the panel is open. Asks `/api/events` by itself, also in the background, the choice is in `pref()`. |
| `channel-sheet.js` | Details of a channel, also the history card on the overview. |
| `bet-sheet.js` | Why a bet went the way it did, and the numbers of a channel. Backend: `webui/bet_analysis.py`, with what `miner/bet_records.py` writes down. |
| `update.js` | A newer version on GitHub: banner on the overview, sheet with the news, reload after an update. Backend: `webui/updates.py`. Files that make the miner restart are listed in `docker/miner-files`. |
| `credits.js` | Creator, links and the projects this one builds on. Keep it in step with `CREDITS.md`. |
| `navigation.js` | `jumpTo()` a part of a page, `listDetail()` for pages with a list on the left. |
| `pages/*.js` | One file per page. |
| `locales/<language>/<area>.js` | Texts. |

CSS: `tokens.css` (sizes, type, motion), `base.css` (reset), `components.css` (`ui.js`, `shapes.js`, `avatar.js`, `logo.js`), `shell.css` (frame), `charts.css`, `channel-sheet.css`, `bet-sheet.css`, then one file per page or group of pages. Classes of a page start with its short prefix, `cs-` is the channel sheet, `ld-` is `listDetail()`.

`vendor/` holds the icons (Material Symbols, `name: [outline, filled]`) and Google's color library.

## Pages

```js
export default {
  icon: 'redeem',
  build({ part, rest }) { return [section(…), section(…)]; }, // #drops/part/rest
  update() {},                                                 // optional: new state, every 5 seconds
};
```

Title and intro are `common.nav.<page>.title` and `.intro`. After saving, discarding or switching the language the page is built again: everything with text has to come from `build()` or `update()`, never from the top level of the module. That also goes for lists of options and names, make them functions.

Addresses: `#overview #channels #drops #bets #rules #alerts #log #system`, parts behind a slash.

| page | parts |
|---|---|
| overview | `daily`, `history`, `channels` |
| channels | `favorites`, `followed`, `ignored` |
| bets | `results`, `advice`, `strategy`, `stake`, `timing`, `filter` |
| drops | `open`, `hunt` |
| rules | `priority`, `collect` |
| alerts | `telegram`, `discord`, `pushover`, `gotify`, `matrix`, `webhook`, `browser` |
| system | `health`, `appearance`, `account`, `backup`, `logs`, `more` |

`#rules/collect/claim_drops` leads to a single setting. The German addresses of earlier versions are redirected in `app.js` (`OLD_PAGES`, `OLD_PARTS`).

Events: `on('state', fn)` new state, `on('draft', fn)` a setting was changed, `on('saved', fn)` saved or discarded, `on('page', fn)` a page was built. `emit('language')` builds everything again in the language of `S.draft`.

## Texts

```js
t('common.saveBar.save')                         // Save
t('common.saveBar.changes', { count: 3 })        // 3 changes
rich('common.banner.signIn.text', { link: h('a', …) }) // like t(), but the values may be elements; returns a list for h()
```

- A key is `area.group.entry`. The area is the file: `common` for everything shared, otherwise the page. Groups are the parts of the page (`channels.add.button`), entries say what the text is for (`title`, `text`, `hint`, `label`, `action`, `empty`, `failed`), not what it says.
- Keys are camelCase. Keys that come from the server keep its spelling (`bets.strategy.SMART`, `rules.switch.claim_drops`), then `` t(`bets.strategy.${key}`) `` works. Ask `has(key)` first when Twitch may add new ones.
- Plurals are objects and look at `count`: `{ one: '{count} channel', other: '{count} channels' }`, with `zero` if "none" sounds better.
- Numbers as values are written the way the language does it (`1.234` or `1,234`). Pass everything else as finished text: `date()`, `time()`, `dateTime()`, `ago()`, `duration()`, `num()`, `signed()`, `listOf()`.
- Write whole sentences. Never glue pieces together, the order of words differs between languages.
- A missing text falls back to English, then to the key, with one warning in the console.

Adding a text: put it into `locales/de/<area>.js` **and** `locales/en/<area>.js` under the same key, use `t()`, then run

```sh
tests/run.sh locales
```

The test compares keys and placeholders of both languages and reports texts that are missing or not used any more. It reads the code, so keys have to be visible there: `t('drops.title')` or a template that starts with a fixed part.

The language is `settings.appearance.language` (`auto`, `de` or `en`) and `auto` follows the browser. Every request carries it as `X-Miner-Lang`, so error texts of the server arrive in the same language.

Log lines are English. `say(entry)` in `labels.js` turns them into the language of the panel. A new line of the miner needs an entry in `OWN_LINES` and a text `log.own.<key>`. Lines nobody knows are shown as they are, so are the German ones of older versions.

## Avatars and streaks

```js
const face = avatar(name, { image: s.avatar, streak: s.streak, size: 'm' });
face.set({ image: s.avatar, streak: s.streak }); // in update(), only changes what is new
```

- `image` is the hash from `/api/state` (or null: first letter), never true or false. The address contains it, so browsers can keep pictures forever. A new picture is only swapped in when it is loaded.
- `streak` is the object from `/api/state`. 0 and unknown show no badge. At risk (`missed` > 0 or `expires_at`) the badge gets another color, a squarer shape and an empty flame, its tooltip says until when. `streakText()` is the same as text, `inDanger()` the check.
- `streakCount(streak)` is the small number next to a name.
- The badge grows with the avatar and hangs 7 to 9px below it. Leave that much room and keep the bottom edge free of other signs, a dot for "live" goes to the top right.
- The ring around the badge has the color of the surface behind it. On other surfaces than `--md-surface-container` set `--avatar-ring`.
- Sizes: `s` 40, `m` 56, `l` 96, `xl` 144px. CSS may set any other, up from 32px the badge can be read.

## Guests and history

Guests are channels the drop hunter watches. They are in `S.state.slots`, not in `S.state.streamers`: use `channelInfo(name)` instead of `findChannel(name)` wherever a guest may appear. The channel list on the overview adds the guests from `/api/points`: only those whose reward is not earned yet, the miner decides that (`wanted()` in `drop_hunter.py`).

The marks in the points history belong to groups (`GROUPS` in `charts.js`). `markFilter()` switches them on and off, the choice is kept in `pref('marks')`. Frequent kinds (bonus, watching, spent) are off at first and get lanes of their own.

## Logo

`logo({ image, size, mood })`: `image` is the uploaded logo (`S.saved.appearance.logo`), without it the miner is drawn in the colors `--logo-face`, `--logo-ink`, `--logo-helmet` and `--logo-brim`. They follow the seed color and stay the same in light and dark. Moods: `still` in the navigation and in settings, `awake` (blinks, looks towards the mouse) on the login page and when nobody is live, `asleep` when the miner is stopped. `static/icon.svg` is the same drawing for the browser tab until the script runs.

## Checking

- `python3 tools/demo.py --port 9443 --http` starts the panel with made-up data. `--status running|loading|login|rejected|paused|error|offline|empty`, `--lang de|en`, `--password`, `--update panel|miner|button|running|failed|stuck`.
- Look at every change in both languages, light and dark, at 360, 390, 768, 1280 and 1680px. German is usually longer.

## Old and new names

The code was German before. This list helps with old branches, notes and issues.

### Functions and constants

| module | old → new |
|---|---|
| `dom.js` | `wenn` → `patch`, `gruppiert` → `groupBy` |
| `i18n.js` | `nf` → `num`, `dauer` → `duration`, `vorZeit` → `ago`, `datum` → `date`, `stempel` → `dayKey` |
| `prefs.js` | `speicher` → `pref` |
| `store.js` | `auf` → `on`, `geaendert` → `changed`, `kanalIgnorieren` → `ignoreChannel`, `fertigGeladen` → `loadedCount`, `dropStand` → `dropProgress`, `geschaut` → `watchedMinutes`, `jetzt` → `now`, `speichern` → `save`, `aktualisieren` → `refresh`, `ort` → `whereIs`, `kanalVon` → `findChannel` |
| `fields.js` | `feld` → `field`, `lebendig` → `track` |
| `labels.js` | `SOURCES` → `sources`, `SWITCH_FIELDS` → `switchFields`, `CHAT_FIELD` → `chatField`, `BET_FIELDS` → `betFields`, `FILTER_FIELDS` → `filterFields`, `SERVICES` → `services`, `USEFUL` → `USEFUL_EVENTS`, `ZEITWAHL` → `periods`, `ereignisgruppen` → `eventGroups` |
| `ui.js` | `knopf` → `button`, `iconknopf` → `iconButton`, `gruppe` → `segmented`, `etikett` → `tag`, `kanalpille` → `channelPill`, `schalter` → `toggle`, `auswahl` → `select`, `suchfeld` → `searchField`, `abschnitt` → `section`, `karte` → `card`, `liste` → `list`, `zeile` → `row`, `hinweis` → `notice`, `leer` → `empty`, `frage` → `ask`, `formular` → `formDialog`, `passwortfeld` → `passwordField`, `blatt` → `sheet`, `menue` → `menu`, `meldung` → `toast` |
| `shapes.js` | `formflaeche` → `iconShape`, `form` → `shapePath`, `formVon` → `shapeOf`, `laden` → `loader`, `welle` → `wave` |
| `avatar.js` | `profilbild` → `avatar` |
| `color.js` | `faerben` → `applyColors`, `schema` → `scheme`, `farbenAusBild` → `colorsFromImage` |
| `charts.js` | `herkunftsbalken` → `sourceBar`, `herkunftsliste` → `sourceList`, `summe` → `total`, `tagebalken` → `dailyBars`, `alsTabelle` → `dataTable`, `tabellenknopf` → `tableToggle`, `tabelleZeigen` → `patchTable` |
| `channel-sheet.js` | `kanalBlatt` → `channelSheet`, `kanalVerlauf` → `channelHistory`, `ladefehler` → `loadError`, `takt` → `pacer` |
| `navigation.js` | `springe` → `jumpTo`, `bereiche` → `listDetail` |
| `app.js` | `steuern` → `control` |

Gone: `T` (names now come from functions such as `strategyName(key)`, `eventName(key)`), `ZEITEN` (`PERIODS`, `periodName()`, `periods()`), `nf.format(n)` (`num(n)`), every `'de-DE'` (`date()`, `time()`, `dateTime()`, `locale()`).

### Option names and values

`klasse` → `class`, `art` → `kind`, `groesse` → `size`, `voll` → `filled`, `gedrueckt` → `pressed`, `an` → `on`, `onweg` → `onremove`, `ton` → `tone`, `aktion` → `action`, `aktionen` → `actions`, `vorn` → `leading`, `hinten` → `trailing`, `unten` → `below`, `gefahr` → `danger`, `bild` → `image`, `gestalt` → `shape`, `einheit` → `unit`, `erben` → `inherit`, `bewegt` → `moving`, `wenn` → `when`, `titel` → `title`, `lebt` → `update`, `oben` → `top`, `anzahl` → `counts`. Methods: `setze` → `set`, `nachziehen` → `update`. State: `S.seite` → `S.page`, `S.teil` → `S.part`. Events: `stand` → `state`, `entwurf` → `draft`, `gespeichert` → `saved`, `seite` → `page`.

Kinds of buttons: `voll` → `filled`, `umriss` → `outlined`, `gefahr` → `danger`. Tones: `gut` → `good`, `warnung` → `warning`, `fehler` → `error`, `primaer` → `primary`, `sekundaer` → `secondary`, `tertiaer` → `tertiary`, `hoch` → `high`, `umriss` → `outlined`, `leise` → `quiet`.

Shapes: `kreis` → `circle`, `keks4` → `cookie4`, `keks6` → `cookie6`, `keks7` → `cookie7`, `keks9` → `cookie9`, `keks12` → `cookie12`, `klee4` → `clover4`, `klee8` → `clover8`, `sonne` → `sunny`, `blume` → `flower`.

### CSS classes

`knopf` → `btn`, `k-voll` → `btn-filled`, `k-tonal` → `btn-tonal`, `k-umriss` → `btn-outlined`, `k-text` → `btn-text`, `k-gefahr` → `btn-danger`, `g-xs` → `btn-xs`, `g-s` → `btn-s`, `g-m` → `btn-m`, `g-l` → `btn-l`, `nur` → `icon-only`, `spaltknopf` → `split-btn`, `spalt-rechts` → `split-end`, `lage` → `status-pill`, `l-good` → `status-good`, `l-warn` → `status-warning`, `l-bad` → `status-error`, `l-leise` → `status-quiet`, `gruppe` → `segmented`, `rollt` → `scrolls`, `voll` → `fill`, `fest` → `removable`, `etikett` → `tag`, `e-gut` → `tag-good`, `e-warnung` → `tag-warning`, `e-fehler` → `tag-error`, `e-live` → `tag-live`, `e-primaer` → `tag-primary`, `e-leise` → `tag-quiet`, `kanalpille` → `channel-pill`, `schalter` → `switch`, `schiene` → `track`, `knauf` → `thumb`, `feld` → `field`, `zahl` → `number`, `breit` → `wide`, `einheit` → `unit`, `auswahl` → `select`, `suche` → `search`, `regler` → `slider`, `regler-zahl` → `slider-value`, `fehlertext` → `error-text`, `abschnitt` → `section`, `kopf` → `head`, `aktionen` → `actions`, `karte` → `card`, `t-hoch` → `tone-high`, `t-umriss` → `tone-outlined`, `t-primaer` → `tone-primary`, `t-sekundaer` → `tone-secondary`, `t-tertiaer` → `tone-tertiary`, `liste` → `list`, `zeile` → `row`, `klickbar` → `clickable`, `gewaehlt` → `selected`, `vorn` → `leading`, `mitte` → `content`, `hinten` → `trailing`, `unten` → `below`, `titel` → `title`, `einstellung` → `setting`, `a-hinten` → `at-end`, `a-unten` → `at-below`, `a-umbruch` → `at-wrap`, `hinweis` → `notice`, `h-info` → `notice-info`, `h-warnung` → `notice-warning`, `h-fehler` → `notice-error`, `h-gut` → `notice-good`, `leer` → `empty`, `formflaeche` → `icon-shape`, `profil` → `avatar`, `profil-s` → `avatar-s`, `profil-m` → `avatar-m`, `profil-l` → `avatar-l`, `profil-xl` → `avatar-xl`, `grund` → `bg`, `ton-0` → `hue-0`, `ton-1` → `hue-1`, `ton-2` → `hue-2`, `laden` → `loader`, `laden-s` → `loader-s`, `laden-m` → `loader-m`, `laden-l` → `loader-l`, `welle` → `wave`, `welle-an` → `wave-done`, `welle-linie` → `wave-line`, `welle-rest` → `wave-rest`, `bewegt` → `moving`, `dialog-aktionen` → `dialog-actions`, `blatt` → `sheet`, `blatt-kopf` → `sheet-head`, `blatt-inhalt` → `sheet-body`, `niedrig` → `short`, `geht` → `closing`, `menue` → `menu`, `offen` → `open`, `gefahr` → `danger`, `da` → `shown`, `tabelle` → `table`, `rechts` → `end`, `ziffern` → `tabular`, `leise` → `quiet`, `klein` → `small`, `einzeilig` → `truncate`, `negativ` → `negative`, `unsichtbar` → `sr-only`, `stapel` → `stack`, `eng` → `tight`, `spalten` → `columns`, `rahmen` → `shell`, `mit-leiste` → `has-save-bar`, `seite` → `page`, `start` → `splash`, `kopfleiste` → `top-bar`, `kopftext` → `top-bar-text`, `navigation` → `nav`, `ziel` → `nav-item`, `ziel-icon` → `nav-icon`, `ziel-text` → `nav-text`, `marke` → `brand`, `mehr` → `more`, `ansage` → `banner`, `a-primaer` → `banner-primary`, `a-fehler` → `banner-error`, `a-leise` → `banner-quiet`, `sparleiste` → `save-bar`, `s-uebersicht` → `page-overview`, `s-kanaele` → `page-channels`, `s-drops` → `page-drops`, `s-wetten` → `page-bets`, `s-sammeln` → `page-rules`, `s-meldungen` → `page-alerts`, `s-protokoll` → `page-log`, `s-system` → `page-system`, `dia` → `chart`, `dia-bild` → `chart-plot`, `dia-tip` → `chart-tip`, `dia-linie` → `chart-grid`, `grundlinie` → `zero`, `dia-band` → `chart-band`, `dia-flaeche` → `chart-bar`, `dia-verlauf` → `chart-line`, `dia-schatten` → `chart-area`, `dia-ende` → `chart-end`, `dia-punkt` → `chart-dot`, `dia-faden` → `chart-cursor`, `dia-ereignis` → `chart-mark`, `gemischt` → `mixed`, `dia-tip-werte` → `chart-tip-values`, `dia-tip-ereignis` → `chart-tip-mark`, `dia-legende` → `chart-legend`, `dia-tabelle` → `chart-table`, `dia-farbe` → `swatch`, `dia-zeichen` → `mark-icon`, `dia-box` → `chart-box`, `dia-leer` → `chart-empty`, `dia-wartet` → `is-loading`, `dia-jetzt` → `chart-now`, `q-watch` → `src-watch`, `q-claim` → `src-claim`, `q-streak` → `src-streak`, `q-raid` → `src-raid`, `q-bets` → `src-bets`, `q-other` → `src-other`, `herkunftsbalken` → `source-bar`, `hb-stueck` → `source-part`, `hb-leer` → `is-empty`, `herkunftsliste` → `source-list`, `mit-anzahl` → `with-counts`, `kanalblatt` → `channel-sheet`, `kb-bild` → `cs-avatar`, `kb-wer` → `cs-who`, `kb-konto` → `cs-balance`, `kb-aktionen` → `cs-actions`, `kb-summe` → `cs-sum`, `kb-kopf` → `cs-head`, `kb-teil` → `cs-part`, `kb-zeile` → `cs-row`, `bereiche` → `list-detail`, `bereiche-liste` → `ld-list`, `bereiche-oben` → `ld-top`, `bereich` → `ld-detail`, `bereich-kopf` → `ld-head`, `bereich-inhalt` → `ld-body`, `hier` → `here`, `marken` → `ld-flags`, `weiter` → `ld-go`, `zurueck` → `ld-back`, `wechselt` → `swapping`, `gefunden` → `found`, `zieht` → `dragging`

### Custom properties, keyframes, data attributes

`--rand` → `--gutter`, `--luecke` → `--gap`, `--nav-unten` → `--nav-bottom`, `--nav-links` → `--nav-left`, `--k-grund` → `--btn-bg`, `--k-text` → `--btn-fg`, `--l-grund` → `--status-bg`, `--l-text` → `--status-fg`, `--schalter` → `--switch-on`, `--schalter-auf` → `--switch-thumb`, `--wert` → `--value`, `--linie` → `--line`, `--p-grund` → `--avatar-bg`, `--p-text` → `--avatar-fg`, `--gut` → `--good`, `--gut-flaeche` → `--good-container`, `--auf-gut-flaeche` → `--on-good-container`, `--warnung` → `--warning`, `--warnung-flaeche` → `--warning-container`, `--auf-warnung-flaeche` → `--on-warning-container`, `--live-flaeche` → `--live-container`, `--auf-live-flaeche` → `--on-live-container`, `--watch-flaeche` → `--watch-container`, `--auf-watch-flaeche` → `--on-watch-container`, `--claim-flaeche` → `--claim-container`, `--auf-claim-flaeche` → `--on-claim-container`, `--streak-flaeche` → `--streak-container`, `--auf-streak-flaeche` → `--on-streak-container`, `--raid-flaeche` → `--raid-container`, `--auf-raid-flaeche` → `--on-raid-container`, `--bets-flaeche` → `--bets-container`, `--auf-bets-flaeche` → `--on-bets-container`, `--other-flaeche` → `--other-container`, `--auf-other-flaeche` → `--on-other-container`, `--q` → `--src`, `--q-flaeche` → `--src-container`, `--q-text` → `--on-src-container`, `--dia-hoehe` → `--chart-height`, `--dia-grund` → `--chart-bg`

Keyframes: `puls` → `pulse`, `welle` → `wave`, `auf` → `fade-in`, `blatt` → `sheet`, `hoch` → `rise`, `weg` → `page-out`, `her` → `page-in`, `gefunden` → `found`, `bereich` → `ld-swap`. Attributes: `data-seite` → `data-page`, `data-pfad` → `data-path`, `data-wert` → `data-value`, `data-regel` → `data-rule`. Ids: `meldung` → `toast`, `seite` → `page`, `banner` → `banners`. View transitions: `seite` → `page`, `navigation` → `nav`, `kopf` → `top-bar`, `sparleiste` → `save-bar`.

