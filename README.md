# Twitch Miner

[Deutsche Anleitung](README.de.md)

Collects channel points, watch streaks and drops on Twitch, even when you are not at your computer. Everything is set up in the browser, on a computer or a phone, in English or German.

![Overview on a computer](docs/images/overview-desktop.png)

<p>
  <img src="docs/images/overview-phone.png" alt="Overview on a phone" width="260">
  <img src="docs/images/channels-phone.png" alt="Favorites on a phone, light theme" width="260">
</p>

![Drops, light theme](docs/images/drops-desktop.png)

The pictures show made-up data. All colors come from one color that you choose.

- Shows which two channels are being watched right now and why
- Points per channel and where they came from: watching, bonus, streak, raid, bets
- Watch streaks at a glance, with a warning before one is lost and a filter that puts the longest first
- Missed a stream? The miner makes up for it with a clip or the video within 24 hours, so that the streak stays
- Drops: what is running, what you can still get and what you already have
- Finds channels for rewards by itself, even ones you do not follow
- Shows why a bet was won, lost or not placed, and suggests better settings from your past bets, also per channel
- Rules for priority, drops, raids and bets, also per channel
- New channels you follow are added without a restart
- Alerts through Telegram, Discord, Pushover, Gotify, Matrix or a webhook. Discord gets cards with profile picture and stream title, in the language chosen in the panel (English for “Same as device”), and a report of the week every Monday
- Notifications in the browser while the panel is open in a tab, on computers (most phones do not allow this)
- Checks itself every minute and tells you when something does not work. If it stops watching, it restarts itself

> **Before you start:** Automation like this can break Twitch's rules. In the worst case Twitch bans your account. You use it at your own risk.

## What you need

