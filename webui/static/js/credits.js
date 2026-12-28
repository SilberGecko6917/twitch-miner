// Who made this and whose work it builds on. CREDITS.md says the same in more detail, tests/test_locales.py compares both.
import { h } from './dom.js';
import { t } from './i18n.js';
import { HOME } from './update.js';
import { icon, list, row, section, tag } from './ui.js';

const AUTHOR = 'SilberGecko6917';
/** [name in system.credits.part, repository on GitHub, icon, license] */
const PARTS = [
  ['miner', 'rdavydov/Twitch-Channel-Points-Miner-v2', 'toll', 'GPL-3.0'],
  ['origin', 'Tkd-Alex/Twitch-Channel-Points-Miner-v2', 'history', 'GPL-3.0'],
  ['idea', 'gottagofaster236/Twitch-Channel-Points-Miner', 'auto_awesome'],
  ['playback', 'bobrik322/Twitch-Channel-Points-Miner-v2', 'redeem', 'GPL-3.0'],
  ['streaks', 'FueledByRedBull/Twitch-Miner-Rust', 'local_fire_department', 'GPL-3.0'],
  ['panel', 'x10Lukas/twitch-miner-dashboard', 'dashboard', 'GPL-3.0'],
  ['font', 'googlefonts/googlesans-flex', 'edit', 'OFL-1.1'],
  ['icons', 'google/material-design-icons', 'star', 'Apache-2.0'],
  ['colors', 'material-foundation/material-color-utilities', 'palette', 'Apache-2.0'],
];
const link = (title, text, i, href, license) => row(title, text, { leading: icon(i), trailing: [license && tag(license), icon('open_in_new', { class: 'sys-out' })], href, target: '_blank', rel: 'noreferrer' });

export const credits = () => [
  section(t('system.links.title'), null, list([
    link(t('system.links.author'), AUTHOR, 'person', `https://github.com/${AUTHOR}`),
    link(t('system.links.code'), t('system.links.codeHint'), 'public', HOME),
    link(t('system.links.report'), t('system.links.reportHint'), 'flag', `${HOME}/issues`),
    link(t('system.links.license'), t('system.links.licenseHint'), 'verified', `${HOME}/blob/main/LICENSE`, 'GPL-3.0')])),
  section(t('system.credits.title'), t('system.credits.text'), [
    list([...PARTS.map(([key, repo, i, license]) => link(t(`system.credits.part.${key}`), repo, i, `https://github.com/${repo}`, license)),
      link(t('system.credits.file'), t('system.credits.fileHint'), 'receipt_long', `${HOME}/blob/main/CREDITS.md`)]),
    h('p', { class: 'quiet sys-legal' }, t('system.credits.twitch'))])];
