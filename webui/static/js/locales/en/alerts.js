// Texts of the page "alerts" and the names of the events.
export default {
  event: {
    STREAMER_ONLINE: 'Channel goes live', STREAMER_OFFLINE: 'Channel goes offline', GAIN_FOR_RAID: 'Points from a raid', GAIN_FOR_CLAIM: 'Points from a bonus', GAIN_FOR_WATCH: 'Points for watching', GAIN_FOR_WATCH_STREAK: 'Points for a streak',
    BET_WIN: 'Bet won', BET_LOSE: 'Bet lost', BET_REFUND: 'Bet refunded', BET_FILTERS: 'Bet skipped', BET_GENERAL: 'Bets in general', BET_FAILED: 'Bet failed', BET_START: 'Bet planned',
    BONUS_CLAIM: 'Bonus collected', MOMENT_CLAIM: 'Moment collected', JOIN_RAID: 'Joined a raid', DROP_CLAIM: 'Drop or reward', DROP_STATUS: 'Drop progress', CHAT_MENTION: 'Mentioned in chat',
    HEALTH_PROBLEM: 'Something does not work', HEALTH_OK: 'Works again',
  },
  group: { drops: 'Drops', bets: 'Bets', points: 'Points', channels: 'Channels', health: 'Health check', other: 'Other' },
  service: {
    telegram: { name: 'Telegram', token: { label: 'Bot token', hint: 'From @BotFather' }, chat_id: { label: 'Chat ID', hint: 'Number or @channelname' }, disable_notification: { label: 'Send silently' } },
    discord: { name: 'Discord', webhook_api: { label: 'Webhook URL', hint: 'Server settings, Integrations, Webhooks' }, weekly: { label: 'Weekly report', hint: 'Mondays at 9: points, streaks and drops of the past week' } },
    pushover: { name: 'Pushover', userkey: { label: 'User key' }, token: { label: 'API token' }, priority: { label: 'Priority', hint: '-2 to 1' }, sound: { label: 'Sound' } },
    gotify: { name: 'Gotify', endpoint: { label: 'Address with token', hint: 'https://…/message?token=…' }, priority: { label: 'Priority', hint: '0 to 10' } },
    matrix: { name: 'Matrix', homeserver: { label: 'Server' }, username: { label: 'Username' }, password: { label: 'Password' }, room_id: { label: 'Room ID' } },
    webhook: { name: 'Own webhook', endpoint: { label: 'Address', hint: 'Without parameters of its own; event and text are appended.' }, method: { label: 'Method' } },
  },
  // The page
  about: { telegram: 'Message from your own bot', discord: 'To a channel on your server', pushover: 'Push to your phone with the Pushover app', gotify: 'Push through your own Gotify server', matrix: 'To a Matrix room', webhook: 'For your own scripts and automations', browser: 'Notification on this device while the panel is open' },
  status: { on: 'On', events: { zero: 'Reports no events', one: 'Reports {count} event', other: 'Reports {count} events' } },
  switch: 'Send alerts through {service}',
  switchOnFirst: 'Switch the service on, then you can enter and test the credentials.',
  // Notifications of the browser itself
  browser: {
    name: 'This browser', switch: 'Show notifications in this browser',
    hint: 'The panel has to stay open in a tab, it may be in the background. New events then arrive within about a minute. The choice applies to this browser only and is saved right away.',
    check: 'Check the notifications', checkHint: 'If nothing appears, look at the notification settings of your system, for example “Do not disturb”.', show: 'Show a test',
    test: 'Notifications work in this browser.', many: { one: '{count} new event. Click to open the log.', other: '{count} new events. Click to open the log.' },
    problem: {
      insecure: 'Browsers only allow notifications on a secure page. Open the panel with https://.',
      unsupported: 'This browser cannot show notifications from an open page. That is the case on most phones. Use Telegram, Discord or Pushover there.',
      blocked: 'Notifications are blocked for this page. Allow them in the site settings of your browser and reload the panel. If the browser does not offer that, the reason may be a private window or the certificate warning.',
      dismissed: 'The browser did not get an answer. Switch it on again and choose “Allow”.',
    },
  },
  guide: {
    title: 'How to set up {service}',
    telegram: [
      'Message {bot} in Telegram, send {command} and answer the questions. At the end you get the bot token.',
      'Open your new bot and send it any message. It may not write to you before that.',
      'Message {bot}. It replies with your chat ID. For a channel, add the bot there and enter {example}.',
    ],
    discord: [
      'In Discord, open the server settings, then “Integrations” and “Webhooks”. You need your own server or the permission “Manage Webhooks”.',
      'Create a new webhook and pick the channel the messages should go to.',
      'Click “Copy Webhook URL” and paste it here.',
    ],
    pushover: [
      'Create an account on {site} and install the app on your phone. After the trial month it costs a one-time fee.',
      'The user key is on the start page once you have signed in.',
      'Create an application at {site}. It then shows the API token.',
    ],
    gotify: [
      'Open your Gotify server, go to “Apps” and create a new application.',
      'Copy its token and put the address together like this: {example}',
    ],
    matrix: [
      'It is best to create a separate Matrix account for the miner, invite it to the room and accept the invitation with it.',
      'The server is the part after the colon in the username, for example {example}.',
      'The room ID starts with an exclamation mark. In Element you find it in the room settings under “Advanced”.',
    ],
    webhook: [
      'The miner calls your address for every event and appends the event and the text: {example}',
      'Home Assistant, n8n and similar tools give you such an address when you create a webhook as a trigger there.',
    ],
  },
  example: { channel: '@channelname', gotify: 'https://your-server/message?token=YOUR_TOKEN' },
  access: { title: 'Credentials', check: 'Check the credentials', hint: 'Works even before you save.', send: 'Send a test', sending: 'Sending', sent: 'Sent. Check whether the message has arrived at {service}.' },
  events: {
    title: 'Events', text: { zero: 'Without a selection you get no messages.', one: 'You get a message for {count} of {total} events.', other: 'You get a message for {count} of {total} events.' },
    quick: 'Quick selection', useful: 'Important only', all: 'All', none: 'None',
    floodLive: 'With {count} channels, “Channel goes live” and “Channel goes offline” come very often, and with every restart once more for each channel.',
    floodPoints: 'Points and bonuses come in every few minutes. That makes a lot of messages.',
  },
  start: { title: 'You are not getting any alerts yet', text: 'Discord and Telegram are the quickest to set up, either takes less than five minutes.' },
};
