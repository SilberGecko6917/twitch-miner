// Channels: favorites in their order, followed and ignored channels. Plus the sheet with the own settings of a channel.
import { h, get, put, clone, patch } from '../dom.js';
import { t, rich, listOf, num, dateTime } from '../i18n.js';
import { S, on, changed, ignoreChannel, loadedCount } from '../store.js';
import { field } from '../fields.js';
import { switchFields, chatField, betFields, filterFields, conditionName, measureName, priority } from '../labels.js';
import { icon, button, iconButton, segmented, chip, toggle, searchField, section, list, row, notice, empty, sheet, menu, toast } from '../ui.js';
import { avatar, inDanger, streakText } from '../avatar.js';

const PARTS = ['favorites', 'followed', 'ignored'];
const FIRST = 8, STEP = 30; // this many followed channels are shown at first, and this many more with each click
const VALID = /^[a-z0-9_]{1,25}$/;

let parts = null;          // elements of the open page
let live = new Map();      // name → entry of S.state.streamers, ready = its points are loaded
let search = '', liveOnly = false, limit = FIRST;
let dragging = false;      // a row is being dragged right now
let reported = S.errors;   // the sheet has already opened for these errors
let stay = false;          // built again after saving or discarding: do not jump

const place = (name) => S.draft.streamers.findIndex((s) => s.username === name);
const isFavorite = (name) => place(name) >= 0;
const isIgnored = (name) => S.draft.blacklist.includes(name);
/** The miner is not working, so nobody is live or being watched as far as we know. */
const resting = () => ['offline', 'paused'].includes(S.state.status);
/** A points rule before the order always fills both slots already. */
const pointsFirst = () => S.draft.priority.slice(0, S.draft.priority.indexOf('ORDER')).some((p) => p.startsWith('POINTS'));
const ownCount = ({ overrides: o }) => Object.keys(o).filter((k) => k !== 'bet').length + Object.keys(o.bet ?? {}).length;
const points = (n) => t('channels.info.points', { count: n });
/** The first five names, the rest as a number */
const nameList = (names) => { const first = names.slice(0, 5).join(', '); return names.length > 5 ? t('channels.names', { names: first, count: names.length - 5 }) : first; };
const dropErrors = (start) => { for (const path of Object.keys(S.errors)) if (path.startsWith(start)) delete S.errors[path]; };

// --- Keep lists up to date and move their rows --------------------------------
/** Brings the children of box in line with names. Elements that are there already stay the same and keep the focus. */
function reconcile(box, names, build, show) {
  const old = box.rows, next = new Map(names.map((n) => [n, old?.get(n) ?? build(n)])), focus = document.activeElement;
  const insert = (el, before) => (box.moveBefore && box.isConnected && el.parentNode === box ? box.moveBefore(el, before) : box.insertBefore(el, before));
  old?.forEach((el, n) => { if (!next.has(n)) el.remove(); });
  names.forEach((n, i) => {
    const el = next.get(n), here = box.children[i] ?? null;
    if (here !== el) { if (here?.nextElementSibling === el) insert(here, null); else insert(el, here); }
    if (old && !old.has(n)) { el.classList.add('ch-new'); el.addEventListener('animationend', () => el.classList.remove('ch-new'), { once: true }); }
    show?.(el, n, i);
  });
  box.rows = next;
  if (focus !== document.activeElement && box.contains(focus)) focus.focus({ preventScroll: true });
}
/** Runs a change and then lets everything spring to its new place. keepVisible: name that has to stay on the screen. */
function animated(change, keepVisible) {
  if (!parts) return change();
  const boxes = [parts.favorites, parts.followed, parts.ignored], before = new Map(), moves = [];
  // Where each row can be seen right now, even in the middle of a movement
  for (const el of boxes.flatMap((box) => [...box.children])) { const r = el.getBoundingClientRect(); before.set(el, [r.left + (r.width - el.offsetWidth) / 2, r.top + scrollY + (r.height - el.offsetHeight) / 2]); }
  change();
  for (const box of boxes) {
    const r = box.getBoundingClientRect(), left = r.left - box.offsetLeft, top = r.top + scrollY - box.offsetTop;
    for (const el of box.children) {
      const [x, y] = before.get(el) ?? [left + el.offsetLeft, top + el.offsetTop], dx = x - left - el.offsetLeft, dy = y - top - el.offsetTop;
      if (Math.abs(dx) + Math.abs(dy) > 1 || el.style.translate) moves.push([el, dx, dy]);
    }
    const target = keepVisible && box.rows.get(keepVisible), y = target && top + target.offsetTop - scrollY;
    if (target) scrollBy(0, Math.min(0, y - 96) || Math.max(0, y + target.offsetHeight + 128 - innerHeight));
  }
  for (const [el, x, y] of moves) { el.classList.add('ch-still'); el.style.translate = `${x}px ${y}px`; }
  if (moves.length) moves[0][0].getBoundingClientRect(); // let it calculate once, otherwise there is no transition
  for (const [el] of moves) { el.classList.remove('ch-still'); el.style.translate = ''; }
}
/** Changes the favorites. Errors of the server belong to a position and move along. */
function edit(fn) {
  const old = [...S.draft.streamers], moved = {};
  fn(S.draft.streamers);
  delete S.errors.streamers;
  for (const [path, text] of Object.entries(S.errors)) {
    const [, index, rest] = path.match(/^streamers\.(\d+)(\..+)$/) ?? [];
    if (!index) continue;
    const now = S.draft.streamers.indexOf(old[index]);
    if (now >= 0) moved[`streamers.${now}${rest}`] = text;
    delete S.errors[path];
  }
  Object.assign(S.errors, moved);
  changed();
}
/** After removing a row the keyboard should not fall back to the top of the page. */
function keepFocus(box, i, selector) {
  if (document.activeElement && document.activeElement !== document.body) return;
  const target = box.children[Math.min(i, box.children.length - 1)]?.querySelector(selector) ?? (matchMedia('(pointer: fine)').matches ? box.closest('section').querySelector('input') : null); // on a phone the input would open the keyboard
  target?.focus({ preventScroll: true });
}

