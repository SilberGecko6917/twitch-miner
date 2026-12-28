// System: health check, appearance with Material You, account, backup, log files, statistics, credits.
import { h, svg, api, get, put, clone, same, patch, download } from '../dom.js';
import { t, num, duration, ago, dateTime, dayKey, LANGUAGES } from '../i18n.js';
import { S, emit, changed, save, refresh, now, healthProblems } from '../store.js';
import { field, track } from '../fields.js';
import { SWITCHES, options, colorName, eventGroups, eventName, levelName } from '../labels.js';
import { icon, button, segmented, toggle, section, list, row, notice, tag, empty, ask, formDialog, passwordField, sheet, toast } from '../ui.js';
import { shapePath, iconShape } from '../shapes.js';
import { logo } from '../logo.js';
import { listDetail } from '../navigation.js';
import { applyColors, scheme, colorsFromImage } from '../color.js';
import { pref } from '../prefs.js';
import { updateState } from '../update.js';
import { credits } from '../credits.js';

// --- Health check -----------------------------------------------------------------
const CHECK_ICONS = { miner: 'play_arrow', login: 'key', connection: 'sensors', twitch: 'live_tv', watching: 'visibility', points: 'toll', drops: 'redeem', alerts: 'notifications', storage: 'save', tasks: 'sync' };
const TONES = { ok: 'good', warning: 'warning', error: 'error', idle: 'quiet' };
let checks, healthFlags;
function health() {
  checks = h('div', { class: 'stack' }); showHealth();
  return section(t('system.health.title'), t('system.health.text'), checks);
}
function showHealth() {
  const report = S.state.health, problems = healthProblems().length;
  if (healthFlags?.isConnected) patch(healthFlags, problems, () => (problems ? tag(num(problems), 'error') : []));
  if (!checks?.isConnected && checks?.childNodes.length) return;
  patch(checks, [report?.checks, report?.checked && ago(report.checked, now()), S.state.status], () => {
    if (!report) return empty('hourglass_top', t('system.health.waiting.title'), t(`system.health.waiting.${S.state.status === 'paused' ? 'paused' : 'text'}`));
    return [
      notice(problems ? t('system.health.problems', { count: problems }) : t('system.health.good'), { tone: problems ? 'error' : 'good' }),
      list(report.checks.map((c) => row(t(`system.health.check.${c.key}`), c.since ? `${c.text} ${t('system.health.since', { ago: ago(c.since, now()) })}` : c.text, { leading: icon(CHECK_ICONS[c.key] ?? 'info'), trailing: tag(t(`system.health.state.${c.state}`), TONES[c.state]) }))),
      report.checked && h('p', { class: 'quiet' }, t('system.health.checked', { ago: ago(report.checked, now()) })),
    ];
  });
}

// --- Appearance: Material You ----------------------------------------------------
/** [name in system.paletteColor, color, shape] */
const PALETTE = [
  ['violet', '#9146ff', 'cookie9'], ['indigo', '#4a5cf0', 'clover4'], ['blue', '#1587e0', 'cookie6'], ['teal', '#00a3a6', 'sunny'], ['green', '#1f9d57', 'cookie4'],
  ['lime', '#86b817', 'cookie12'], ['yellow', '#eab308', 'flower'], ['orange', '#f2701d', 'cookie7'], ['red', '#e23b3b', 'clover8'], ['pink', '#e6428f', 'cookie9'],
];
const VARIANTS = ['expressive', 'vibrant', 'tonal'];
const NO_COLOR = '#4285f4'; // Google's substitute for images without a strong color
const logoColors = new Map(); // image → suggestions, so that they are not worked out again every time
let count = 0;

