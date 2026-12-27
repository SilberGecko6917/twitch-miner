// Diagramme: Punkte pro Tag (gestapelte Balken), Punkteverlauf (Linie mit Ereignissen) und Herkunftsbalken. Aussehen: css/diagramme.css.
// Alle ziehen mit .setze(daten) nach, ohne neu zu entstehen: Fokus, Tooltip und gewählte Stelle bleiben erhalten.
import { h, svg, nf, signed, wenn } from './dom.js';
import { SOURCES, REASON } from './texte.js';
import { icon, iconknopf } from './ui.js';

export const summe = (von) => Object.values(von ?? {}).reduce((a, v) => a + v[0], 0);
const betrag = (n) => h('span', { class: n < 0 ? 'negativ' : '' }, signed(n));

// --- Herkunft -----------------------------------------------------------------
/** Ein verbundener Balken: jedes Stück eine Quelle, der Name steht darin, wenn er passt. Verluste stehen nur in der Liste darunter.
 *  .setze({ watch: [Punkte, Anzahl], … }) schiebt die Stücke weiter. */
export function herkunftsbalken() {
  const stuecke = Object.fromEntries(SOURCES.map(([k, name]) => [k, h('span', { class: `hb-stueck q-${k}`, hidden: true }, h('i'), h('span', {}, name))]));
  const el = h('div', { class: 'herkunftsbalken', role: 'img' }, Object.values(stuecke));
  el.setze = (von) => {
    for (const [k] of SOURCES) { const n = Math.max(0, von?.[k]?.[0] ?? 0); stuecke[k].hidden = !n; stuecke[k].style.flexGrow = n; }
    const teile = SOURCES.filter(([k]) => von?.[k]?.[0]).map(([k, name]) => `${name} ${signed(von[k][0])}`);
    el.classList.toggle('hb-leer', !SOURCES.some(([k]) => von?.[k]?.[0] > 0)); el.setAttribute('aria-label', teile.length ? `Herkunft: ${teile.join(', ')}` : 'Noch keine Punkte');
  };
  return el;
}
/** Liste zum Balken: Farbe, Name, Punkte. Mit anzahl auch, wie oft. */
export function herkunftsliste({ anzahl = false } = {}) {
  const el = h('ul', { class: `herkunftsliste ${anzahl ? 'mit-anzahl' : ''}` });
  el.setze = (von) => wenn(el, von ?? {}, () => SOURCES.filter(([k]) => von?.[k]?.[0] || (anzahl && von?.[k]?.[1])).map(([k, name, erklaerung]) => h('li', { title: `${erklaerung} (${nf.format(von[k][1])}×)` },
    h('i', { class: `dia-farbe q-${k} ${von[k][0] < 0 ? 'minus' : ''}` }), h('span', { class: 'name' }, name), anzahl && h('span', { class: 'leise' }, von[k][1] ? `${nf.format(von[k][1])}×` : ''), h('b', {}, betrag(von[k][0])))));
  return el;
}