// --- Actions --------------------------------------------------------------------
function move(name, to, keepVisible) {
  const from = place(name), total = S.draft.streamers.length;
  if (to < 0 || to >= total) { parts.announcer.textContent = t(to < 0 ? 'channels.favorite.atTop' : 'channels.favorite.atBottom', { name }); return; }
  if (to !== from) animated(() => edit((l) => l.splice(to, 0, ...l.splice(from, 1))), keepVisible && name);
  parts.announcer.textContent = t('channels.favorite.moved', { name, place: to + 1, total });
}
const newFavorite = (name) => ({ enabled: true, overrides: {}, username: name });
const undo = (onclick) => ({ text: t('channels.undo'), onclick });
function removeFavorite(name) {
  const i = place(name), entry = S.draft.streamers[i];
  animated(() => edit((l) => l.splice(i, 1))); keepFocus(parts.favorites, i, '.ch-more');
  toast(t('channels.favorite.removed', { name }), undo(() => { if (!isFavorite(name)) animated(() => edit((l) => l.splice(i, 0, entry))); }));
}
const followedIndex = (name) => [...parts.followed.children].indexOf(parts.followed.rows.get(name));
function makeFavorite(name) {
  const i = followedIndex(name);
  animated(() => edit((l) => l.push(newFavorite(name)))); keepFocus(parts.followed, i, '.btn');
  toast(t('channels.favorite.added', { name, place: S.draft.streamers.length }), undo(() => { if (isFavorite(name)) animated(() => edit((l) => l.splice(place(name), 1))); }));
}
function ignore(name) {
  const i = followedIndex(name);
  animated(() => ignoreChannel(name)); keepFocus(parts.followed, i, '.btn + .btn');
  toast(t('channels.ignored.added', { name }), undo(() => animated(() => { S.draft.blacklist = S.draft.blacklist.filter((n) => n !== name); changed(); })));
}
function unignore(name) {
  const i = S.draft.blacklist.indexOf(name);
  animated(() => { S.draft.blacklist.splice(i, 1); dropErrors('blacklist'); changed(); }); keepFocus(parts.ignored, i, 'button');
  toast(t('channels.ignored.removed', { name }), undo(() => { if (!isIgnored(name)) animated(() => { S.draft.blacklist.splice(i, 0, name); changed(); }); }));
}

