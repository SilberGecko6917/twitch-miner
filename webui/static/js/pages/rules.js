// What is collected, and which rules decide about the two slots.
import { h, same, svg, patch } from '../dom.js';
import { rich, t } from '../i18n.js';
import { S, changed, findChannel } from '../store.js';
import { field, track } from '../fields.js';
import { chatField, priority, switchFields } from '../labels.js';
import { button, channelPill, icon, iconButton, list, notice, row, section, toggle } from '../ui.js';
import { iconShape, shapePath } from '../shapes.js';
import { avatar } from '../avatar.js';
import { jumpTo } from '../navigation.js';

const ICONS = { follow_raid: 'groups', claim_drops: 'redeem', claim_moments: 'celebration', watch_streak: 'local_fire_department', community_goals: 'flag' };
const RULES = { streak: 'STREAK', drops: 'DROPS', order: 'ORDER', subscribed: 'SUBSCRIBED' };
const nameOf = (p) => priority(p).name;
const ruleOf = (slot) => RULES[slot.reason] ?? S.saved.priority.find((p) => p.startsWith('POINTS')) ?? 'ORDER';
/** These rules take every channel that is live. Whatever stands below never gets a turn. */
const TAKES_ALL = ['ORDER', 'POINTS_ASCENDING', 'POINTS_DESCENDING'];
/** Rules that need a setting from "What is collected" */
const NEEDS = { STREAK: 'watch_streak', DROPS: 'claim_drops' };
/** Does the miner already use the rules on the screen? Only then its slots match them. */
const applied = () => same(S.draft.priority, S.saved.priority) && S.state.applied_rev === S.state.saved_rev;

// --- Sorting ---------------------------------------------------------------------
const calm = matchMedia('(prefers-reduced-motion: reduce)');
const spring = (el, from) => { if (from && !calm.matches) el.animate([{ translate: `0 ${from}px` }, { translate: '0 0' }], { duration: 350, easing: 'cubic-bezier(.42, 1.67, .21, .9)' }); };
let used, unused, announcer, rows = {};
/** Makes a change to the lists and lets every row that moves glide to its new place. */
function glide(change, except) {
  const before = new Map(Object.values(rows).map((el) => [el, el.getBoundingClientRect().top]));
  change();
  for (const [el, y] of before) if (el !== except) spring(el, y - el.getBoundingClientRect().top);
}
/** Takes the order on the screen over into the draft. */
function commit(p) {
  S.draft.priority = [...used.children].map((el) => el.dataset.rule); delete S.errors.priority;
  const i = S.draft.priority.indexOf(p);
  announcer.textContent = i < 0 ? t('rules.order.isOff', { rule: nameOf(p) }) : t('rules.order.isNow', { rule: nameOf(p), place: i + 1, total: S.draft.priority.length });
  changed();
}
/** The neighbor moves, not the row itself: that way it keeps focus and pointer. */
const swap = (el, by) => { const neighbor = by < 0 ? el.previousElementSibling : el.nextElementSibling; if (neighbor) glide(() => (by < 0 ? el.after(neighbor) : el.before(neighbor)), el.classList.contains('dragging') ? el : null); return Boolean(neighbor); };
function move(p, by, pressed) {
  let moved = false;
  for (let n = Math.abs(by); n > 0 && swap(rows[p], by); n--) moved = true;
  if (!moved) return;
  commit(p);
  if (pressed?.disabled) rows[p].querySelector('.rule-buttons button:not(:disabled)')?.focus();
}
function use(p, on) {
  const next = [...unused.children].find((el) => S.meta.priorities.indexOf(el.dataset.rule) > S.meta.priorities.indexOf(p));
  glide(() => (on ? used.append(rows[p]) : unused.insertBefore(rows[p], next ?? null)));
  commit(p);
  rows[p].querySelector('input').focus();
}
function drag(e, p) {
  if (e.button || !e.isPrimary) return;
  const grip = e.currentTarget, el = rows[p], top = el.offsetTop, start = e.pageY, before = [...used.children];
  e.preventDefault(); grip.focus(); grip.setPointerCapture(e.pointerId); el.classList.add('dragging');
  const moved = (ev) => {
    const wanted = top + ev.pageY - start, above = el.previousElementSibling, below = el.nextElementSibling;
    if (above && wanted < above.offsetTop + above.offsetHeight / 2) swap(el, -1);
    else if (below && wanted + el.offsetHeight > below.offsetTop + below.offsetHeight / 2) swap(el, 1);
    el.style.translate = `0 ${Math.max(-12, Math.min(used.offsetHeight - el.offsetHeight + 12, wanted)) - el.offsetTop}px`;
  };
  const end = (ev) => {
    grip.removeEventListener('pointermove', moved); grip.removeEventListener('pointerup', end); grip.removeEventListener('pointercancel', end); removeEventListener('keydown', key, true);
    const rest = parseFloat(el.style.translate.split(' ')[1]) || 0;
    el.style.translate = ''; el.classList.remove('dragging'); spring(el, rest);
    if (before.every((r, i) => r === used.children[i])) return;
    if (ev.type === 'pointerup') commit(p); else glide(() => used.append(...before));
  };
  const key = (ev) => { if (ev.key === 'Escape') { ev.preventDefault(); end(ev); grip.focus(); } };
  grip.addEventListener('pointermove', moved); grip.addEventListener('pointerup', end); grip.addEventListener('pointercancel', end); addEventListener('keydown', key, true);
}