function choose(change) {
  Object.assign(S.draft.appearance, change);
  for (const k of Object.keys(change)) delete S.errors[`appearance.${k}`];
  applyColors(S.draft.appearance); changed();
}
/** A color to choose: the color itself on top, below it the secondary and tertiary color that come from it. */
function swatch(name, hex, shape) {
  const id = `swatch${++count}`, piece = (cls, x, y, width) => svg('rect', { class: cls, x, y, width, height: 50 });
  const el = h('button', { type: 'button', role: 'radio', class: 'sys-swatch', title: name, 'aria-label': name, onclick: () => choose({ color: hex }) },
    svg('svg', { viewBox: '0 0 100 100', 'aria-hidden': 'true' }, svg('clipPath', { id }, svg('path', { d: shapePath(shape) })), svg('g', { 'clip-path': `url(#${id})` }, piece('c1', 0, 0, 100), piece('c2', 0, 50, 50), piece('c3', 50, 50, 50))), h('span', { class: 'sys-check' }, icon('check')));
  el.hex = hex; el.style.setProperty('--c1', hex);
  el.paint = (variant) => { const colors = scheme({ color: hex, variant }, true); el.style.setProperty('--c2', colors['--md-secondary']); el.style.setProperty('--c3', colors['--md-tertiary']); };
  return el;
}
function colorPicker() {
  const look = () => S.draft.appearance, input = h('input', { type: 'color', 'aria-label': t('system.palette.pickOwn') }), own = h('label', { class: 'sys-swatch own', title: t('system.palette.own') }, svg('svg', { viewBox: '0 0 100 100', 'aria-hidden': 'true' }, svg('path', { d: shapePath('circle') })), icon('colorize'), input);
  let frame;
  input.addEventListener('input', () => { cancelAnimationFrame(frame); frame = requestAnimationFrame(() => choose({ color: input.value })); });
  const swatches = (name, content) => h('div', { class: 'sys-swatches', role: 'radiogroup', 'aria-label': name, onkeydown: (e) => {
    const by = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key], all = [...e.currentTarget.querySelectorAll('[role=radio]')], i = all.indexOf(document.activeElement);
    if (by && i >= 0) { e.preventDefault(); const next = all[(i + by + all.length) % all.length]; next.focus(); next.click(); }
  } }, content);
  const fixed = swatches(t('system.palette.title'), [...PALETTE.map(([name, hex, shape]) => swatch(t(`system.paletteColor.${name}`), hex, shape)), own]), suggestions = swatches(t('system.logo.colors')), fromLogo = h('div', { class: 'sys-from-logo', hidden: true }, h('p', { class: 'quiet' }, t('system.logo.fromLogo')), suggestions);
  const hint = h('p', { class: 'quiet' }), style = segmented(t('system.variant.title'), VARIANTS.map((k) => [k, t(`system.variant.${k}.name`)]), look().variant, (variant) => choose({ variant }), { class: 'fill' });
  const sample = (name, i, shape, cls) => h('div', { class: `sys-sample ${cls}` }, iconShape(shape, icon(i, { filled: true })), h('span', {}, name));
  const el = h('div', { class: 'sys-colors' },
    h('div', { class: 'sys-samples' }, sample(t('system.palette.primary'), 'palette', 'cookie9', 'is-primary'), sample(t('system.palette.secondary'), 'star', 'clover4', 'is-secondary'), sample(t('system.palette.tertiary'), 'favorite', 'sunny', 'is-tertiary')),
    h('div', { class: 'sys-choices' }, fixed, fromLogo, h('div', { class: 'sys-variant' }, style, hint)));
  let painted;
  const show = (fresh) => {
    const { color, variant } = look(), all = [...el.querySelectorAll('.sys-swatch[role=radio]')], chosen = all.filter((s) => s.hex === color);
    for (const s of all) { s.setAttribute('aria-checked', String(s.hex === color)); s.tabIndex = s.hex === color || (s === s.parentElement.querySelector('[role=radio]') && !chosen.some((x) => x.parentElement === s.parentElement)) ? 0 : -1; }
    own.classList.toggle('on', !chosen.length); input.value = color; style.set(variant); hint.textContent = VARIANTS.includes(variant) ? t(`system.variant.${variant}.hint`) : '';
    if (fresh || painted !== variant) { painted = variant; for (const s of all) s.paint(variant); }
  };
  track(el, async () => { // new logo: work out the suggestions again
    const image = look().logo; show();
    if (suggestions.dataset.image === image) return;
    suggestions.dataset.image = image;
    if (!image) { fromLogo.hidden = true; return; } // our own logo takes the color of the panel, not the other way round
    if (!logoColors.has(image)) logoColors.set(image, await colorsFromImage(image).catch(() => []));
    if (suggestions.dataset.image !== image) return;
    const colors = logoColors.get(image).filter((c) => c !== NO_COLOR);
    suggestions.replaceChildren(...colors.map((hex, i) => swatch(t('system.logo.color', { number: i + 1 }), hex, ['cookie7', 'flower', 'clover8', 'cookie12'][i]))); fromLogo.hidden = !colors.length; show(true);
  });
  return el;
}