// --- Change the order by dragging the handle ------------------------------------
function drag(e, name) {
  if (e.button || !e.isPrimary || dragging) return;
  e.preventDefault();
  const handle = e.currentTarget, box = parts.favorites, rows = [...box.children], from = place(name), el = rows[from], last = rows.length - 1;
  const spots = rows.map((r) => ({ top: r.offsetTop, height: r.offsetHeight })), own = spots[from], step = own.height + (parseFloat(getComputedStyle(box).rowGap) || 0);
  const start = e.clientY + scrollY, nav = document.querySelector('.nav').getBoundingClientRect(), edge = innerHeight - (nav.top > 0 ? nav.height : 0) - 128;
  let y = e.clientY, to = from, frame = 0;
  dragging = true; handle.setPointerCapture(e.pointerId); el.classList.add('dragging'); box.classList.add('ch-sorting');

  const loop = () => {
    if (!dragging || !el.isConnected) return; // the page has been built again in the meantime
    const speed = y < 136 ? (y - 136) / 7 : y > edge ? (y - edge) / 7 : 0; // keep scrolling at the edges, the closer the faster
    if (speed) scrollBy(0, Math.sign(speed) * Math.min(24, Math.ceil(Math.abs(speed))));
    const way = Math.max(spots[0].top - own.top - 12, Math.min(y + scrollY - start, spots[last].top + spots[last].height - own.top - own.height + 12));
    el.style.translate = `0 ${way}px`;
    const top = own.top + way, bottom = top + own.height;
    let target = from;
    while (target < last && bottom > spots[target + 1].top + spots[target + 1].height / 2) target++;
    while (target > 0 && target <= from && top < spots[target - 1].top + spots[target - 1].height / 2) target--;
    if (target !== to) {
      for (let j = Math.min(from, to, target); j <= Math.max(from, to, target); j++) { // only touch the rows that step aside or come back
        const shift = j === from ? 0 : j > from && j <= target ? -1 : j < from && j >= target ? 1 : 0;
        if (j !== from) rows[j].style.translate = shift ? `0 ${shift * step}px` : '';
        rows[j].rank.textContent = num(j === from ? target + 1 : j + 1 + shift);
      }
      to = target;
    }
    frame = requestAnimationFrame(loop);
  };
  const moved = (ev) => { y = ev.clientY; };
  const key = (ev) => { if (ev.key === 'Escape') { ev.preventDefault(); done(); } };
  const done = (ev) => {
    if (!dragging) return;
    dragging = false; cancelAnimationFrame(frame); removeEventListener('keydown', key, true); handle.removeEventListener('pointermove', moved);
    for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) handle.removeEventListener(n, done);
    if (ev?.type === 'pointerup' && to !== from) move(name, to); else animated(update);
    el.classList.remove('dragging'); box.classList.remove('ch-sorting');
  };
  handle.addEventListener('pointermove', moved); addEventListener('keydown', key, true);
  for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) handle.addEventListener(n, done);
  loop();
}

// --- Rows -----------------------------------------------------------------------
const liveSign = () => h('span', { class: 'ch-live' }, icon('sensors'), t('channels.info.live'));
/** The streak next to the points. At risk it says until when. Screen readers get it from the badge on the avatar. */
function streakSign(streak) {
  const { count, expires_at: end } = streak, danger = inDanger(streak);
  const text = !danger ? t('channels.info.streak', { count }) : end ? t('channels.info.streakUntil', { count, until: dateTime(end * 1000) }) : t('channels.info.streakDanger', { count });
  return h('span', { class: `ch-streak ${danger ? 'danger' : ''}`, title: streakText(streak), 'aria-hidden': 'true' }, icon('local_fire_department', { filled: !danger }), text);
}
function balance(name, s, entry) {
  if (entry && !entry.enabled) return t('channels.info.off');
  if (s?.ready) return points(s.points);
  if (entry && !s && !S.saved.streamers.some((x) => x.username === name)) return t('channels.info.unsaved');
  return S.state.status === 'loading' ? t('channels.info.loading') : t('channels.info.unknown');
}
/** State of a channel as a small line: live, points, streak, own settings. */
function showInfo(box, name, entry, error) {
  const s = live.get(name), awake = !resting(), own = entry ? ownCount(entry) : 0, streak = s?.streak?.count ? s.streak : null, text = balance(name, s, entry);
  patch(box, [error, awake && s?.watching, awake && s?.online, text, streak, own], () => [
    error && h('span', { class: 'ch-error' }, icon('error', { filled: true }), error),
    awake && s?.watching ? h('span', { class: 'ch-watching' }, icon('visibility', { filled: true }), t('channels.info.watching')) : awake && s?.online && liveSign(),
    h('span', {}, text), streak && streakSign(streak),
    own > 0 && h('span', { class: 'ch-own' }, h('span', { class: 'ch-long' }, t('channels.info.own', { count: own })), h('span', { class: 'ch-short' }, t('channels.info.ownShort', { count: own })))]);
}
const showFace = (face, s) => face.set({ image: s?.avatar ?? null, streak: s?.streak ?? null });

