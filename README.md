<div align="center">

# Nesos

**A customizable, modular "island" for your desktop — music, weather, scores, system stats and smart notifications in one floating pill.**

[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](#requirements)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS-lightgrey)](#requirements)
[![UI](https://img.shields.io/badge/UI-PySide6-41cd52)](https://doc.qt.io/qtforpython-6/)
[![Privacy](https://img.shields.io/badge/telemetry-none-success)](#privacy--security)

English · [Ελληνικά](README.el.md)

<img src="docs/images/hero.png" alt="Nesos compact pill and expanded home page" width="900">

<sub>Images in this README are illustrative renderings of the layout. Replace them with real screenshots of your setup.</sub>

</div>

---

## Overview

Nesos is a small always-on-top pill at the top-center of your screen. It stays out of the way, grows with a smooth animation when something happens (new mail, finished download, low battery, a goal scored), and expands into scrollable pages when you hover over it.

Everything is **optional and local-first**: pick only the modules you want, bring your own free API keys (none are bundled), and nothing is sent anywhere except the services you enable.

## Features

| Area | What you get |
|---|---|
| **Music** | Cover art, playback controls, progress, Spotify like button; system media session fallback; animated equalizer in the pill |
| **Weather** | 5-day forecast, weather-change alerts, sunrise/sunset, UV index, air quality (Open-Meteo, no key) |
| **Scores** | Football, NBA, EuroLeague/EuroCup. **Choose teams per competition**; goal and result notifications |
| **Calendar & Mail** | Upcoming Google Calendar events and reminders; read-only IMAP mail alerts; optional one-line AI summary (opt-in) |
| **System** | Battery, Wi-Fi, volume and brightness bars, CPU / RAM / disk / network, Bluetooth device battery |
| **Alerts** | Mic/camera in use, download finished, disk full, high CPU/RAM/temperature, USB/Bluetooth/Wi-Fi changes, Caps/Num Lock |
| **Productivity** | Clipboard history (last 5, memory only), quick notes, world clock |
| **Wallpapers** | Image folder or **Wallpaper Engine (Steam)** with a visual picker |
| **Hardware** | Optional **micro:bit** link over USB: buttons control music/wallpapers, notifications show on the LEDs |
| **Themes** | 19 themes, each with its own shape, font, border and animated effects |
| **Modular** | Enable only the modules you need from Settings → Modules |
| **Tray & autostart** | Tray icon with the full menu; optional start at login |

### Pages

<img src="docs/images/pages.png" alt="Weather, scores, system and world clock pages" width="900">

### Themes

<img src="docs/images/themes.png" alt="A selection of the built-in themes" width="900">

Themes are original designs inspired by their names; no official logos, artwork or trademarked images are used.

## Requirements

- Python **3.9+** (on Windows **3.12** is recommended: `winsdk`, used for system media and Bluetooth, only ships wheels up to 3.12; the app still runs without it)
- Windows 10/11 or macOS
- Internet connection for weather, scores, calendar and AI

## Quick start

```bash
git clone https://github.com/<your-user>/<your-repo>.git
cd <your-repo>

python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS

pip install -r requirements.txt
python dynamic_island.py        # python3 on macOS
```

Right-click the island → **Settings & API keys…** to configure services. Each has a **Test connection** button.

## Configuration

All services are optional. Keys are stored locally in `dynamic_island.env` (git-ignored); start from `dynamic_island.env.example` if you prefer editing by hand.

| Service | Needs | Where |
|---|---|---|
| Weather | nothing | Open-Meteo |
| Scores | nothing | ESPN, EuroLeague public API |
| Spotify | `SPOTIFY_CLIENT_ID` | [Spotify dashboard](https://developer.spotify.com/dashboard), redirect URI `http://127.0.0.1:8888/callback` |
| Google Calendar | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | [Google Cloud Console](https://console.cloud.google.com/apis/credentials), OAuth client "Desktop app"; publish to *In production* to avoid 7-day token expiry |
| AI | `GROQ_API_KEY` or `GEMINI_API_KEY` | [Groq](https://console.groq.com/keys) / [AI Studio](https://aistudio.google.com/apikey), free tiers |
| Mail | `MAIL_HOST`, `MAIL_USER`, `MAIL_PASS` | IMAP, read-only; Gmail needs an [app password](https://myaccount.google.com/apppasswords) |

## Usage

- **Hover** to expand; **mouse wheel** or the **dots** switch pages; **double-click** for the next wallpaper.
- **Right-click** (or the tray icon) for connections, settings, wallpaper and quit.
- **Settings → Modules** turns features on or off. **Settings → Teams** selects teams per competition.
- **Wallpaper Engine:** detected automatically from your Steam libraries; the picker lists Workshop and local wallpapers and applies them via the official command line.
- **micro:bit:** flash `microbit/main.py` (e.g. with the [Python Editor](https://python.microbit.org)), plug it in over USB and enable the module.

## Privacy & security

- No telemetry. Requests go only to the services you enable; the IP-location lookup sees your public IP unless you set coordinates manually.
- API keys live in `dynamic_island.env`, OAuth tokens in `~/.dynamic_island_tokens.json`; both are git-ignored. If a key is ever committed, revoke it and create a new one.
- Mail is read-only (`BODY.PEEK`, nothing is marked as read). The AI mail summary is **off by default**; when on, the first ~1500 characters of each new mail are sent to your chosen AI provider.
- Clipboard history is kept in memory only; notes are a plain local file.

## Troubleshooting

| Problem | Fix |
|---|---|
| `qt.gui.icc: Failed to parse description` | Harmless Qt warning |
| `CMake … Visual Studio` error during `pip install` (Windows) | Use Python 3.12 for the full feature set |
| No volume bar / equalizer (Windows) | `pip install pycaw` |
| Clock shows "unknown zone" (Windows) | `pip install tzdata` |
| Wallpaper Engine not found | Must be installed via Steam; otherwise choose its folder in the picker |
| No scores | Set `DI_DEBUG=1` in the env file for diagnostics |
| macOS: music or Caps Lock not working | Grant *Automation* and *Accessibility / Input Monitoring* permissions |

**Known limitations:** on macOS the window does not follow all Spaces or appear over full-screen apps; Num Lock is Windows-only; EuroLeague kick-off times can be off by 1-2 hours; free basketball data is not available for the Greek league or BBL.

## Project structure

```
dynamic_island.py        main app: UI, themes, threads
integrations.py          Spotify, Calendar, AI, weather, scores, OAuth
store.py                 settings, modules, per-competition teams
features.py              volume, brightness, mic/camera, BT battery, downloads, alerts, clock, autostart
wallpapers.py            wallpaper library + Wallpaper Engine
microbit_link.py         USB link to micro:bit
microbit/main.py         MicroPython program for the micro:bit
```

## Roadmap

- Plugin API for third-party modules
- Real screenshots and a demo GIF
- Packaged installers (`.exe` / `.app`)

## License

Add a `LICENSE` file (for example MIT) before publishing.
