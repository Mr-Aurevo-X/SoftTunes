# SoftTunes

[![License: PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/license-PolyForm%20Noncommercial%201.0.0-blue)](LICENSE)

Independent **Windows session prep + FPS meter**, **100% free**. Not a “+500 FPS booster”.

![SoftTunes Home — Void Glow](docs/softtunes-v2-accueil.png)

## Important

> **SoftTunes does not promise any FPS gain.** It is not a “+500 FPS booster”. It prepares Windows for a play session (power plan, Game Mode, lighter desktop, overlays) and **meters** FPS via PresentMon. Frame rates depend on your game, hardware, and in-game settings.

| Does | Does not |
|------|----------|
| Perf power plan, Game Mode, desktop effects | Guarantee +XXX FPS |
| Close overlays (opt-in) | Replace GPU / serious undervolt |
| Meter FPS / frametime | Auto-download updates |
| Undo / sessions | Tune in-game graphics |

Publisher: Mr-Aurevo-X. SoftTunes is **not** part of the PC Command hub catalog.

## Features

- Prepares Windows for a play session (power plan, Game Mode, Xbox overlays, caches)
- Meters real FPS via **PresentMon** (HUD overlay), without promising extra frames
- NVIDIA-only clock locks (bounded, not undervolt)
- CPU / GPU / RAM sensors via LibreHardwareMonitor
- Local processing, no publisher data collection (`PRIVACY.md`)
- Newer GitHub release: in-app notice + browser button (no auto-download)

## Download and install

Get **`SoftTunes-Setup-<version>.exe`** from the [latest release](https://github.com/Mr-Aurevo-X/SoftTunes/releases/latest).

- Installs per user, without admin rights, to `%LOCALAPPDATA%\Programs\SoftTunes\`, with a Start menu shortcut (desktop shortcut optional).
- Uninstall from Settings → Apps → SoftTunes.
- Update: close SoftTunes, then run the newer setup over the existing install. Your settings stay.
- SoftTunes itself runs elevated (UAC prompt at launch): power plans, services and PresentMon ETW tracing need admin rights.
- Requirements: Windows 10/11 64-bit, Microsoft Edge WebView2 Runtime (built into Windows 11), .NET Framework 4.7.2+ for hardware sensors (built into Windows 10 1803+ and Windows 11).

Windows may show “Windows protected your PC”: the binaries are not Authenticode-signed (no paid publisher certificate). That is a SmartScreen reputation warning, not an antivirus verdict. See `ISOLATION.md`.

## Where things live

| What | Location |
|------|----------|
| App (installer) | `%LOCALAPPDATA%\Programs\SoftTunes\SoftTunes.exe` |
| Data (sessions, undo, settings) | `%LOCALAPPDATA%\SoftTunes` |

Legacy paths `%LOCALAPPDATA%\Programs\Opti`, `OptiBy-Mr-Aurevo-X` and `%LOCALAPPDATA%\Opti` are still detected on first launch (data migrates to SoftTunes if needed).

## Run from source

```powershell
git clone https://github.com/Mr-Aurevo-X/SoftTunes.git
cd SoftTunes
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\Lancer.cmd
```

## Build

```bat
tools\build_opti.bat         :: PyInstaller onefile -> dist\SoftTunes.exe
tools\build_opti.bat setup   :: + Inno Setup 6 installer -> dist\SoftTunes-Setup-<version>.exe
```

The version comes from `version.json` (exe version resource and installer). The installer needs Inno Setup 6.3+ (`winget install JRSoftware.InnoSetup`); settings are in `installer/installer.json`.

## Release history

- **v2.0.8**: the About dialog and header show the real app version (they still said 2.0.0); smaller, cleaner build from a dedicated build environment.
- **v2.0.7**: uninstall and upgrade no longer leave `SoftTunes.exe` behind when SoftTunes is still running as admin; the installer asks you to close it first instead.
- **v2.0.6**: legal texts resynced (product-neutral Terms, Privacy, notices, Trademark with the SoftTunes name; French license summary); installer kit 1.1.0 (closes only this app's process before upgrade); exe version resource generated from `version.json`; English-only README.
- **v2.0.5**: Windows installer (Inno Setup) replaces the zip; legal texts use the SoftTunes product name.
- **v2.0.4**: Discord + crypto tip modal (copy addresses); PayPal / Revolut removed.
- **v2.0.2**: onefile zip like the hubs (one exe, no `_internal` / `host` / `api` folder).
- **v2.0.1**: runtime-only zip; launch from Downloads fixed (pythonnet Mark-of-the-Web crash).
- **v2.0.0**: Void Glow UI (confirms, update banner, chrome); honest live state for session / NVIDIA (power, PL, Soft OC); About page (legal, local paths, GitHub update opt-out); FPS HUD color presets.

Release channels: `RELEASES.md`. Older notes: `RELEASE-NOTES-*.md`.

## Contributing

Read-only public distribution: no pull requests or issues (`CONTRIBUTING.md`).

## Support

Optional tips (SoftTunes stays free):

[![Discord](https://img.shields.io/badge/Discord-Mr--Aurevo--X-5865F2?style=for-the-badge&logo=discord&logoColor=white&labelColor=050807)](https://discord.com/users/406891052516114442)
[![Crypto](https://img.shields.io/badge/Crypto-tips-f7931a?style=for-the-badge&logo=bitcoin&logoColor=050807&labelColor=050807)](https://github.com/Mr-Aurevo-X#user-content-support)

## License

SoftTunes is source-available under the [PolyForm Noncommercial License 1.0.0](LICENSE). See [NOTICE](NOTICE) for the required notice and third-party components, and [TRADEMARK.md](TRADEMARK.md) for the name and logo. A French informative translation is in `LICENSE.fr.md`.

---

Dreamed by **Mr-Aurevo-X**. Cursor built the dream.