function buildFavorite(name) {
  const rank = h('span', { class: 'ch-rank' }), face = avatar(name), info = h('span', { class: 'ch-info' });
  const keys = { ArrowUp: () => place(name) - 1, ArrowDown: () => place(name) + 1, Home: () => 0, End: () => S.draft.streamers.length - 1 };
  const handle = h('button', { type: 'button', class: 'ch-handle', title: t('channels.favorite.handle'), 'aria-describedby': 'handle-hint', onpointerdown: (e) => drag(e, name),
    onkeydown: (e) => { const to = !dragging && keys[e.key]?.(); if (Number.isInteger(to)) { e.preventDefault(); move(name, to, true); } } }, icon('drag_indicator'), rank);
  const enabled = toggle(true, (v) => { S.draft.streamers[place(name)].enabled = v; delete S.errors.streamers; changed(); }, { 'aria-label': t('channels.favorite.watch', { name }) });
  const more = iconButton('more_vert', t('channels.favorite.more', { name }), { class: 'ch-more', 'aria-haspopup': 'menu', onclick: () => {
    const i = place(name), total = S.draft.streamers.length;
    menu(more, [{ text: t('channels.customize'), icon: 'tune', onclick: () => customize(name) }, null,
      i > 0 && { text: t('channels.favorite.toTop'), icon: 'vertical_align_top', onclick: () => move(name, 0) }, i > 0 && { text: t('channels.favorite.up'), icon: 'arrow_upward', onclick: () => move(name, i - 1) },
      i < total - 1 && { text: t('channels.favorite.down'), icon: 'arrow_downward', onclick: () => move(name, i + 1) }, i < total - 1 && { text: t('channels.favorite.toBottom'), icon: 'vertical_align_bottom', onclick: () => move(name, total - 1) }, total > 1 && null,
      { text: t('common.action.remove'), icon: 'delete', danger: true, onclick: () => removeFavorite(name) }].filter((e) => e !== false));
  } });
  const el = row(h('button', { type: 'button', class: 'ch-name', title: t('channels.customize'), 'aria-label': t('channels.favorite.customize', { name }), onclick: () => customize(name) }, name), info,
    { leading: [handle, face], trailing: [h('span', { class: 'ch-tune' }, icon('tune')), enabled, more], class: 'ch-favorite', role: 'listitem' });
  return Object.assign(el, { rank, face, info, handle, enabled: enabled.firstChild });
}
function showFavorite(el, name, i) {
  const entry = S.draft.streamers[i], s = live.get(name), rank = num(i + 1);
  const error = S.errors[`streamers.${i}.username`] ?? (Object.keys(S.errors).some((p) => p.startsWith(`streamers.${i}.overrides`)) ? t('channels.info.check') : '');
  if (el.rank.textContent !== rank) el.rank.textContent = rank;
  el.handle.setAttribute('aria-label', t('channels.favorite.move', { name, place: i + 1, total: S.draft.streamers.length }));
  showFace(el.face, s); showInfo(el.info, name, entry, error);
  el.enabled.checked = entry.enabled;
  el.classList.toggle('off', !entry.enabled); el.classList.toggle('all-default', !ownCount(entry)); el.classList.toggle('watching', entry.enabled && Boolean(s?.watching) && !resting());
}
function buildFollowed(name) {
  const face = avatar(name), info = h('span', { class: 'ch-info' });
  const el = row(name, info, { leading: face, trailing: [iconButton('star', t('channels.followed.favorite', { name }), { kind: 'tonal', onclick: () => makeFavorite(name) }), iconButton('block', t('channels.followed.ignore', { name }), { onclick: () => ignore(name) })], class: 'ch-followed', role: 'listitem' });
  return Object.assign(el, { face, info });
}
function showFollowed(el, name) { showFace(el.face, live.get(name)); showInfo(el.info, name); }