// --- Priority ----------------------------------------------------------------------
/** What the drop hunter adds to the rule for drops */
const hunterText = () => track(h('span', { class: 'text' }), (el) => {
  const on = S.draft.hunt.enabled, link = () => ({ link: h('a', { href: '#drops/hunt' }, t('rules.hunter.link')) });
  patch(el, on, () => (on ? rich('rules.hunter.on', link()) : rich('rules.hunter.off', link())));
});
function rule(p) {
  const name = nameOf(p), grip = h('button', { type: 'button', class: 'rule-grip', title: t('rules.order.grip'), onpointerdown: (e) => drag(e, p),
    onkeydown: (e) => { const n = S.draft.priority.length, by = { ArrowUp: -1, ArrowDown: 1, Home: -n, End: n }[e.key]; if (by) { e.preventDefault(); move(p, by); } } }, icon('drag_indicator'));
  const up = iconButton('arrow_upward', t('rules.order.up', { rule: name }), { onclick: () => move(p, -1, up) }), down = iconButton('arrow_downward', t('rules.order.down', { rule: name }), { onclick: () => move(p, 1, down) });
  const number = h('b'), state = h('span', { class: 'rule-state' }), onOff = toggle(true, (v) => use(p, v), { 'aria-label': t('rules.order.use', { rule: name }) });
  const el = h('div', { class: 'row rule', role: 'listitem', dataset: { rule: p } },
    h('span', { class: 'leading' }, grip, h('span', { class: 'rule-number', 'aria-hidden': 'true' }, svg('svg', { viewBox: '0 0 100 100' }, svg('path', { d: shapePath('cookie9') })), number)),
    h('span', { class: 'content' }, h('span', { class: 'title' }, name), h('span', { class: 'text' }, priority(p).hint), p === 'DROPS' && hunterText()), state, h('span', { class: 'rule-buttons' }, up, down), h('span', { class: 'trailing' }, onOff));
  return track(el, () => {
    const i = S.draft.priority.indexOf(p), total = S.draft.priority.length;
    onOff.firstChild.checked = i >= 0; el.classList.toggle('is-off', i < 0);
    number.textContent = i + 1; grip.setAttribute('aria-label', t('rules.order.move', { rule: name, place: i + 1, total })); up.disabled = i <= 0; down.disabled = i === total - 1;
    showState(state, p, i);
  });
}
const imageOf = (slot) => slot.avatar ?? findChannel(slot.name)?.avatar;
/** What the rule does right now, as far as the miner tells. */
function showState(box, p, i) {
  const all = S.draft.priority, slots = S.state.slots ?? [], ceiling = all.findIndex((q) => TAKES_ALL.includes(q)), setting = NEEDS[p];
  const here = i >= 0 && applied() ? slots.filter((s) => ruleOf(s) === p) : [];
  const text = i < 0 ? '' : ceiling >= 0 && i > ceiling ? t('rules.state.never', { rule: nameOf(all[ceiling]) })
    : setting && !S.draft.defaults[setting] ? t('rules.state.needs', { setting: t(`rules.switch.${setting}.label`) }) : !applied() || !slots.length || here.length ? ''
      : slots.length === 2 && slots.every((s) => all.indexOf(ruleOf(s)) < i) ? t('rules.state.full') : t('rules.state.none');
  box.parentElement?.classList.toggle('has-slot', here.length > 0);
  patch(box, [text, here.map((s) => [s.name, imageOf(s)])], () => (here.length ? here.map((s) => channelPill(s.name, { image: imageOf(s) })) : text));
}

