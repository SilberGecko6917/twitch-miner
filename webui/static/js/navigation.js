// Finding the way inside a page: jump to a part or a single setting from the address, and the list-detail layout of "alerts" and "system".
import { h, patch } from './dom.js';
import { t } from './i18n.js';
import { S, whereIs } from './store.js';
import { track } from './fields.js';
import { icon, iconButton, list, row, tag } from './ui.js';
import { iconShape } from './shapes.js';

let fresh = true;
addEventListener('hashchange', () => { fresh = true; });
/** Scrolls to the part from the address after opening, with rest to a single row (#rules/collect/claim_drops). Not again after saving.
 *  Parts have the id part-<name>, rows data-path (settings) or data-rule. */
export function jumpTo(part, rest) {
  if (!fresh) return;
  fresh = false;
  if (part) setTimeout(() => {
    const target = document.getElementById(`part-${part}`), el = rest && [...target?.querySelectorAll('[data-path], [data-rule]') ?? []].find((e) => e.dataset.rule === rest || e.dataset.path?.endsWith(rest));
    (el || target)?.scrollIntoView({ block: el ? 'center' : 'start' });
    if (el) { el.classList.add('found'); el.querySelector('input')?.focus({ preventScroll: true }); }
  });
}

const isWide = () => (document.getElementById('page')?.clientWidth ?? 0) >= 840; // like .list-detail in components.css
const listY = {};
let current, cameFromList = false;
/**
 * Areas on the left, the chosen one on the right. On narrow screens first the list, then the area with a back button.
 * entries: [{ key, title, text, icon, update(row) }], chosen: area from the address or '', build(key) → elements,
 * top: stands above both as long as no area is open.
 */
export function listDetail(page, entries, chosen, build, { top } = {}) {
  if (!entries.some((e) => e.key === chosen)) chosen = '';
  const here = chosen || entries[0].key, entry = entries.find((e) => e.key === here), wrong = (key) => Object.keys(S.errors).some((p) => whereIs(p).join() === `${page},${key}`);
  if (current?.page === page && current.chosen === chosen && !current.el.isConnected && !(wrong(here) && (chosen || isWide()))) { // after saving with errors: go where the first one is
    const target = entries.find((e) => wrong(e.key)); if (target) location.replace(`#${page}/${target.key}`);
  }
  const rows = entries.map((e) => {
    const flags = h('span', { class: 'ld-flags' }), el = row(e.title, e.text, { href: `#${page}/${e.key}`, onclick: () => { cameFromList = !isWide(); }, leading: iconShape('cookie9', icon(e.icon, { filled: true })), trailing: [flags, icon('chevron_right', { class: 'ld-go' })], class: e.key === here ? 'here' : '' });
    if (e.key === here && (chosen || isWide())) el.setAttribute('aria-current', 'true');
    return track(el, () => { patch(flags, wrong(e.key), () => (wrong(e.key) ? tag(t('common.list.check'), 'error') : [])); e.update?.(el); });
  });
  const back = iconButton('arrow_back', t('common.list.back'), { class: 'ld-back', onclick: () => { if (cameFromList) { cameFromList = false; history.back(); } else location.replace(`#${page}`); } });
  const title = h('h2', { tabIndex: -1 }, entry.title), swap = current?.el.isConnected && current.page === page && current.chosen !== chosen;
  const el = h('div', { class: `list-detail ${chosen ? 'open' : ''}` }, top && h('div', { class: 'ld-top' }, top), list(rows, { class: 'ld-list', role: 'navigation', 'aria-label': t('common.nav.label') }),
    h('div', { class: `ld-detail ${swap ? 'swapping' : ''}` }, h('div', { class: 'ld-head' }, back, title), h('div', { class: 'ld-body' }, build(here))));
  if (swap) {
    const before = current.chosen; if (!before) listY[page] = scrollY;
    requestAnimationFrame(() => { // after app.js has built the page, but still before it is painted
      scrollTo(0, chosen || isWide() ? 0 : listY[page] ?? 0);
      (isWide() ? rows[entries.indexOf(entry)] : chosen ? title : rows[entries.findIndex((e) => e.key === before)])?.focus({ preventScroll: true });
    });
  }
  current = { el, page, chosen };
  return el;
}
