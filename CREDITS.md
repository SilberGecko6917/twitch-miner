# Credits and licenses

Made by [SilberGecko6917](https://github.com/SilberGecko6917). The panel shows the same list under System, Statistics and more.

The project as a whole is under the [GPL-3.0](LICENSE). It builds on this work:

| Part | Where | Source | License |
| --- | --- | --- | --- |
| Miner | `upstream/` (submodule, version 2.0.7, commit `8a35f87`) | [rdavydov/Twitch-Channel-Points-Miner-v2](https://github.com/rdavydov/Twitch-Channel-Points-Miner-v2) | GPL-3.0 |
| Origin of the miner | in `upstream/` | [Tkd-Alex/Twitch-Channel-Points-Miner-v2](https://github.com/Tkd-Alex/Twitch-Channel-Points-Miner-v2), which the miner is based on | GPL-3.0 |
| Original idea | no code used by us directly | [gottagofaster236/Twitch-Channel-Points-Miner](https://github.com/gottagofaster236/Twitch-Channel-Points-Miner), named by the miner as its main idea | see there |
| Changes to the miner | `patches/` | our own (December 2026), the head of each file explains them | GPL-3.0 |
| Playback for drops | `miner/hls_playback.py` | [bobrik322/Twitch-Channel-Points-Miner-v2](https://github.com/bobrik322/Twitch-Channel-Points-Miner-v2) (commit `d1d06bd`), adapted in December 2026 | GPL-3.0 |
| Requests for missed streaks | `miner/streak_rescue.py` | follows [FueledByRedBull/Twitch-Miner-Rust](https://github.com/FueledByRedBull/Twitch-Miner-Rust), written anew in December 2026 | GPL-3.0 |
| Base of the panel | `webui/`, `miner/run.py` | [x10Lukas/twitch-miner-dashboard](https://github.com/x10Lukas/twitch-miner-dashboard) (commit `e194941`), heavily changed in December 2026 | GPL-3.0 |
| Font Google Sans Flex | `webui/static/fonts/` | [googlefonts/googlesans-flex](https://github.com/googlefonts/googlesans-flex) | [OFL 1.1](webui/static/fonts/OFL.txt) |
| Icons, Material Symbols | `webui/static/vendor/icons.js` | [google/material-design-icons](https://github.com/google/material-design-icons) | [Apache-2.0](webui/static/vendor/material-color.LICENSE.txt) |
| Colors, material-color-utilities | `webui/static/vendor/material-color.js` | [material-foundation/material-color-utilities](https://github.com/material-foundation/material-color-utilities) | [Apache-2.0](webui/static/vendor/material-color.LICENSE.txt) |

Docker downloads the Python packages from `requirements.txt` and the Python base image from their
official sources during the build. They are not part of this repository and have their own licenses.

If you pass the project on, changed or not, do so under the GPL-3.0 with the source code, and keep
these notes and the license files.

Twitch is a trademark of Twitch Interactive, Inc. This project has nothing to do with Twitch.