/** Makes an image smaller and stores it as PNG. Everything that is not a picture is lost on the way, e.g. scripts in SVG files. */
async function readLogo(file) {
  const url = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = no; r.readAsDataURL(file); });
  const img = await new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = url; });
  const width = img.naturalWidth || 256, height = img.naturalHeight || 256;
  for (const size of [256, 192, 128, 64]) {
    const k = size / Math.max(width, height), canvas = h('canvas', { width: Math.max(1, Math.round(width * k)), height: Math.max(1, Math.round(height * k)) });
    canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
    const data = canvas.toDataURL('image/png');
    if (data.length <= 200000) return data;
  }
  throw new Error('too big');
}
/** The choice shows at once, like the colors, and is stored with "Save". */
function languageRow() {
  const pick = segmented(t('system.language.name'), ['auto', ...LANGUAGES].map((l) => [l, t(`system.language.${l}`)]), S.draft.appearance.language, (language) => { choose({ language }); emit('language'); });
  return row(t('system.language.name'), t('system.language.hint'), { class: 'at-wrap', dataset: { path: 'appearance.language' }, trailing: pick });
}
const filePicker = (accept, take) => { const el = h('input', { type: 'file', accept, hidden: true, onchange: async () => { const [file] = el.files; el.value = ''; if (file) await take(file); } }); return el; };
function appearance() {
  const picker = filePicker('image/png,image/jpeg,image/webp,image/gif,image/svg+xml', async (file) => {
    let image; try { image = await readLogo(file); } catch { return toast(t('system.logo.failed')); }
    choose({ logo: image });
    const [color] = logoColors.set(image, await colorsFromImage(image).catch(() => [])).get(image);
    if (color && color !== NO_COLOR) toast(t('system.logo.offer'), { text: t('system.logo.accept'), onclick: () => choose({ color }) });
  });
  const image = h('span', { class: 'sys-logo' }), remove = button(t('common.action.remove'), { kind: 'text', onclick: () => choose({ logo: '' }) }), problem = h('span', { class: 'error-text' });
  const theme = segmented(t('system.theme.name'), [['', t('system.theme.auto'), 'contrast'], ['light', t('system.theme.light'), 'light_mode'], ['dark', t('system.theme.dark'), 'dark_mode']], pref('theme'), (v) => { pref('theme', v); applyColors(S.draft.appearance); });
  return [
    section(t('system.palette.title'), t('system.palette.text'), colorPicker()),
    section(t('system.theme.title'), null, list(row(t('system.theme.name'), t('system.theme.hint'), { class: 'at-wrap sys-theme', trailing: theme }))),
    section(t('system.language.title'), null, list(languageRow())),
    section(t('system.name.title'), null, list([
      field('appearance', { key: 'name', label: t('system.name.label'), hint: t('system.name.hint') }),
      track(row(t('system.logo.label'), [t('system.logo.hint'), problem], { class: 'at-wrap', leading: image, trailing: [remove, button(t('system.logo.pick'), { icon: 'image', onclick: () => picker.click() })] }), () => {
        const look = S.draft.appearance; patch(image, [look.logo], () => logo({ image: look.logo, size: 48 }));
        remove.hidden = !look.logo; problem.textContent = S.errors['appearance.logo'] ?? '';
      }), picker]))];
}