// --- Gemeinsames ----------------------------------------------------------------
/** Tabelle statt Diagramm, gleich hoch. Ab Spalte `ab` rechtsbündig. */
export function alsTabelle(kopf, zeilen, ab) {
  const reihe = (tag, werte) => h('tr', {}, werte.map((v, i) => h(tag, { class: i >= ab ? 'rechts' : '', scope: tag === 'th' ? 'col' : undefined }, v)));
  return h('div', { class: 'tabelle dia-tabelle', tabIndex: 0, role: 'region', 'aria-label': 'Werte als Tabelle' }, h('table', {}, h('thead', {}, reihe('th', kopf)), h('tbody', {}, zeilen.map((z) => reihe('td', z)))));
}
/** Umschalter zwischen Diagramm und Tabelle. */
export function tabellenknopf(an, onwechsel) {
  const el = iconknopf('table_rows', 'Als Tabelle zeigen', { gedrueckt: an, onclick: () => { an = !an; el.setAttribute('aria-pressed', String(an)); onwechsel(an); } });
  return el;
}
function schrittweite(spanne) {
  const roh = Math.max(spanne, 4) / 5, zehner = 10 ** Math.floor(Math.log10(roh));
  return Math.max(1, [1, 2, 2.5, 5, 10].find((m) => m * zehner >= roh && (m !== 2.5 || zehner > 1)) * zehner);
}
/** Waagerechte Linien mit Beschriftung. Gibt den linken Rand zurück, den die Zahlen brauchen. */
const randLinks = (lo, hi) => Math.max(nf.format(lo).length, nf.format(hi).length) * 7 + 12;
const linien = (lo, hi, schritt, L, W, Y) => Array.from({ length: Math.round((hi - lo) / schritt) + 1 }, (_, i) => lo + i * schritt).flatMap((v) => [
  svg('line', { class: `dia-linie ${v === 0 && lo < 0 ? 'grundlinie' : ''}`, x1: L, x2: W, y1: Math.round(Y(v)) + .5, y2: Math.round(Y(v)) + .5 }), svg('text', { class: 'ziffern', x: L - 10, y: Y(v), dy: '.35em', 'text-anchor': 'end' }, nf.format(v).replace('-', '−'))]);

/**
 * Fläche, die sich an ihre Größe anpasst und mit Maus, Finger und Tasten abtasten lässt.
 * zeichnen(daten, breite, hoehe) → { bild, stellen: [{ x, wert, text, tip: () => Knoten, griff }], tasten: [Index, …], zeige(stelle | null) }
 */
function flaeche(name, zeichnen) {
  const bild = h('div', { class: 'dia-bild' }), tip = h('div', { class: 'dia-tip', hidden: true });
  const el = h('div', { class: 'dia', tabIndex: 0, role: 'slider', 'aria-label': `${name}, mit den Pfeiltasten durchgehen`, 'aria-valuemin': 0 }, bild, tip);
  let daten, b, wahl = null; // wahl: Zeitpunkt der gewählten Stelle, sie überlebt das Nachziehen
  const melde = (i) => { el.setAttribute('aria-valuenow', i); el.setAttribute('aria-valuetext', b.stellen[i].text); };
  const weg = () => { if (wahl === null) return; wahl = null; tip.hidden = true; b?.zeige(null); };
  const zeige = (i) => {
    const s = b?.stellen[i]; if (!s) return weg();
    if (s.wert !== wahl || tip.hidden) { tip.replaceChildren(...[s.tip()].flat(9).filter(Boolean)); tip.hidden = false; }
    wahl = s.wert; b.zeige(s); melde(i);
    const W = el.clientWidth, w = tip.offsetWidth; tip.style.left = `${Math.max(0, Math.min(W - w, s.x > W / 2 ? s.x - w - 16 : s.x + 16))}px`;
  };
  const naechste = (abstand) => b.stellen.reduce((best, s, i) => { const d = abstand(s); return d < best[1] ? [i, d] : best; }, [0, Infinity])[0];
  const unter = (e) => { const x = e.clientX - el.getBoundingClientRect().left; return naechste((s) => Math.abs(s.x - x) - (s.griff ?? 0)); };
  const male = () => {
    const W = el.clientWidth, H = el.clientHeight; if (!daten || !W || !H) return;
    b = zeichnen(daten, W, H); bild.replaceChildren(b.bild); el.setAttribute('aria-valuemax', b.stellen.length - 1);
    if (wahl === null) return melde(b.stellen.length - 1);
    const i = naechste((s) => Math.abs(s.wert - wahl)); wahl = null; zeige(i);
  };
  el.addEventListener('pointermove', (e) => { if (b) zeige(unter(e)); });
  el.addEventListener('pointerdown', (e) => {
    if (!b) return; zeige(unter(e));
    if (e.pointerType !== 'mouse') { const raus = (r) => { if (!el.contains(r.target)) { weg(); document.removeEventListener('pointerdown', raus, true); } }; document.addEventListener('pointerdown', raus, true); }
  });
  el.addEventListener('pointerleave', (e) => { if (e.pointerType === 'mouse') weg(); });
  el.addEventListener('pointercancel', weg);
  el.addEventListener('focus', () => { if (b && el.matches(':focus-visible') && wahl === null) zeige(b.stellen.length - 1); });
  el.addEventListener('blur', weg);
  el.addEventListener('keydown', (e) => {
    if (!b) return;
    if (e.key === 'Escape' && wahl !== null) { e.stopPropagation(); e.preventDefault(); return weg(); }
    const jetzt = wahl === null ? b.stellen.length - 1 : naechste((s) => Math.abs(s.wert - wahl)), t = b.tasten;
    const vor = t.findLastIndex((i) => i < jetzt), nach = t.findIndex((i) => i > jetzt);
    const ziel = { ArrowLeft: t[Math.max(0, vor)], ArrowRight: t[nach < 0 ? t.length - 1 : nach], PageUp: t[Math.max(0, vor - 6)], PageDown: t[nach < 0 ? t.length - 1 : Math.min(t.length - 1, nach + 6)], Home: t[0], End: t.at(-1) }[e.key];
    if (ziel === undefined) return;
    e.preventDefault(); zeige(ziel);
  });
  // Beobachtet die Größe nur, solange das Diagramm auf der Seite steht. setze() schaltet es wieder ein.
  let beobachtet = false, da = false;
  const waechter = new ResizeObserver(() => { if (el.isConnected) { da = true; male(); } else if (da) { waechter.disconnect(); beobachtet = da = false; } });
  el.setze = (neu) => { daten = neu; if (!beobachtet) { beobachtet = true; waechter.observe(el); } male(); };
  return el;
}