// --- Update: runs with every change and every new state of the server -------------
/** Why the list of followed channels is empty */
function whyEmpty(followed) {
  if (!S.saved.followers) return t('channels.followed.unsaved');
  if (followed.length) return search ? t(liveOnly ? 'channels.followed.noLiveMatch' : 'channels.followed.noMatch', { search }) : t('channels.followed.noneLive');
  return t(live.size && S.state.status !== 'loading' ? 'channels.followed.allListed' : 'channels.followed.notLoaded');
}
function update() {
  if (!parts || dragging) return;
  const d = S.draft, state = S.state, ready = loadedCount();
  live = new Map((state.streamers ?? []).map((s, i) => [s.name, { ...s, ready: i < ready }]));

  reconcile(parts.favorites, d.streamers.map((s) => s.username), buildFavorite, showFavorite);
  // Favorites removed just now only count as followed again after saving, nobody knows before that
  const listed = new Set([...d.streamers, ...S.saved.streamers].map((s) => s.username)), hidden = new Set([...d.blacklist, ...S.saved.blacklist]);
  const followed = d.followers ? [...live.keys()].filter((n) => !listed.has(n) && !hidden.has(n)) : [];
  const online = followed.filter((n) => live.get(n).online), matches = (liveOnly ? online : followed).filter((n) => n.includes(search));
  const idle = Boolean(S.errors.streamers) || (!d.followers && !d.streamers.some((s) => s.enabled)), order = !d.priority.includes('ORDER') ? 'missing' : pointsFirst() ? 'points' : '';

  patch(parts.notices, [idle, order], () => [
    idle && notice(t('channels.favorites.idle'), { tone: 'error' }),
    order && notice(t(order === 'missing' ? 'channels.favorites.orderMissing' : 'channels.favorites.orderPoints'), { tone: 'warning', action: button(t('channels.favorites.showRules'), { kind: 'text', href: '#rules/priority' }) })]);
  patch(parts.after, [d.streamers.length > 0, d.followers, followed.length], () => (!d.streamers.length ? empty('star', t('channels.favorites.empty.title'), t('channels.favorites.empty.text'))
    : h('p', {}, icon(d.followers ? 'arrow_downward' : 'block'), d.followers ? t('channels.favorites.after', { count: followed.length }) : t('channels.favorites.afterNone'))));

  parts.overview.hidden = !d.followers;
  parts.filter.hidden = followed.length < 2;
  parts.liveChip.lastChild.textContent = t('channels.followed.live', { count: online.length }); parts.liveChip.setAttribute('aria-pressed', String(liveOnly));
  reconcile(parts.followed, matches.slice(0, limit), buildFollowed, showFollowed);
  const why = matches.length ? '' : whyEmpty(followed);
  patch(parts.rest, [Math.max(0, matches.length - limit), why], () => (
    matches.length > limit ? button(t('channels.followed.more', { count: Math.min(STEP, matches.length - limit) }), { icon: 'expand_more', onclick: () => { limit += STEP; update(); } }) : why && h('p', { class: 'quiet' }, why)));

  reconcile(parts.ignored, d.blacklist, (n) => chip(n, { onremove: () => unignore(n), role: 'listitem' }));
  parts.ignored.hidden = !d.blacklist.length;
  const [path, error] = Object.entries(S.errors).find(([p]) => p.startsWith('blacklist')) ?? [];
  patch(parts.ignoredNote, [d.blacklist.length > 0, path, error], () => (error ? h('p', { class: 'error-text' }, t('channels.ignored.error', { name: d.blacklist[path.split('.')[1]] ?? '', error })) : !d.blacklist.length && h('p', { class: 'quiet' }, t('channels.ignored.empty'))));
}
on('draft', () => { if (parts?.favorites.isConnected) update(); });
on('saved', () => { stay = S.page === 'channels'; });