// --- Account ---------------------------------------------------------------------
async function signInAgain() {
  if (!await ask(t('system.twitch.ask'), t('system.twitch.askText'), t('system.twitch.askYes'), { icon: 'key' })) return;
  try { await api('miner/relogin', 'POST', {}); toast(t('system.twitch.done')); setTimeout(refresh, 1500); } catch (e) { toast(e.message); }
}
const changePassword = () => formDialog(t('system.password.change'), t('system.password.hint'), [passwordField('current', t('system.password.current')), passwordField('next', t('system.password.next'), 'new-password'), passwordField('repeat', t('system.password.repeat'), 'new-password')], t('system.password.yes'), async (f) => {
  if (f.next.value !== f.repeat.value) throw new Error(t('system.password.different'));
  await api('password', 'POST', { current: f.current.value, new: f.next.value }); toast(t('system.password.done'));
});
/** Row with a switch that does not belong to a setting. The whole row can be clicked. */
const switchRow = (title, text, control, leading) => h('label', { class: 'row clickable' }, leading && h('span', { class: 'leading' }, icon(leading)), h('span', { class: 'content' }, h('span', { class: 'title' }, title), text && h('span', { class: 'text' }, text)), h('span', { class: 'trailing' }, control));
function account() {
  const access = h('div', { class: 'stack tight' });
  const protect = (on) => { const T = (key) => t(`system.access.${on ? 'on' : 'off'}.${key}`); return formDialog(T('ask'), T('text'), passwordField('current', t('system.access.password')), T('yes'), async (f) => {
    await api('protection', 'POST', { on, current: f.current.value }); S.protected = on; show(); toast(T('done'));
  }, { danger: !on }); };
  const show = () => patch(access, S.protected, () => {
    const control = toggle(S.protected, (on) => { control.firstChild.checked = S.protected; protect(on); }, { 'aria-label': t('system.access.require') });
    return [!S.protected && notice(t('system.access.open'), { tone: 'warning' }), list([
      switchRow(t('system.access.require'), t('system.access.requireHint'), control, 'lock'),
      row(t('system.password.change'), t('system.password.hint'), { leading: icon('key'), trailing: icon('chevron_right'), onclick: changePassword }),
      S.protected && row(t('system.access.signOut'), t('system.access.signOutHint'), { leading: icon('logout'), onclick: async () => { try { await api('logout', 'POST', {}); refresh(); } catch (e) { toast(e.message); } } })])];
  });
  show();
  const name = field('', { key: 'username', label: t('system.twitch.username'), hint: t('system.twitch.usernameHint'), placeholder: t('system.twitch.usernameExample') });
  if (!S.saved.username) setTimeout(() => name.querySelector('input').focus({ preventScroll: true }), 50); // first setup
  return [
    section(t('system.twitch.title'), null, list([
      name,
      row(t('system.twitch.signIn'), t('system.twitch.signInHint'), { leading: icon('restart_alt'), trailing: icon('chevron_right'), onclick: signInAgain })])),
    section(t('system.access.title'), null, access)];
}

// --- Backup -----------------------------------------------------------------------
/** What a file can bring along, each part can be left out. The names are system.part.<key>. */
const PARTS = {
  appearance: ['appearance'], username: ['username'], channels: ['streamers', 'blacklist', 'followers', 'followers_order'],
  rules: ['priority', 'claim_drops_startup', ...SWITCHES.map((k) => `defaults.${k}`), 'defaults.chat'], hunt: ['hunt'], bets: ['defaults.bet'],
  alerts: ['notifications'], other: ['logger', 'analytics', 'disable_ssl_cert_verification', 'disable_at_in_nickname'],
};
async function importFile(file) {
  if (file.size > 900000) throw new Error(t('system.import.tooBig'));
  const { settings, notes } = await api('settings/import', 'POST', { text: await file.text() });
  const different = Object.keys(PARTS).filter((k) => PARTS[k].some((p) => !same(get(settings, p), get(S.saved, p))));
  if (!different.length) return toast(t('system.import.same'));
  formDialog(t('system.import.ask'), t('system.import.text'), [
    list(different.map((k) => switchRow(t(`system.part.${k}`), k === 'username' && settings.username, toggle(k !== 'username' || !S.saved.username, () => {}, { name: `part-${k}` })))),
    notes.length > 0 && h('p', {}, t('system.import.notes', { list: notes.join(', ') }))], t('system.import.yes'), async (f) => {
    const chosen = different.filter((k) => f[`part-${k}`].checked);
    if (!chosen.length) throw new Error(t('system.import.nothing'));
    // Only the chosen parts are saved. Whatever else is being changed stays there unsaved.
    const paths = chosen.flatMap((k) => PARTS[k]), target = clone(S.saved);
    for (const p of paths) { put(target, p, clone(get(settings, p))); put(S.draft, p, clone(get(S.saved, p))); }
    if (await save(target)) return;
    for (const p of paths) put(S.draft, p, clone(get(settings, p))); // did not work: the choice then stands there as a change
    changed();
  });
}
function backup() {
  const picker = filePicker('.json,.py,application/json,text/x-python', (file) => importFile(file).catch((e) => toast(e.message)));
  const saveAs = (name, without = []) => {
    const data = clone(S.saved); for (const p of S.meta.secrets) put(data, p, '');
    for (const key of without) delete data[key];
    download(name, JSON.stringify(data, null, 2), 'application/json');
  };
  return [
    section(t('system.backup.title'), t('system.backup.text'), list([
      row(t('system.backup.all'), t('system.backup.allHint'), { class: 'at-wrap', leading: icon('backup'), trailing: button(t('system.backup.allAction'), { icon: 'download', onclick: () => saveAs(t('system.backup.allFile', { date: dayKey() })), 'aria-label': t('system.backup.allLabel') }) }),
      row(t('system.backup.share'), t('system.backup.shareHint'), { class: 'at-wrap', leading: icon('share'), trailing: button(t('system.backup.shareAction'), { icon: 'download', onclick: () => saveAs(t('system.backup.shareFile'), ['username', 'notifications']), 'aria-label': t('system.backup.shareLabel') }) })])),
    section(t('system.import.title'), null, list([
      row(t('system.import.file'), t('system.import.hint'), { class: 'at-wrap', leading: icon('upload'), trailing: button(t('system.import.pick'), { icon: 'upload', onclick: () => picker.click() }) }), picker]))];
}