// --- Punkte pro Tag ---------------------------------------------------------------
/** .setze({ tage: [{ d: Date, von: { watch: [Punkte, Anzahl], … }, bekannt }], arten: ['watch', …] }) */
export const tagebalken = () => flaeche('Punkte pro Tag', ({ tage, arten }, W, H) => {
  const OBEN = 12, UNTEN = 28, hoehe = (t, z) => arten.reduce((a, k) => a + Math.max(0, z * (t.von[k]?.[0] ?? 0)), 0);
  let hi = Math.max(...tage.map((t) => hoehe(t, 1))), lo = -Math.max(...tage.map((t) => hoehe(t, -1)));
  const schritt = schrittweite(hi - lo); hi = Math.max(schritt, Math.ceil(hi / schritt) * schritt); lo = Math.floor(lo / schritt) * schritt || 0;
  const L = randLinks(lo, hi), Y = (v) => OBEN + (1 - (v - lo) / (hi - lo)) * (H - OBEN - UNTEN), band = (W - L) / tage.length, breit = Math.max(2, Math.min(24, band * .72));
  const grund = svg('rect', { class: 'dia-band', y: OBEN - 6, width: Math.max(band, breit + 6), height: H - OBEN - UNTEN + 12, rx: 8, visibility: 'hidden' });
  const jeder = Math.ceil(tage.length / Math.max(2, Math.floor((W - L) / 56))), kinder = [];
  const stellen = tage.map((tag, i) => {
    const mitte = L + band * (i + .5), x = mitte - breit / 2;
    for (const z of [1, -1]) {
      const teile = arten.map((k) => [k, z * (tag.von[k]?.[0] ?? 0)]).filter(([, n]) => n > 0); let bis = 0;
      teile.forEach(([k, n], j) => {
        const von = Y(z * bis) - (j ? 2 * z : 0), ende = Y(z * (bis += n)), hoch = Math.max(1, Math.abs(ende - von)), r = j === teile.length - 1 ? Math.min(4, breit / 2, hoch) : 0, y1 = von - z * hoch;
        if (j && Math.abs(Y(z * bis) - Y(z * (bis - n))) < 2.5 && j < teile.length - 1) return; // dünner als die Fuge: steht in Tooltip und Tabelle
        kinder.push(svg('path', { class: `dia-flaeche q-${k}`, d: `M${x} ${von}V${y1 + z * r}Q${x} ${y1} ${x + r} ${y1}H${x + breit - r}Q${x + breit} ${y1} ${x + breit} ${y1 + z * r}V${von}Z` })); // nur das freie Ende ist rund
      });
    }
    const zurueck = tage.length - 1 - i, kurz = tag.d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit' });
    if (zurueck % jeder === 0) kinder.push(svg('text', { class: zurueck ? '' : 'dia-jetzt', x: zurueck ? mitte : Math.min(mitte, W - 16), y: H - 8, 'text-anchor': 'middle' }, zurueck ? kurz : 'Heute'));
    const lang = zurueck ? tag.d.toLocaleDateString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit' }) : 'Heute', teile = SOURCES.filter(([k]) => tag.von[k]?.[0]), ganz = summe(tag.von);
    return { x: mitte, wert: tag.d.getTime(), text: `${lang}: ${tag.bekannt ? `${signed(ganz)} Punkte${teile.length ? `, ${teile.map(([k, name]) => `${name} ${signed(tag.von[k][0])}`).join(', ')}` : ''}` : 'keine Daten'}`,
      tip: () => [h('b', {}, tag.bekannt ? `${signed(ganz)} Punkte` : 'Keine Daten'), h('span', { class: 'leise' }, lang),
        teile.length > 0 && h('div', { class: 'dia-tip-werte' }, teile.map(([k, name]) => [h('i', { class: `dia-farbe q-${k}` }), h('b', {}, betrag(tag.von[k][0])), h('span', {}, name)]))] };
  });
  return { bild: svg('svg', { width: W, height: H, 'aria-hidden': 'true' }, grund, linien(lo, hi, schritt, L, W, Y), kinder), stellen, tasten: stellen.map((_, i) => i),
    zeige: (s) => { grund.setAttribute('visibility', s ? 'visible' : 'hidden'); if (s) grund.setAttribute('x', s.x - Math.max(band, breit + 6) / 2); } };
});