// --- Add channels -----------------------------------------------------------------
/** Channel name from a name, an @name or a Twitch link */
const cleanName = (text) => text.trim().toLowerCase().replace(/^(https?:\/\/)?((www|m|go)\.)?twitch\.tv\/((popout|moderator|u)\/)?/, '').replace(/^@/, '').split(/[/?#]/)[0];
const words = (text) => text.split(/[\s,;]+/).filter(Boolean);
/** Input for one or many channels with suggestions. taken: [[test, text(names)], …] for names that are in a list already, add(names) enters the new ones,
 *  done(names) says so, action(count) is the text of the button, after(names) may add a button to the message. */
function addForm({ id, label, symbol, action, taken, add, done, after }) {
  let matches = [], active = -1;
  const feedback = h('div', { class: 'ch-feedback', role: 'status' }), box = h('div', { class: 'ch-suggestions', id: `${id}-list`, role: 'listbox', 'aria-label': t('channels.add.suggestions'), hidden: true });
  const mark = (i) => { active = i; [...box.children].forEach((o, j) => o.setAttribute('aria-selected', String(j === i))); input.setAttribute('aria-activedescendant', i >= 0 ? `${id}-${i}` : ''); };
  const close = () => { box.hidden = true; input.setAttribute('aria-expanded', 'false'); mark(-1); };
  const suggest = () => {
    const word = /[\s,;]$/.test(input.value) ? '' : cleanName(words(input.value).at(-1) ?? '');
    matches = word ? [...live.keys()].filter((n) => n.includes(word) && !isFavorite(n) && !isIgnored(n)).sort((a, b) => b.startsWith(word) - a.startsWith(word) || a.localeCompare(b)).slice(0, 5) : [];
    if (!matches.length) return close();
    box.replaceChildren(...matches.map((n, j) => h('div', { id: `${id}-${j}`, role: 'option', 'aria-selected': 'false', onclick: () => choose(n) }, avatar(n, { image: live.get(n).avatar }), h('span', { class: 'ch-option' }, n), live.get(n).online && liveSign())));
    box.hidden = false; input.setAttribute('aria-expanded', 'true'); mark(-1);
  };
  const choose = (n) => {
    const before = words(input.value).slice(0, -1);
    input.value = [...before, n].join(' '); close();
    if (before.length) { input.value += ' '; input.focus(); } else send();
  };
  const send = () => {
    const names = [...new Set(words(input.value).map((w) => cleanName(w) || w))], fresh = [], invalid = [], known = taken.map(() => []);
    for (const n of names) { const i = taken.findIndex(([test]) => test(n)); if (!VALID.test(n)) invalid.push(n); else if (i >= 0) known[i].push(n); else fresh.push(n); }
    close(); if (!names.length) return input.focus();
    if (fresh.length) animated(() => add(fresh));
    input.value = invalid.join(' '); relabel(); // what is wrong stays there to be corrected
    feedback.replaceChildren(...[fresh.length && h('p', { class: 'good' }, icon('check'), h('span', {}, done(fresh)), after?.(fresh)),
      ...taken.map(([, text], i) => known[i].length > 0 && h('p', {}, icon('info'), text(nameList(known[i])))), invalid.length > 0 && h('p', { class: 'bad' }, icon('error'), t('channels.add.invalid', { names: nameList(invalid) }))].filter(Boolean));
    if (matchMedia('(pointer: fine)').matches) input.focus();
  };
  const input = h('input', { id, type: 'text', role: 'combobox', placeholder: t('channels.add.placeholder'), 'aria-label': label, 'aria-autocomplete': 'list', 'aria-expanded': 'false', 'aria-controls': `${id}-list`, spellcheck: false, autocapitalize: 'off', autocomplete: 'off', enterKeyHint: 'done',
    oninput: () => { feedback.replaceChildren(); relabel(); suggest(); }, onblur: () => setTimeout(close, 100),
    onkeydown: (e) => {
      const by = { ArrowDown: 1, ArrowUp: -1 }[e.key];
      if (box.hidden) return;
      if (by) { e.preventDefault(); mark((active + by + matches.length + (active < 0 && by < 0 ? 1 : 0)) % matches.length); } else if (e.key === 'Enter' && active >= 0) { e.preventDefault(); choose(matches[active]); } else if (e.key === 'Escape') { e.preventDefault(); close(); }
    },
    onpaste: (e) => { // the input would swallow line breaks
      const text = e.clipboardData.getData('text').trim();
      if (/\s/.test(text)) { e.preventDefault(); input.setRangeText(text.replace(/\s+/g, ' '), input.selectionStart, input.selectionEnd, 'end'); input.dispatchEvent(new Event('input')); }
    } });
  const submit = button(action(1), { kind: 'tonal', icon: symbol, type: 'submit' });
  const relabel = () => { submit.lastChild.textContent = action(new Set(words(input.value).map(cleanName)).size); };
  box.addEventListener('pointerdown', (e) => e.preventDefault()); // otherwise the input loses the focus before the click
  return h('form', { class: 'ch-add', onsubmit: (e) => { e.preventDefault(); send(); } }, h('div', { class: 'field' }, input, submit), box, feedback);
}

// --- Customize a channel --------------------------------------------------------------
/** Removes what is empty, so that "back to default" does not count as a change. */
function tidy(s) {
  const { bet, ...rest } = s.overrides, filled = (o) => Object.fromEntries(Object.entries(o ?? {}).filter(([, v]) => v !== undefined)), own = filled(bet);
  s.overrides = { ...filled(rest), ...(Object.keys(own).length ? { bet: own } : {}) };
}
/** Sheet with the own settings of a channel. Empty always means "like the default". */
function customize(name) {
  const i = place(name), entry = S.draft.streamers[i], base = `streamers.${i}.overrides`, def = S.draft.defaults;
  if (!entry) {
    clearAddress();
    if (VALID.test(name)) toast(t('channels.favorite.unknown', { name }), { text: t('channels.favorite.add'), onclick: () => { if (!isFavorite(name)) { S.draft.blacklist = S.draft.blacklist.filter((n) => n !== name); edit((l) => l.push(newFavorite(name))); } customize(name); } });
    return;
  }
  let rows = [], before = null, filterRow, filterRows = [];
  const summary = h('p'), actions = h('div', { class: 'ch-sheet-actions' }), content = h('div', { class: 'stack' });
  const bets = () => entry.overrides.make_predictions ?? def.make_predictions;
  const ownMark = (text) => h('span', { class: 'ch-own-mark' }, icon('tune'), text);
  const setting = (sub, f, value, when) => {
    const path = `${base}${sub}`, el = field(path, { ...f, when, hint: [f.hint, ownMark(t(f.type === 'number' ? 'channels.custom.ownNumber' : 'channels.custom.own'))] },
      { inherit: { value }, onchange: () => { if (f.key === 'delay_mode') delete S.errors[`${path}.delay`]; tidy(entry); } });
    rows.push([el, () => get(S.draft, `${path}.${f.key}`) !== undefined]);
    return el;
  };
  const buildFilterRows = () => {
    filterRows.forEach((el) => el.remove());
    filterRows = entry.overrides.bet?.filter?.enabled ? filterFields().map((f) => field(`${base}.bet.filter`, { ...f, when: bets })) : [];
    filterRow.after(...filterRows);
  };
  const buildFilter = () => {
    const f = def.bet.filter, own = entry.overrides.bet?.filter;
    const choice = segmented(t('channels.custom.filter.label'), [['', t(f.enabled ? 'common.field.defaultOn' : 'common.field.defaultOff')], ['on', t('channels.custom.filter.own')], ['off', t('common.field.off')]], own ? (own.enabled ? 'on' : 'off') : '', (v) => {
      put(entry.overrides, 'bet.filter', v === '' ? undefined : { ...clone(entry.overrides.bet?.filter ?? f), enabled: v === 'on' });
      dropErrors(`${base}.bet.filter`); tidy(entry); buildFilterRows(); changed();
    });
    const hint = f.enabled ? t('channels.custom.filter.hintDefault', { measure: measureName(f.by), condition: conditionName(f.where), value: num(f.value) }) : t('channels.custom.filter.hint');
    filterRow = row(t('channels.custom.filter.label'), [hint, ownMark(t('channels.custom.own'))], { trailing: choice, class: 'setting at-wrap' });
    rows.push([filterRow, () => Boolean(entry.overrides.bet?.filter)]);
    return filterRow;
  };
  const build = () => {
    rows = []; filterRows = [];
    const switches = switchFields(), betSwitch = switches.find((f) => f.key === 'make_predictions');
    const shown = (f) => () => Boolean(S.errors[`${base}.bet.${f.key}`]) || (bets() && (!f.only || f.only({ ...def.bet, ...entry.overrides.bet })));
    content.replaceChildren(
      section(t('channels.custom.collect'), null, list(switches.filter((f) => f !== betSwitch).map((f) => setting('', f, def[f.key])))),
      section(t('channels.custom.chat'), null, list([setting('', chatField(), def.chat)])),
      section(t('channels.custom.bets'), null, list([setting('', { ...betSwitch, hint: t('channels.custom.betHint') }, def.make_predictions), ...betFields().map((f) => setting('.bet', f, def.bet[f.key], shown(f))), buildFilter()])));
    buildFilterRows();
  };
  const sync = () => {
    const count = ownCount(entry), link = (href, text) => h('a', { href, onclick: () => win.box.close() }, text);
    for (const [el, own] of rows) el.classList.toggle('own', own());
    filterRow.hidden = !bets();
    patch(summary, count, () => [h('b', {}, count ? t('channels.info.own', { count }) : t('channels.custom.allDefault')), h('span', {}, rich('channels.custom.where', { rules: link('#rules/collect', t('common.nav.rules.title')), bets: link('#bets/strategy', t('common.nav.bets.title')) }))]);
    patch(actions, count ? 'reset' : before ? 'undo' : '', () => (count ? button(t('channels.custom.reset'), { icon: 'restart_alt', onclick: () => { before = clone(entry.overrides); set({}); } })
      : before && button(t('channels.undo'), { icon: 'undo', kind: 'text', onclick: () => { const old = before; before = null; set(old); } })));
  };
  const set = (overrides) => { entry.overrides = overrides; dropErrors(base); build(); changed(); actions.querySelector('button')?.focus(); };

  build();
  const off = on('draft', sync), s = live.get(name), at = { place: i + 1, total: S.draft.streamers.length };
  const win = sheet(name, () => [h('div', { class: 'ch-sheet-head' }, avatar(name, { image: s?.avatar, streak: s?.streak, size: 'l' }),
    h('div', {}, h('p', { class: 'quiet' }, s?.ready ? t('channels.custom.placePoints', { ...at, points: points(s.points) }) : t('channels.custom.place', at)), s?.streak?.count > 0 && h('p', { class: 'ch-info' }, streakSign(s.streak)), summary, actions)), content],
  { class: 'ch-sheet', onclose: () => { off(); clearAddress(); } });
  sync();
}
/** Takes the channel name out of the address again, so that the sheet stays closed when the page is built next time. */
function clearAddress() {
  if (S.page !== 'channels' || !S.rest || !location.hash.startsWith('#channels')) return;
  S.rest = ''; history.replaceState(null, '', `#channels/${S.part}`);
}

// --- Page -------------------------------------------------------------------------
export default {
  icon: 'live_tv',
  build({ part, rest }) {
    const d = S.draft, current = PARTS.includes(part) ? part : 'favorites', box = (cls, props) => h('div', { class: cls, ...props });
    const first = pointsFirst() ? [] : d.priority.slice(0, Math.max(0, d.priority.indexOf('ORDER'))).map((p) => priority(p).name);
    dragging = false;
    parts = {
      favorites: list([], { role: 'list', 'aria-label': t('channels.favorites.title') }), after: box('ch-after'), notices: box('ch-notices'), announcer: box('sr-only', { role: 'status' }),
      followed: list([], { role: 'list', 'aria-label': t('channels.followed.title') }), rest: box('ch-rest'), overview: box('ch-overview'), filter: box('ch-filter'),
      ignored: box('chips', { role: 'list', 'aria-label': t('channels.ignored.title') }), ignoredNote: box('ch-ignored-note'),
      liveChip: chip(t('channels.info.live'), { on: liveOnly, onclick: () => { liveOnly = !liveOnly; limit = FIRST; update(); } }),
    };
    parts.filter.append(searchField(t('channels.followed.search'), search, (v) => { search = v.trim().toLowerCase(); limit = FIRST; update(); }), parts.liveChip);
    parts.overview.append(parts.filter, parts.followed, parts.rest);

    const root = h('div', { class: 'ch-page', dataset: { part: current } },
      segmented(t('channels.part.label'), PARTS.map((p) => [p, t(`channels.part.${p}`)]), current, (v) => { root.dataset.part = v; S.part = v; S.rest = ''; history.replaceState(null, '', `#channels/${v}`); scrollTo(0, 0); }, { class: 'fill ch-parts' }),
      section(t('channels.favorites.title'), first.length ? rich('channels.favorites.textRules', { rules: h('a', { href: '#rules/priority' }, listOf(first)) }) : t('channels.favorites.text'), [
        addForm({ id: 'add-favorite', symbol: 'add', label: t('channels.add.favorite.label'), action: (count) => (count > 1 ? t('channels.add.favorite.actionMany', { count }) : t('channels.add.favorite.action')),
          taken: [[isFavorite, (names) => t('channels.add.favorite.isFavorite', { names })], [isIgnored, (names) => t('channels.add.favorite.isIgnored', { names })]],
          add: (names) => edit((l) => l.push(...names.map(newFavorite))),
          done: (names) => t('channels.add.favorite.done', { count: names.length, names: nameList(names), place: S.draft.streamers.length }),
          after: (names) => names.length === 1 && button(t('channels.customize'), { kind: 'text', onclick: () => customize(names[0]) }) }),
        parts.notices, parts.favorites, parts.after, h('p', { id: 'handle-hint', hidden: true }, t('channels.favorite.handleHint')), parts.announcer], { class: 'part-favorites' }),
      section(t('channels.followed.title'), t('channels.followed.text'), [
        list([field('', { key: 'followers', label: t('channels.followed.load.label'), hint: t('channels.followed.load.hint'), type: 'bool' }, { onchange: () => delete S.errors.streamers }),
          field('', { key: 'followers_order', label: t('channels.followed.order.label'), hint: t('channels.followed.order.hint'), type: 'select', options: [['ASC', t('channels.followed.order.oldest')], ['DESC', t('channels.followed.order.newest')]], when: () => S.draft.followers })]),
        parts.overview], { class: 'part-followed' }),
      section(t('channels.ignored.title'), t('channels.ignored.text'), [
        addForm({ id: 'add-ignored', symbol: 'block', label: t('channels.add.ignore.label'), action: (count) => (count > 1 ? t('channels.add.ignore.actionMany', { count }) : t('channels.add.ignore.action')),
          taken: [[isIgnored, (names) => t('channels.add.ignore.isIgnored', { names })], [isFavorite, (names) => t('channels.add.ignore.isFavorite', { names })]],
          add: (names) => { S.draft.blacklist.push(...names); changed(); }, done: (names) => t('channels.add.ignore.done', { count: names.length, names: nameList(names) }) }),
        parts.ignored, parts.ignoredNote, notice(t('channels.ignored.advice'))], { class: 'part-ignored' }));
    update();

    // After an error while saving open the right sheet, otherwise the channel from the address
    const wrong = S.errors !== reported && Object.keys(S.errors).map((p) => p.match(/^streamers\.(\d+)\.overrides/)?.[1]).find(Boolean), jump = part && !stay;
    reported = S.errors; stay = false;
    setTimeout(() => { // only when the page is there
      if (!root.isConnected) return;
      const channel = wrong ? S.draft.streamers[wrong]?.username : rest;
      if (channel) parts.favorites.rows.get(channel)?.scrollIntoView({ block: 'center' }); else if (jump && !root.firstChild.offsetParent) root.querySelector(`.part-${current}`).scrollIntoView({ block: 'nearest' });
      if (channel) customize(channel);
    });
    return root;
  },
  update,
};