// --- Log files ----------------------------------------------------------------------
const described = (group, key, more) => ({ key, label: t(`system.${group}.${key}.label`), hint: t(`system.${group}.${key}.hint`), type: 'bool', ...more });
const eventColors = () => sheet(t('system.eventColors.title'), () => [h('p', { class: 'quiet' }, t('system.eventColors.text')),
  eventGroups().map(([name, , , events]) => section(name, null, list(events.map((e) => field('logger.colors', { key: e, label: eventName(e), type: 'select', options: options(S.meta.colors, colorName) })), { class: 'sys-event-colors' })))]);
function logs() {
  const levels = { type: 'select', options: options(S.meta.levels, levelName) }, log = () => S.draft.logger, saving = () => log().save, own = h('span', {}), setting = (key, more) => field('logger', described('logs', key, more));
  return [
    section(t('system.logs.files'), null, list([setting('save'), setting('file_level', { ...levels, when: saving }), setting('auto_clear', { when: saving })])),
    section(t('system.logs.console'), null, list([
      setting('console_level', levels), setting('colored'),
      track(row(t('system.eventColors.title'), own, { trailing: icon('chevron_right'), onclick: eventColors }), (el) => {
        el.hidden = !log().colored; own.textContent = t('system.eventColors.own', { count: Object.values(log().colors).filter((c) => c !== 'RESET').length });
      })])),
    section(t('system.logs.style'), t('system.logs.styleText'), list([setting('less'), setting('emoji'), setting('console_username'), setting('time_zone', { type: 'text', list: 'time-zones' })])),
    h('datalist', { id: 'time-zones' }, (Intl.supportedValuesOf?.('timeZone') ?? []).map((zone) => h('option', { value: zone })))];
}

// --- Statistics, other, about ----------------------------------------------------------
let about, version;
function more() {
  about = list([], { class: 'sys-about' }); version = h('span', { class: 'sys-value' }); showAbout();
  const recording = () => S.draft.analytics.enabled, number = (key, max) => field('analytics', described('stats', key, { type: 'number', unit: t(`system.stats.${key}.unit`), min: 1, max, when: recording }));
  return [
    section(t('system.stats.title'), null, list([field('analytics', described('stats', 'enabled')), number('refresh', 1440), number('days_ago', 3650)])),
    section(t('system.other.title'), null, list([field('', described('other', 'disable_at_in_nickname')), field('', described('other', 'disable_ssl_cert_verification'))])),
    section(t('system.about.title'), null, about), credits()];
}
function showAbout() {
  const st = S.state, uptime = st.uptime_since && st.now ? duration(st.now - st.uptime_since) : null;
  patch(about, [S.meta.version, st.streamers?.length, uptime, st.started], () => [
    [t('system.about.version'), S.meta.version ?? t('system.about.unknown')], [t('system.about.channels'), num(st.streamers?.length ?? 0)], [t('system.about.uptime'), uptime ?? t('system.about.notRunning')],
    [t('system.about.update'), version],
    [t('system.about.started'), st.started ? dateTime(st.started * 1000, { dateStyle: 'medium', timeStyle: 'short' }) : t('system.about.unknown')],
  ].map(([name, value]) => row(name, null, { trailing: value === version ? version : h('span', { class: 'sys-value' }, value) })));
  updateState(version);
}

const AREAS = { health: ['verified', health], appearance: ['palette', appearance], account: ['person', account], backup: ['backup', backup], logs: ['receipt_long', logs], more: ['tune', more] };
export default {
  icon: 'settings',
  build: ({ part }) => listDetail('system', Object.keys(AREAS).map((key) => ({ key, title: t(`system.area.${key}.title`), text: t(`system.area.${key}.text`), icon: AREAS[key][0], update: key === 'health' ? (el) => { healthFlags = el.querySelector('.ld-flags'); } : undefined })), part, (key) => AREAS[key][1]()),
  update: () => { showHealth(); if (about?.isConnected) showAbout(); },
};