// --- Punkteverlauf eines Kanals ------------------------------------------------------
/** Art der Markierung → [Farbe, Icon, Name] */
export const EREIGNIS = { streak: ['streak', 'local_fire_department', 'Streak'], raid: ['raid', 'groups', 'Raid'], win: ['bets', 'emoji_events', 'Wette gewonnen'], lose: ['bets', 'close', 'Wette verloren'], bet: ['bets', 'casino', 'Wette gesetzt'] };
/** Ein Einsatz, dessen Ergebnis kurz danach folgt, steht nicht doppelt da. */
export const ereignisse = (marks) => marks.filter((m, i) => m.kind !== 'bet' || !marks.slice(i + 1, i + 8).some((n) => ['win', 'lose'].includes(n.kind) && n.text === m.text && n.x - m.x < 2 * 3600e3));
export const zeitpunkt = (t) => new Date(t).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });

/** Glatte Zeitpunkte für die Achse, an der Ortszeit ausgerichtet. */
function zeitmarken(von, bis, hoechstens) {
  const STD = 3600e3, spanne = bis - von, d = new Date(von), out = []; d.setHours(0, 0, 0, 0);
  if (spanne > 120 * 24 * STD) {
    const monate = Math.ceil(spanne / (30.4 * 24 * STD) / hoechstens);
    for (d.setDate(1); d <= bis; d.setMonth(d.getMonth() + monate)) out.push([d.getTime(), d.toLocaleDateString('de-DE', d.getMonth() ? { month: 'short' } : { month: 'short', year: '2-digit' })]);
  } else {
    const s = [.25, .5, 1, 2, 3, 6, 12, 24, 48, 72, 168, 336, 672, 1344].find((n) => spanne / (n * STD) <= hoechstens) ?? 1344;
    const text = (t) => (s >= 24 || !(t.getHours() + t.getMinutes()) ? t.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit' }) : t.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' }));
    while (d <= bis) { out.push([d.getTime(), text(d)]); if (s >= 24) d.setDate(d.getDate() + s / 24); else d.setTime(d.getTime() + s * STD); }
  }
  return out.filter(([t]) => t >= von);
}
/** .setze({ points: [{ x, y, z }], marks: [{ x, text, kind }], bis: Zeit in ms }) Der Kontostand gilt bis zur nächsten Änderung, deshalb Stufen. */
export const verlaufslinie = () => flaeche('Punkteverlauf', ({ points, marks, bis }, W, H) => {
  const spur = marks.length ? 30 : 0, OBEN = 12, UNTEN = 28 + spur, BODEN = H - UNTEN, RECHTS = 6, x0 = points[0].x, x1 = Math.max(bis, points.at(-1).x, x0 + 1);
  let lo = Infinity, hi = -Infinity; for (const p of points) { lo = Math.min(lo, p.y); hi = Math.max(hi, p.y); }
  const schritt = schrittweite(hi - lo); lo = Math.floor(lo / schritt) * schritt; hi = Math.max(lo + schritt, Math.ceil(hi / schritt) * schritt);
  const L = randLinks(lo, hi), X = (t) => L + ((t - x0) / (x1 - x0)) * (W - L - RECHTS), Y = (v) => OBEN + (1 - (v - lo) / (hi - lo)) * (BODEN - OBEN);
  const stand = (t) => points[Math.max(0, points.findLastIndex((p) => p.x <= t))].y;
  const weg = `${points.map((p, i) => (i ? `H${X(p.x).toFixed(1)}V${Y(p.y).toFixed(1)}` : `M${X(p.x).toFixed(1)} ${Y(p.y).toFixed(1)}`)).join('')}H${X(x1).toFixed(1)}`;

  // Ereignisse in einer eigenen Spur. Was sich überdecken würde, wird zu einem Stück mit Anzahl.
  const hoehe = 22; let gruppen = marks.filter((m) => m.x >= x0 && m.x <= x1).map((m) => ({ marken: [m], x: X(m.x) }));
  const gleich = (g) => g.marken.every((m) => m.kind === g.marken[0].kind), breite = (g) => (g.marken.length > 1 ? (gleich(g) ? 38 : 28) : hoehe);
  for (let i = 1; i < gruppen.length;) {
    const a = gruppen[i - 1], b = gruppen[i];
    if (b.x - a.x >= (breite(a) + breite(b)) / 2 + 2) { i++; continue; }
    const marken = [...a.marken, ...b.marken]; gruppen.splice(i - 1, 2, { marken, x: (X(marken[0].x) + X(marken.at(-1).x)) / 2 }); i = Math.max(1, i - 1);
  }
  gruppen = gruppen.map((g) => ({ ...g, x: Math.max(L + breite(g) / 2, Math.min(W - breite(g) / 2, g.x)) }));
  const knubbel = gruppen.map((g) => {
    const [farbe, zeichen] = EREIGNIS[g.marken[0].kind], einig = gleich(g), w = breite(g), n = g.marken.length, bild = icon(zeichen, { voll: true });
    for (const [k, v] of Object.entries({ x: g.x - (n > 1 ? 15 : 7), y: BODEN + 16 - 7, width: 14, height: 14 })) bild.setAttribute(k, v);
    return svg('g', { class: `dia-ereignis ${einig ? `q-${farbe}` : 'gemischt'}` }, svg('rect', { x: g.x - w / 2, y: BODEN + 16 - hoehe / 2, width: w, height: hoehe, rx: hoehe / 2 }), einig && bild, n > 1 && svg('text', { x: g.x + (einig ? 8 : 0), y: BODEN + 16, dy: '.35em', 'text-anchor': 'middle' }, n));
  });
  const platz = W < 480 ? 4 : 6, zeile = (m) => { const [farbe, zeichen, name] = EREIGNIS[m.kind]; return h('div', { class: 'dia-tip-ereignis' }, h('span', { class: `dia-zeichen q-${farbe}` }, icon(zeichen, { voll: true })), h('span', {}, `${name}${m.text ? (/^[+-]\d+$/.test(m.text) ? ` ${signed(Number(m.text))}` : `: ${m.text}`) : ''}`)); };

  const stellen = [
    ...points.map((p) => ({ x: X(p.x), y: Y(p.y), wert: p.x, text: `${zeitpunkt(p.x)}: ${nf.format(p.y)} Punkte`, tip: () => [h('b', {}, `${nf.format(p.y)} Punkte`), h('span', { class: 'leise' }, `${zeitpunkt(p.x)}${p.z ? ` · ${REASON[p.z] ?? p.z}` : ''}`)] })),
    ...gruppen.map((g) => { const t = g.marken.at(-1).x, n = g.marken.length; return { x: g.x, y: Y(stand(t)), wert: t, griff: 10, ereignis: true, text: `${zeitpunkt(t)}: ${nf.format(stand(t))} Punkte, ${g.marken.map((m) => `${EREIGNIS[m.kind][2]} ${m.text}`).join(', ')}`,
      tip: () => [h('b', {}, `${nf.format(stand(t))} Punkte`), h('span', { class: 'leise' }, n > 1 ? `${zeitpunkt(g.marken[0].x)} bis ${zeitpunkt(t)}` : zeitpunkt(t)), g.marken.slice(-platz).map(zeile), n > platz && h('span', { class: 'leise' }, `und ${n - platz} davor`)] }; }),
    { x: X(x1), y: Y(points.at(-1).y), wert: x1, text: `Jetzt: ${nf.format(points.at(-1).y)} Punkte`, tip: () => [h('b', {}, `${nf.format(points.at(-1).y)} Punkte`), h('span', { class: 'leise' }, 'Jetzt')] },
  ].sort((a, b) => a.x - b.x);
  const tasten = []; let zuletzt = -Infinity;
  stellen.forEach((s, i) => { if (s.ereignis || s.x - zuletzt >= W / 24 || i === stellen.length - 1) { tasten.push(i); zuletzt = s.x; } });

  const faden = svg('line', { class: 'dia-faden', y1: OBEN, y2: BODEN + (spur ? 4 : 0) }), kreis = svg('circle', { class: 'dia-punkt', r: 5 }), zeiger = svg('g', { visibility: 'hidden' }, faden, kreis);
  const achse = zeitmarken(x0, x1, Math.max(2, Math.floor((W - L) / 56))).filter(([t]) => X(t) < W - 52 && X(t) > L + 12);
  return { stellen, tasten, bild: svg('svg', { width: W, height: H, 'aria-hidden': 'true' }, linien(lo, hi, schritt, L, W, Y), achse.map(([t, text]) => svg('text', { x: X(t), y: H - 8, 'text-anchor': 'middle' }, text)), svg('text', { class: 'dia-jetzt', x: W, y: H - 8, 'text-anchor': 'end' }, 'Jetzt'),
    svg('path', { class: 'dia-schatten', d: `${weg}V${BODEN}H${L}Z` }), svg('path', { class: 'dia-verlauf', d: weg }), svg('circle', { class: 'dia-ende', cx: X(x1), cy: Y(points.at(-1).y), r: 4 }), knubbel, zeiger),
  zeige: (s) => { zeiger.setAttribute('visibility', s ? 'visible' : 'hidden'); if (!s) return; faden.setAttribute('x1', s.x); faden.setAttribute('x2', s.x); kreis.setAttribute('cx', s.x); kreis.setAttribute('cy', s.y); } };
});
/** Was die Zeichen unter der Linie bedeuten, nur die vorhandenen. */
export const ereignislegende = (marks) => h('ul', { class: 'dia-legende' }, Object.entries(EREIGNIS).filter(([k]) => marks.some((m) => m.kind === k)).map(([, [farbe, zeichen, name]]) => h('li', {}, h('span', { class: `dia-zeichen q-${farbe}` }, icon(zeichen, { voll: true })), name)));