let slotBox;
/** The two slots as the miner has filled them right now. */
function showSlots() {
  const running = S.state.status === 'running', slots = running ? S.state.slots ?? [] : [], current = applied();
  patch(slotBox, [running, current, slots.map((s) => [s.name, s.reason, s.guest, imageOf(s), findChannel(s.name)?.streak])], () => [
    running && h('div', { class: 'rule-slots' }, [0, 1].map((i) => {
      const s = slots[i];
      if (!s) return h('div', { class: 'rule-slot is-free' }, iconShape('cookie9', icon('hourglass_top')), h('span', {}, h('b', {}, t('rules.slot.free')), h('span', {}, t('rules.slot.freeText'))));
      const why = { rule: nameOf(ruleOf(s)) };
      return h('div', { class: `rule-slot tone-${i ? 'tertiary' : 'primary'}` }, avatar(s.name, { image: imageOf(s), streak: findChannel(s.name)?.streak, size: 'm' }), h('span', {}, h('b', { class: 'truncate' }, s.name), h('span', {}, s.guest ? t('rules.slot.guest', why) : t('rules.slot.because', why))));
    })), h('p', { class: 'quiet' }, !running ? t('rules.slot.waiting') : current ? t('rules.slot.now') : t('rules.slot.before'))]);
}

/** [tone, text, button] for everything that does not fit together */
function notices() {
  const d = S.draft, all = d.priority, action = (text, fn) => button(text, { kind: 'text', onclick: fn }), addRule = (p) => action(t('rules.notice.addRule'), () => use(p, true)), turnOn = (k) => action(t('rules.notice.turnOn'), () => { d.defaults[k] = true; changed(); });
  return [
    (S.errors.priority || !all.length) && ['error', S.errors.priority ?? t('rules.notice.none'), !all.length && addRule('ORDER')],
    all.length && !all.some((p) => TAKES_ALL.includes(p)) && ['warning', t('rules.notice.noFallback'), action(t('rules.notice.addOrder'), () => use('ORDER', true))],
    d.defaults.watch_streak && !all.includes('STREAK') && ['warning', t('rules.notice.streakNoRule'), addRule('STREAK')],
    !d.defaults.watch_streak && all.includes('STREAK') && ['warning', t('rules.notice.streakOff'), turnOn('watch_streak')],
    !d.defaults.claim_drops && all.includes('DROPS') && ['warning', t('rules.notice.dropsOff'), turnOn('claim_drops')],
    d.defaults.claim_drops && !all.includes('DROPS') && ['info', t('rules.notice.dropsNoRule'), addRule('DROPS')],
  ].filter(Boolean);
}
function priorityPart() {
  rows = Object.fromEntries(S.meta.priorities.map((p) => [p, rule(p)]));
  used = list(S.draft.priority.map((p) => rows[p]), { class: 'rule-list', role: 'list', 'aria-label': t('rules.order.used') });
  unused = list(S.meta.priorities.filter((p) => !S.draft.priority.includes(p)).map((p) => rows[p]), { class: 'rule-list', role: 'list', 'aria-label': t('rules.order.unusedList') });
  announcer = h('span', { class: 'sr-only', role: 'status' }); slotBox = h('div', { class: 'rule-now' });
  return section(t('rules.order.title'), t('rules.order.text'), [
    track(slotBox, showSlots), used, announcer,
    track(h('div', { class: 'rule-notices' }), (el) => { const all = notices(); el.hidden = !all.length; patch(el, all.map((n) => n[1]), () => all.map(([tone, text, action]) => notice(text, { tone, action }))); }),
    track(h('h3', { class: 'rule-unused' }, t('rules.order.unused')), (el) => { el.hidden = S.draft.priority.length === S.meta.priorities.length; }), unused,
  ], { id: 'part-priority' });
}

// --- What is collected -----------------------------------------------------------
const collectPart = () => section(t('rules.collect.title'), t('rules.collect.text'), list([
  ...switchFields().filter((f) => f.key !== 'make_predictions').map((f) => field('defaults', { ...f, icon: ICONS[f.key] })),
  field('', { key: 'claim_drops_startup', label: t('rules.collect.startup'), hint: t('rules.collect.startupHint'), type: 'bool', icon: 'history' }),
  field('defaults', { ...chatField(), icon: 'chat' }),
  row(t('rules.switch.make_predictions.label'), S.saved.defaults.make_predictions ? t('rules.collect.betsOn') : t('rules.collect.betsOff'), { href: '#bets', leading: icon('casino'), trailing: icon('chevron_right') }),
]), { id: 'part-collect' });

export default {
  icon: 'tune',
  build: ({ part, rest }) => { jumpTo(part, rest); return h('div', { class: 'rule-columns' }, priorityPart(), collectPart()); },
  update() { showSlots(); for (const [p, el] of Object.entries(rows)) showState(el.querySelector('.rule-state'), p, S.draft.priority.indexOf(p)); },
};
