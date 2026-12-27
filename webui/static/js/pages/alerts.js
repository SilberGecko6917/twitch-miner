// Alerts: six services and this browser. The list on the left; access, test and events of the chosen one on the right.
import { h, api, patch } from '../dom.js';
import { rich, t } from '../i18n.js';
import { S, changed } from '../store.js';
import { field, track } from '../fields.js';
import { eventName, services, USEFUL_EVENTS, eventGroups } from '../labels.js';
import { icon, button, chip, segmented, section, list, row, notice, tag, card, toggle } from '../ui.js';
import { iconShape } from '../shapes.js';
import { listDetail } from '../navigation.js';
import * as browser from '../browser-alerts.js';

const link = (href, text) => h('a', { href, target: '_blank', rel: 'noreferrer' }, text);
const code = (text) => h('code', {}, text);
const ICONS = { telegram: 'send', discord: 'chat', pushover: 'notifications', gotify: 'campaign', matrix: 'groups', webhook: 'webhook' };
/** How to get the access data: one entry per step with what goes into the text alerts.guide.<service>.<step> */
const guideSteps = () => ({
  telegram: [{ bot: link('https://t.me/BotFather', '@BotFather'), command: code('/newbot') }, {}, { bot: link('https://t.me/userinfobot', '@userinfobot'), example: code(t('alerts.example.channel')) }],
  discord: [{}, {}, {}],
  pushover: [{ site: link('https://pushover.net/', 'pushover.net') }, {}, { site: link('https://pushover.net/apps/build', 'pushover.net/apps/build') }],
  gotify: [{}, { example: code(t('alerts.example.gotify')) }],
  matrix: [{}, { example: code('matrix.org') }, {}],
  webhook: [{ example: code('?event_name=DROP_CLAIM&message=…') }, {}],
});
const about = (key) => t(`alerts.about.${key}`);
const isOn = (key) => S.draft.notifications[key].enabled;
const secretMissing = (key, fields) => fields.some((f) => f.secret && !S.draft.notifications[key][f.key]);

/** Services that are on come first. What is saved counts: the list must not jump while switching. */
const entries = () => services().sort((a, b) => S.saved.notifications[b[0]].enabled - S.saved.notifications[a[0]].enabled).map(([key, title]) => ({
  key, title, text: about(key), icon: ICONS[key],
  update: (el) => showEntry(el, key, S.draft.notifications[key].enabled, S.draft.notifications[key].events),
}));
/** This browser. Not a service of the miner: the choice is kept on the device and works without saving. */
const browserEntry = () => ({ key: 'browser', title: t('alerts.browser.name'), text: about('browser'), icon: 'public', update: (el) => showEntry(el, 'browser', browserWorks(), browser.chosenEvents()) });
const browserWorks = () => browser.isOn() && !browser.obstacle();
function showEntry(el, key, enabled, events) {
  const flags = el.querySelector('.ld-flags'), flag = flags.querySelector('.tag-good');
  el.classList.toggle('on', enabled); el.querySelector('.text').textContent = enabled ? t('alerts.status.events', { count: events.length }) : about(key);
  if (enabled && !flag && !flags.children.length) flags.append(tag(t('alerts.status.on'), 'good')); else if (!enabled) flag?.remove();
}

function service(key) {
  const [, name, fields] = services().find((s) => s[0] === key), base = `notifications.${key}`, values = () => S.draft.notifications[key];
  const result = h('span', { role: 'status' }, t('alerts.access.hint'));
  const test = button(t('alerts.access.send'), { icon: 'send', onclick: async () => {
    const label = test.lastChild; test.disabled = true; label.textContent = t('alerts.access.sending');
    try { await api(`notify/${key}/test`, 'POST', values()); result.textContent = t('alerts.access.sent', { service: name }); result.className = ''; } catch (e) {
      result.textContent = e.message; result.className = 'error-text';
      if (e.data?.fields) { S.errors = { ...S.errors, ...e.data.fields }; changed(); document.querySelector('.ld-detail [aria-invalid=true]')?.focus(); }
    }
    test.disabled = false; label.textContent = t('alerts.access.send');
  } });
  const guide = h('details', { class: 'guide', open: secretMissing(key, fields) }, h('summary', {}, icon('help'), h('span', {}, t('alerts.guide.title', { service: name })), icon('expand_more', { class: 'arrow' })),
    h('ol', {}, guideSteps()[key].map((params, i) => h('li', {}, h('span', {}, rich(`alerts.guide.${key}.${i}`, params))))));

  const events = eventPicker(() => values().events, (chosen) => { values().events = chosen; delete S.errors[`${base}.events`]; });
  const before = track(h('p', { class: 'quiet al-before' }, t('alerts.switchOnFirst')), (el) => { el.hidden = isOn(key); });
  const rest = track(h('div', { class: 'stack' }, section(t('alerts.access.title'), null, list([...fields.map((f) => field(base, f)), row(t('alerts.access.check'), result, { class: 'at-wrap', trailing: test })])), events), (el) => { el.hidden = !isOn(key); });
  return [h('div', { class: 'stack tight' }, list(field(base, { key: 'enabled', label: t('alerts.switch', { service: name }), hint: about(key), type: 'bool' }), { class: 'al-switch' }), guide, before), rest];
}