- A computer that is always on: server, NAS, mini PC or Raspberry Pi with a 64-bit system. 512 MB of free memory and 2 GB of disk space are enough.
- [Docker](https://docs.docker.com/engine/install/) with Docker Compose. On Windows and Mac both are part of [Docker Desktop](https://docs.docker.com/get-started/get-docker/). Windows also needs Ubuntu through [WSL](https://learn.microsoft.com/en-us/windows/wsl/install).
- [Git](https://git-scm.com/downloads). Please do not download the ZIP, the actual miner is missing in it.
- A Twitch account.

On Linux `docker ps` has to work without `sudo`. If it does not: `sudo usermod -aG docker $USER`, then log out and in again.

## Let an AI set it up

You do not have to type the commands yourself. An AI that can work in a terminal, such as Claude Code or Codex, can do it for you. Start it on the computer that will run the miner and give it this prompt. In a normal chat the prompt works as well, the AI then tells you the commands one by one.

If a miner is already installed, the AI asks whether you want a backup, and whether to keep your data or start over. At the end it explains how to use the miner.

<details>
<summary><b>Show the prompt</b></summary>

```text
Set up Twitch Miner on this computer for me: https://github.com/silbergecko6917/twitch-miner
It collects channel points, watch streaks and drops on Twitch, runs with Docker Compose and is
set up in the browser.

Rules
- Talk to me in my language and in simple words. Ask one question at a time and wait for my answer.
- If you cannot run commands here, give me one command at a time and wait for what it prints.
- Never delete data of an existing installation. Move it aside instead.
- config, cookies, logs, analytics, .env and backups contain credentials. Do not open or show their
  contents and do not upload them. Never ask me for my Twitch password, the miner does not need it.
- Ask me before you install something, use sudo or stop anything that is running.
- If a step fails, stop, read "Troubleshooting" in the README and tell me what is wrong.

1. Look around, without changing anything
- System, free memory and disk space (512 MB and 2 GB are needed), docker, docker compose, git.
  On Windows everything has to run in Ubuntu through WSL.
- Is there a miner already? Look at "docker ps -a" for twitch-channel-points-miner and
  twitch-miner-webui, find their folder with
  docker inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' NAME
  and also look for folders of this project, of twitch-miner-dashboard or of the original
  Twitch-Channel-Points-Miner-v2 (it has a run.py and may run without Docker).
- Is this a rented server that can be reached from the internet, or a computer at home? Ask me if
  you are not sure.
Then tell me briefly what you found. Point out that automation like this can break Twitch's rules
and that Twitch can ban accounts for it. Only go on if I agree.

2. If a miner is already there, ask me two things
a) Should I make a backup first? Recommend it. If yes: stop the miner, then in its folder run
   (umask 077; tar czf ~/twitch-miner-backup-$(date +%F-%H%M).tar.gz FILES)
   where FILES are those of config, cookies, analytics, run.py and .env that exist. Check the
   archive with "tar tzf" and tell me where it is. Only go on if that worked.
b) Keep my settings and history, or start from scratch?
   - Keep, and it is this project: note the current commit, then run ./update.sh in its folder. If
     it reports changed files, show me which ones and ask. Then go to step 4.
   - Keep, and it is another miner: step 3 into a new folder, but before the start stop the old
     miner and run ./migrate.sh /path/to/the/old/folder in the new one.
   - From scratch: ask me once more to confirm. Then run "docker compose down" in the old folder,
     rename the folder to NAME-old-DATE and do step 3.
Two miners must never run at the same time. If I decide against the change, start the old one again.

3. Install
- Install what is missing, after asking me. A GitHub account is not needed.
- git clone --recurse-submodules https://github.com/silbergecko6917/twitch-miner.git
  Then read README.md in the new folder. If it says something different from this prompt, it is right.
- If an old installation had a .env, use the same ports and user, but do not show me other values.
- On a rented server the panel must not be open to the internet: before the first start put
  PANEL_PORT=127.0.0.1:8443 into .env. If port 8443 or 5000 is taken, choose another one there.
- docker compose up -d --build

4. Check
- "docker compose ps" has to show both services as healthy, that takes a minute or two.
- "curl -kI https://localhost:8443" has to answer (or the port from .env).
- If something is wrong, look at "docker compose logs --tail 50".

5. Finish together with me
- Give me the address of the panel. The browser warns about the certificate, that is normal here.
  On a rented server, explain the way through Tailscale from the README, or for a first look:
  ssh -L 8443:localhost:8443 USER@SERVER, then https://localhost:8443
- New installation: let me show the first password myself, so that it does not end up in this chat:
  docker compose exec webui cat /app/config/initial_password.txt
  I change it under System > Account and enter my Twitch username there. Then a code appears in the
  panel that I enter on https://www.twitch.tv/activate
- Coming from the original miner: I import its run.py under System > Backup > Choose file.
- Ask me whether the overview shows my channels. Loading them can take a few minutes.

6. Explain briefly how I use it, at most 15 lines, based on the README
- What the overview shows, and why at most two channels are watched at a time.
- What to set up first: favorites and their order, priority, drops, alerts. Bets can lose points.
- How to stop, start and update it, how to make a backup and where the folder is.
- If something old was put aside: where it is, how I go back, and that it contains credentials and
  can be deleted once the new miner has been working well for a few days.
```

</details>

## Setup

Takes about ten minutes. All commands go into a terminal on the computer that will run the miner. On Windows that is an Ubuntu window, not the command prompt.

1. **Download.** `--recurse-submodules` fetches the actual miner as well:

   ```
   git clone --recurse-submodules https://github.com/silbergecko6917/twitch-miner.git
   cd twitch-miner
   ```

   Forgot it? Run `git submodule update --init` in the folder.

2. **Start.** The first time the image is built, which takes a few minutes:

   ```
   docker compose up -d --build
   ```

3. **Show the password.** It is created at random on the first start:

   ```
   docker compose exec webui cat /app/config/initial_password.txt
   ```

4. **Open the panel:** `https://localhost:8443`, or from another device in your network `https://` and the address of the computer with `:8443`. The browser warns about the certificate because your computer made it itself. You can confirm that.

5. **Enter your Twitch name:** sign in, enter your Twitch username under **System → Account** and save. The language is under **System → Appearance**.

6. **Connect Twitch:** a code appears at the top of the panel. Enter it on [twitch.tv/activate](https://www.twitch.tv/activate) and confirm. The miner never needs your Twitch password.

Then it loads your channels. If you follow many, that takes a few minutes.

## What you should set up

The miner works without these steps. With them it collects more and loses nothing.

**The most important thing first: Twitch counts at most two channels at a time.** A third one would bring no points, so the miner never watches more than two. What matters is who gets these two slots.

1. **Add your favorite channels** (Channels → Favorites). Put the ones whose points you really spend at the top. The higher a channel is, the sooner it gets a slot. All others you follow fill the gaps.

2. **Channels that stream around the clock go to the end, not on the ignore list.** Further up they would block a slot all the time. At the end they collect when nobody else is live, and they often bring drops because they show many games.

3. **Priority: watch streaks, drops, order** (Rules → Who comes first). The rules apply from top to bottom until both slots are taken.
   - *Watch streaks* first: this bonus only needs a few minutes per stream and is lost afterwards. Streaks about to be lost come first.
   - *Drops* next: they expire. Only drops you get by watching count, and only one slot is used for them.
   - *Order* last: fills what is left. Without this rule slots stay empty.

4. **Leave the drop hunter on** (Drops). Some rewards only exist on certain channels. The miner looks for one that takes part and watches it as a guest: no chat, no bets, only the slot for drops, and never before a pending streak. It also finishes drops you have begun when the channel stops showing the game. Skip rewards you do not want. You can choose which languages it prefers, and let it suggest games that have drops right now. For every drop you see whether it can still be earned, what Twitch counts for it, and what you have to do yourself, such as a subscription, linking the game account or selecting a badge on Twitch.

5. **Turn bets off or keep them small** (Bets). Honestly: you play against the other viewers and **can lose points, also in the long run**. No filter changes that for sure. New installations start with bets off. If you want them anyway:

   | Setting | Suggestion | Why |
   | --- | --- | --- |
   | Share per bet | 1 to 2 % | A losing streak does not cost half of your points |
   | Highest stake | 1,000 to 5,000 points | Otherwise stakes keep growing with your balance |
   | Minimum balance | as much as you want to keep | No bets below it |
   | Filter | "Odds of the choice" at least 1.5 | With clear favorites you risk a lot for little |

   Better turn them on for single channels only (Channels → Favorites → channel). After a few weeks the results on the Bets page show whether it pays off.

6. **Alerts on your phone** (Alerts). Drops and rewards are useful, and won and lost bets if you bet. Leave out points and "channel goes live", that quickly becomes hundreds of messages a day.

7. **Keep the password** (System → Account). Whoever can open the panel can bet your points and change settings.

8. **Choose a color** (System → Appearance). The whole design comes from one color, even the little miner.

## Rewards with a code

Some rewards, such as emotes for a game, are not delivered by themselves. The miner does the watching, the panel then lists them as "done, pick up the code". Open the inventory on Twitch, click the button on the reward and enter the code on the page of the game. Codes can run out.

## Access from outside

Do not open port 8443 in your router. [Tailscale](https://tailscale.com/download), a private network between your devices, is easier and safer, and free for personal use:

1. Install Tailscale on the computer with the miner and on your phone, and sign in with the same account.
2. On the phone open `https://` and the Tailscale address of the computer (starts with `100.`) with `:8443`. `tailscale ip -4` shows it.

**Does the miner run on a rented server?** Then the port is open to the whole internet, because Docker bypasses simple firewalls such as `ufw`. This makes the panel reachable through Tailscale only and also removes the certificate warning:

```
echo "PANEL_PORT=127.0.0.1:8443" >> .env
docker compose up -d
sudo tailscale serve --bg https+insecure://localhost:8443
```

The last command shows the new address.

## Moving an existing installation

Works with this project on another machine and with the older [twitch-miner-dashboard](https://github.com/x10Lukas/twitch-miner-dashboard).

1. Download this project (step 1 above), but do not start it. Build it with `docker compose build`, then the miner only pauses briefly.
2. In the **old** folder: `docker compose down`. Your data stays.
3. In the **new** folder, take over the data. If the old files belong to root, put `sudo` in front:

   ```
   ./migrate.sh /path/to/the/old/folder
   ./migrate.sh backup.tar.gz            # or a backup from another machine
   ```

4. In the new folder: `docker compose up -d`

The script only copies, the old folder stays as it is. Going back works any time: `docker compose down` in the new folder, `docker compose up -d` in the old one. Never let both run at once.

The settings of the original miner are in its `run.py`. Read it in the panel under **System → Backup**.

## Updating

```
./update.sh
```

Gets the new version, builds it and restarts what has changed. If only the panel is new, the miner keeps running. If something fails, the old version keeps running. Settings, points and uptime are kept.

The panel looks for a new version on GitHub every six hours, or right away with **Search for updates** in the menu next to the status. If there is one, the overview says so, along with what is new and whether the miner has to restart.

**Update button in the panel:** On Linux with systemd you can switch it on once, in the project folder:

```
sudo ./update.sh --button on
```

The panel gets no access to Docker. It only leaves an empty file, your server sees it and runs `./update.sh`. `sudo ./update.sh --button off` takes it back. If you move the folder, switch it on again.

## Backup

Everything important is in three folders:

```
sudo tar czf ~/twitch-miner-backup.tar.gz config cookies analytics
```

**They contain credentials.** Do not share or upload `config`, `cookies`, `logs` or a backup of them. To share your setup, use the template under **System → Backup**; account, passwords and alerts are left out.

## Troubleshooting

First see what is going on:

```
docker compose ps
docker compose logs --tail 50
```

| Problem | Cause | Solution |
| --- | --- | --- |
| Build stops because the folder upstream is empty | Submodule is missing | `git submodule update --init`, then start again |
| "permission denied" with `docker` | Your user may not use Docker | See [What you need](#what-you-need) |
| "container name … is already in use" | An old installation is still there | `docker compose down` in the old folder |
| "port is already allocated" for 8443 | Another program uses the port | Put `PANEL_PORT=9443` into the file `.env`, run `docker compose up -d`, open the panel with `:9443` |
| The same for 5000, mostly on a Mac (AirPlay) | Port of the old dashboard is taken | `OLD_DASHBOARD_PORT=5001` in `.env` |
| Page does not load | Opened with `http://`, wrong port or firewall | Check `https://` and `:8443`, try `localhost` on the computer itself |
| Forgot the password | It happens | `docker compose exec webui rm /app/config/web_auth.json`, then `docker compose restart webui` and show the new one as in the setup |
| Nothing is collected and the panel asks for a name | The Twitch name is missing | Enter it under System → Account and save |
| The code has expired | It is valid for 30 minutes | Get a new one with the button in the banner |
| Drops do not count | Game account not connected, or the drop needs a subscription | Check on [twitch.tv/drops](https://www.twitch.tv/drops/campaigns) whether the game account is connected |
| Reward done but not in the game | Twitch does not send codes by itself | See [Rewards with a code](#rewards-with-a-code) |
| No points although channels are live | Two others come first, or you are watching two yourself | The overview shows who has the slots and why |
| The container may not write to a folder | The folder is on a drive with its own permissions, such as a network share | Find the owner's number with `id -u` and put it into `.env` as `PUID=…` |

Damaged files in `config/` are never overwritten, they are put aside as `….corrupt-<time>`.

**Settings for Docker** go into a file `.env` in the project folder, one per line. Then run `docker compose up -d`:

| Line | Meaning |
| --- | --- |
| `PANEL_PORT=8443` | Port of the panel. With `127.0.0.1:8443` it is only reachable on the computer itself |
| `OLD_DASHBOARD_PORT=5000` | Port of the old dashboard, always only on the computer itself |
| `PUID=1000` | User the files belong to. Otherwise the owner of the folder `config`, or 1000 if that is root |

## For the curious

| Folder | Content |
| --- | --- |
| `upstream/` | the [original miner](https://github.com/rdavydov/Twitch-Channel-Points-Miner-v2), unchanged |
| `patches/` | fixes for it, applied during the build |
| `miner/` | extensions: drops, drop hunter, streaks, channel list without a restart |
| `webui/` | the panel, see [docs/frontend.md](docs/frontend.md) and [DESIGN.md](DESIGN.md) |
| `tests/` | tests without Twitch, run them with `bash tests/run.sh` |
| `tools/demo.py` | the panel with made-up data to try it out |

License: [GPL-3.0](LICENSE). Where the parts come from is in [CREDITS.md](CREDITS.md). Not an official Twitch product.
