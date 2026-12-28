// Texts of the page "system" and the names of log levels and colors.
export default {
  language: { title: 'Language', name: 'Language of the panel', hint: 'For everyone who opens this panel, and for the alerts in Discord. “Same as device” means English there.', auto: 'Same as device', de: 'Deutsch', en: 'English' },
  level: { DEBUG: 'Everything (very large)', INFO: 'Normal', WARNING: 'Warnings only', ERROR: 'Errors only' },
  color: { RESET: 'Default', BLACK: 'Black', RED: 'Red', GREEN: 'Green', YELLOW: 'Yellow', BLUE: 'Blue', MAGENTA: 'Magenta', CYAN: 'Cyan', WHITE: 'White' },
  // The page
  area: {
    health: { title: 'Health check', text: 'Does everything work?' }, appearance: { title: 'Appearance', text: 'Colors, language, name and logo' }, account: { title: 'Account', text: 'Twitch sign-in and password' }, backup: { title: 'Backup', text: 'Back up, share, import' },
    logs: { title: 'Log files', text: 'Detail, console and time zone' }, more: { title: 'Statistics and more', text: 'Recording, version, credits' },
  },
  health: {
    title: 'Health check', text: 'The miner checks itself every minute. If a problem lasts, you get an alert, and another one when it is over. If it stops watching, it restarts itself, three times a day at most.',
    good: 'Everything works.', problems: { one: '{count} thing does not work right now.', other: '{count} things do not work right now.' },
    since: 'Noticed {ago}.', checked: 'Last checked {ago}.',
    waiting: { title: 'No result yet', text: 'The first check follows about a minute after the start.', paused: 'The miner is stopped. The check continues once it runs again.' },
    state: { ok: 'Good', warning: 'Check', error: 'Problem', idle: 'Waiting' },
    check: { miner: 'Miner', login: 'Twitch sign-in', connection: 'Live connection', twitch: 'Answers from Twitch', watching: 'Watching', points: 'Points', drops: 'Drops', alerts: 'Alerts', storage: 'Disk space', tasks: 'Background tasks' },
  },
  palette: { title: 'Color', text: 'A single color makes up the whole panel. You see every choice at once, it is only stored when you press “Save”.', own: 'Own color', pickOwn: 'Choose your own color', primary: 'Primary', secondary: 'Secondary', tertiary: 'Tertiary' },
  paletteColor: { violet: 'Violet', indigo: 'Indigo', blue: 'Blue', teal: 'Teal', green: 'Green', lime: 'Lime', yellow: 'Yellow', orange: 'Orange', red: 'Red', pink: 'Pink' },
  variant: {
    title: 'Color style', expressive: { name: 'Expressive', hint: 'The secondary and tertiary colors differ clearly from the primary one.' }, vibrant: { name: 'Vibrant', hint: 'Everything stays strong and close to your color.' }, tonal: { name: 'Calm', hint: 'Muted tones, as you know them from Android.' },
  },
  theme: { title: 'Light and dark', name: 'View', hint: 'Only for this device, no need to save.', auto: 'Same as device', light: 'Light', dark: 'Dark' },
  name: { title: 'Name and logo', label: 'Name', hint: 'Shown in the navigation, on the sign-in page, in the browser tab and as the sender of alerts in Discord, Pushover and Gotify.' },
  logo: {
    label: 'Logo', hint: 'PNG, JPG, WebP or SVG. It is made smaller automatically.', pick: 'Choose image', failed: 'This image cannot be read. PNG and JPG work best.',
    colors: 'Colors from the logo', fromLogo: 'From your logo', color: 'Color {number} from the logo', offer: 'Should the panel take on the color of the logo?', accept: 'Apply',
  },
  twitch: {
    title: 'Twitch', username: 'Username', usernameHint: 'For another account the miner asks you to sign in again.', usernameExample: 'your_twitch_name',
    signIn: 'Sign in to Twitch again', signInHint: 'Drops the stored sign-in. A new code then appears here.', ask: 'Sign in to Twitch again?', askText: 'The miner restarts and waits until you have entered the code on twitch.tv/activate. After that it loads all channels again.', askYes: 'Sign in again', done: 'The code will appear at the top of the page in a moment.',
  },
  access: {
    title: 'Access to the panel', password: 'Password', open: 'The panel is open: anyone who knows the address can see and change everything.', require: 'Ask for a password', requireHint: 'Nothing can be seen without signing in then.',
    on: { ask: 'Ask for the password again?', text: 'The previous password still applies. Enter it to confirm.', yes: 'Switch on', done: 'The panel asks for a password again.' },
    off: { ask: 'Switch off the password?', text: 'Anyone who knows the address can then see and change everything: channels, bets, stopping the miner. Only switch it off if the panel cannot be reached from the internet.', yes: 'Switch off anyway', done: 'The panel is now open without a password.' },
    signOut: 'Sign out', signOutHint: 'Only on this device.',
  },
  password: { change: 'Change password', hint: 'This signs out all other devices.', current: 'Current password', next: 'New password (at least 10 characters)', repeat: 'Repeat the new password', yes: 'Change', different: 'The new passwords are not the same.', done: 'Password changed.' },
  backup: {
    title: 'Save to a file', text: 'The file contains what is saved, not what you are changing right now.',
    all: 'Back up everything', allHint: 'For you or a new server. Passwords and tokens are left out.', allAction: 'Backup', allLabel: 'Download backup', allFile: 'twitch-miner-backup-{date}.json',
    share: 'To share', shareHint: 'Appearance, channels and rules, without your Twitch name and without alerts.', shareAction: 'Template', shareLabel: 'Download template', shareFile: 'twitch-miner-template.json',
  },
  import: {
    title: 'Import', file: 'From a file', hint: 'A backup, a template or the run.py of the original Twitch miner. You then choose what to import.', pick: 'Choose file',
    ask: 'Import settings?', text: 'This is different in the file:', yes: 'Import and save', notes: 'Not recognized and left out: {list}',
    tooBig: 'The file is too large.', same: 'The file matches the saved settings.', nothing: 'Please choose at least one area.',
  },
  part: { appearance: 'Name, logo, colors and language', username: 'Twitch username', channels: 'Channels', rules: 'Rules', hunt: 'Drop hunter', bets: 'Bets', alerts: 'Alerts', other: 'Log files and more' },
  logs: {
    files: 'Files', console: 'Console', style: 'Style of the lines', styleText: 'For files and console.',
    save: { label: 'Write to files', hint: 'They are on the server in the folder logs.' }, file_level: { label: 'Detail of the files', hint: 'With many channels, “Everything” fills about 1 GB a day.' }, auto_clear: { label: 'New file every day', hint: 'Keeps the last 7 files.' },
    console_level: { label: 'Detail of the console', hint: 'What docker logs prints.' }, colored: { label: 'Colored console', hint: 'Highlights single events in the console with a color.' },
    less: { label: 'Short lines', hint: 'Leaves out channel numbers and other details.' }, emoji: { label: 'Emojis', hint: 'Puts a matching emoji in front of every line.' }, console_username: { label: 'Username in every line', hint: 'Useful when several miners report to the same place.' },
    time_zone: { label: 'Time zone', hint: 'Also decides when a new day begins in the panel.' },
  },
  eventColors: { title: 'Color per event', text: 'This is how the console colors its lines (docker logs).', own: { zero: 'All in the default color', one: '{count} with its own color', other: '{count} with their own color' } },
  stats: {
    title: 'Statistics', enabled: { label: 'Record points history', hint: 'Needed for the history charts on the overview.' },
    refresh: { label: 'Old dashboard: refresh', hint: 'Only for the page of the original miner on port 5000.', unit: 'min' }, days_ago: { label: 'Old dashboard: period', hint: 'This is how far back its charts go.', unit: 'days' },
  },
  other: {
    title: 'Other', disable_at_in_nickname: { label: 'Recognize mentions without @', hint: 'Also reports when only your name comes up in the chat.' }, disable_ssl_cert_verification: { label: 'Switch off certificate check', hint: 'Unsafe. Only use it if you get SSL errors.' },
  },
  update: {
    available: 'Update available', action: 'Update', details: 'Details', how: 'How to', later: 'Later', show: { one: '{count} change', other: '{count} changes' },
    changes: { one: '{count} change.', other: '{count} changes.' }, restart: 'The miner restarts once and then loads all channels again. Points and uptime are kept.', keepsRunning: 'The miner keeps running, only the panel restarts for a moment.',
    howTitle: 'How to update', byHand: 'Or by hand', command: 'Run this on the server, in the folder of the miner:', copy: 'Copy command', copied: 'Command copied.', copyFailed: 'Copying did not work. Please type it in.',
    buttonHint: 'Prefer a button here in the panel? Switch it on once on the server:',
    news: 'What is new?', more: { one: 'and {count} more', other: 'and {count} more' }, github: 'View on GitHub',
    running: { title: 'Update in progress', text: 'This usually takes a few minutes. The panel is gone for a moment and then loads itself again.' },
    failed: { title: 'The update did not work', short: 'The current version keeps running.', text: 'The update did not work, the current version keeps running. The server says:' },
    stuck: { title: 'The server does not react to the update', short: 'Start it there by hand.', text: 'The server did not react to the button. Start the update there by hand.' },
    current: 'Up to date, checked {ago}', unknown: 'Not checked yet', done: 'Update installed.', searching: 'Searching for updates …',
    search: { action: 'Search for updates', nothing: 'You already have the latest version.', failed: 'GitHub cannot be reached right now. Please try again later.', unknown: 'GitHub does not know this version, so there is no way to search for updates.' },
  },
  about: { title: 'About', update: 'Update', version: 'Miner version', channels: 'Channels', uptime: 'Uptime without a break', notRunning: 'Not running right now', started: 'Last start', unknown: 'Unknown' },
  links: {
    title: 'Made by', author: 'Creator', code: 'Source code', codeHint: 'The whole project on GitHub', report: 'Report a problem', reportHint: 'Bugs and wishes on GitHub',
    license: 'License', licenseHint: 'Free to use, change and pass on',
  },
  credits: {
    title: 'Credits', text: 'This project builds on the work of others. Thank you!', file: 'All credits', fileHint: 'With versions, changes and licenses',
    part: { miner: 'Miner', origin: 'Origin of the miner', idea: 'Original idea', playback: 'Playback for drops', streaks: 'Template for making up streaks', panel: 'Base of the panel', font: 'Font Google Sans Flex', icons: 'Icons Material Symbols', colors: 'Color calculation' },
    twitch: 'Twitch is a trademark of Twitch Interactive, Inc. This project has nothing to do with Twitch.',
  },
};