/** Which events are reported. get() returns the chosen ones, set(events) takes the new choice. */
function eventPicker(get, set) {
  const has = (e) => get().includes(e), choose = (events) => { set(S.meta.events.filter((e) => events.includes(e))); changed(); };
  const groups = eventGroups().map(([title, i, color, events]) => row(title, null, { class: `al-events ev-${color}`, leading: icon(i, { filled: true }), below: h('span', { class: 'chips', role: 'group', 'aria-label': title },
    events.map((e) => track(chip(eventName(e), { on: false, onclick: () => choose(has(e) ? get().filter((x) => x !== e) : [...get(), e]) }), (el) => el.setAttribute('aria-pressed', String(has(e)))))) }));
  const count = h('span', {}), flood = h('div', { class: 'al-flood' }), SETS = { useful: USEFUL_EVENTS, all: S.meta.events, none: [] };
  const quick = track(segmented(t('alerts.events.quick'), [['useful', t('alerts.events.useful')], ['all', t('alerts.events.all')], ['none', t('alerts.events.none')]], '', (v) => choose(SETS[v])), (el) => {
    const match = Object.keys(SETS).find((k) => SETS[k].length === get().length && SETS[k].every(has));
    el.set(match ?? ''); if (!match) el.firstChild.tabIndex = 0; // own selection: nothing is marked, but the keyboard still gets there
  });
  return track(section(t('alerts.events.title'), count, [list(groups), flood], { actions: quick }), () => {
    const chosen = get(), total = S.state.total ?? S.state.streamers?.length ?? 0;
    count.textContent = t('alerts.events.text', { count: chosen.length, total: S.meta.events.length });
    const live = chosen.some((e) => /^STREAMER_/.test(e)), points = chosen.some((e) => /_WATCH$|BONUS|_CLAIM$/.test(e) && !/DROP|MOMENT/.test(e));
    patch(flood, total > 50 && [live, points], () => (total > 50 && (live || points) ? notice(live ? t('alerts.events.floodLive', { count: total }) : t('alerts.events.floodPoints'), { tone: 'warning' }) : []));
  });
}

/** Notifications of this browser while the panel is open. */
function thisBrowser() {
  const problem = h('div', {}), complain = (why) => patch(problem, why, () => (why ? notice(t(`alerts.browser.problem.${why}`), { tone: 'warning' }) : []));
  const control = toggle(browserWorks(), async (on) => {
    input.disabled = true; const why = on ? await browser.switchOn() : (browser.switchOff(), ''); input.disabled = false;
    input.checked = browserWorks(); complain(why); changed();
  }, { id: 'browser-alerts', 'aria-describedby': 'browser-alerts-hint' }), input = control.firstChild;
  complain(browser.obstacle());
  const test = button(t('alerts.browser.show'), { icon: 'notifications', onclick: () => { try { browser.showTest(); } catch { complain('unsupported'); } } });
  const rest = track(h('div', { class: 'stack' }, list(row(t('alerts.browser.check'), t('alerts.browser.checkHint'), { class: 'at-wrap', trailing: test })), eventPicker(browser.chosenEvents, browser.chooseEvents)), (el) => { el.hidden = !browserWorks(); });
  return [h('div', { class: 'stack tight' }, list(h('label', { class: 'row setting at-end clickable' }, h('span', { class: 'content' }, h('span', { class: 'title' }, t('alerts.browser.switch')), h('span', { class: 'text', id: 'browser-alerts-hint' }, about('browser'))), h('span', { class: 'trailing' }, control)), { class: 'al-switch' }),
    problem, h('p', { class: 'quiet al-before' }, t('alerts.browser.hint'))), rest];
}

/** As long as no service is on: what to start with. */
function startCard() {
  const names = Object.fromEntries(services());
  return card([iconShape('sunny', icon('notifications', { filled: true })), h('div', {}, h('h2', {}, t('alerts.start.title')), h('p', {}, t('alerts.start.text'))),
    h('div', { class: 'chips' }, button(names.discord, { kind: 'filled', icon: ICONS.discord, href: '#alerts/discord' }), button(names.telegram, { icon: ICONS.telegram, href: '#alerts/telegram' }))], { tone: 'tertiary', class: 'al-start' });
}

export default {
  icon: 'notifications',
  build: ({ part }) => {
    const services = entries(), all = browserWorks() ? [browserEntry(), ...services] : [...services, browserEntry()];
    return listDetail('alerts', all, part, (key) => (key === 'browser' ? thisBrowser() : service(key)), { top: !browserWorks() && !Object.keys(ICONS).some(isOn) && startCard() });
  },
};
