# SoftTunes

Gets Windows ready for a play session and measures your FPS. Free, local, no account. SoftTunes is not an "FPS booster": it promises no frame-rate gain.

[![Latest release](https://img.shields.io/github/v/release/MrAurevo/SoftTunes?style=flat-square&label=&color=e53935)](https://github.com/MrAurevo/SoftTunes/releases/latest)
[![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-blue?style=flat-square)](LICENSE)
![Platform: Windows 10/11](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-informational?style=flat-square)

![SoftTunes](docs/screenshots/ui.png)

## Features

SoftTunes changes Windows settings, never your games. Frame rates depend on the game, the hardware and the in-game settings.

| Does | Does not |
|:--|:--|
| Power plan, Game Mode, lighter desktop effects | Promise +XXX FPS |
| Close overlays for the session (opt-in) | Undervolt or overclock beyond the card's limits |
| Measure FPS and frame times (PresentMon) | Download or install updates by itself |
| Save Windows settings before changing them, so Undo can put them back | Touch in-game graphics settings |

- **Session**: choose what is applied before you play: power plan, Game Mode and Game Bar / DVR, desktop visual effects, overlays to close. Optional restore point first.
- **Caches**: scan and clean temporary files and shader / game caches.
- **FPS**: an always-on-top HUD with FPS and frame times from Intel PresentMon, with color presets; CPU / GPU / RAM readings from LibreHardwareMonitor.
- **History**: past sessions, and the undo journal: the Windows settings it saved are put back from there and read again; files deleted by the cleanup do not come back and closed programs are not restarted.
- **Expert pages**: DNS presets and DNS flush; NVIDIA power limit and bounded clock locks through `nvidia-smi`; AMD GPU detection and a shortcut to AMD Software; Windows background services and startup items.
- FR | EN switch, optional update check (a banner when a newer release exists, nothing is downloaded).

SoftTunes runs as administrator (UAC prompt at launch): power plans, services and PresentMon tracing need it.

## Download

Get the latest version from [Releases](https://github.com/MrAurevo/SoftTunes/releases/latest):

- **`SoftTunes-Setup-<version>.exe`**: the installer (recommended). It installs to Program Files (UAC prompt), adds a Start menu shortcut and an uninstaller (Windows Settings › Apps), and installs WebView2 if it is missing. To update, run the newer installer: your settings stay. If you had a version before 2.1.0 (installed per user), the installer tells you to uninstall that older copy from Settings › Apps.

Check the download against the SHA-256 published with the release:

```powershell
Get-FileHash .\SoftTunes-Setup-2.1.0.exe -Algorithm SHA256
```

> [!NOTE]
> **SmartScreen or antivirus warning?** The app is not code-signed, so Windows SmartScreen may warn about an unknown publisher, and an antivirus may flag it by mistake (false positive). Check that the file comes from the [releases](https://github.com/MrAurevo/SoftTunes/releases) and that its SHA-256 matches the one published there, then choose "More info" › "Run anyway". If it does not match, do not run it. Never turn off your antivirus for it: when in doubt, build it from source.

Requirements: Windows 10 or 11, 64-bit; WebView2 Runtime (built into Windows 11, installed by the installer); .NET Framework 4.7.2 or later for the hardware sensors (built into Windows 10 1803+ and Windows 11). Optional: the PawnIO driver for CPU temperatures (`winget install -e --id namazso.PawnIO`).

## Privacy

Everything runs on your PC. Mr-Aurevo-X runs no server for SoftTunes and collects nothing.

- Update check (on by default, can be turned off in About): one HTTPS request to `api.github.com` at startup. GitHub sees your IP address and the app name and version.
- DNS presets change the DNS servers Windows uses, only when you apply one.
- Local files: `%LOCALAPPDATA%\SoftTunes` (settings, logs, sessions, undo journal) and `%LOCALAPPDATA%\Mr-Aurevo-X\user-settings.json` (language, accent, update check). Uninstalling keeps them: delete them to erase everything.

Full details: [PRIVACY.md](PRIVACY.md).

## Build from source

Requirements: Windows 10 / 11 x64, Python 3.13, and Inno Setup 6.3 or later for the installer (`winget install JRSoftware.InnoSetup`).

```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt -r requirements-build.txt
tools\download_lhm.bat
tools\download_presentmon.bat
.venv\Scripts\python -m pytest -q tests
.venv\Scripts\ruff check .
tools\build_opti.bat setup
```

`tools\download_lhm.bat` and `tools\download_presentmon.bat` download LibreHardwareMonitor 0.9.6 and PresentMon 2.3.1 from their GitHub releases and check their SHA-256.

`tools\build_opti.bat` builds `dist\SoftTunes\` with PyInstaller in one-folder mode: `SoftTunes.exe` and an `_internal` folder with the UI, the PowerShell backend and the `bin\` tools. Nothing is unpacked to `%TEMP%` at startup. With `setup` it also builds `dist\SoftTunes-Setup-<version>.exe`, which installs that folder to Program Files, and the portable `dist\SoftTunes.zip` (with `packaging\README.txt`). The version comes from `version.json`; `installer\installer.json` holds the installer settings (never change the AppId).

Run from source: `Lancer.cmd` (UAC prompt).

## Support the project

If SoftTunes is useful to you, you can support the author: https://mraurevo.com/#support. Donations are voluntary, not a license fee, and buy no support, update or right; see [TERMS.md](TERMS.md).

## Security

SoftTunes runs with administrator rights, so security reports matter. Please report vulnerabilities privately: see [SECURITY.md](SECURITY.md).

## Contributing

Issues are welcome (bugs, ideas); pull requests are not accepted. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Disclaimer

> [!IMPORTANT]
> **Provided as is, without warranty of any kind.** You use it at your own risk. To the extent permitted by law, the author is not liable for any damage or loss of data.
>
> **The only official downloads are the [releases of this repository](https://github.com/MrAurevo/SoftTunes/releases).** The author is not responsible for copies, modified versions or downloads offered anywhere else.

## License

SoftTunes is free software under the GNU General Public License, version 3 or later: GPL-3.0-or-later, see [LICENSE](LICENSE) and [NOTICE](NOTICE). Third-party components are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md); name and logo in [TRADEMARK.md](TRADEMARK.md). Version history: [CHANGELOG.md](CHANGELOG.md).

Versions 2.0.8 and earlier were released under the PolyForm Noncommercial License 1.0.0 and stay under that licence.

SoftTunes is provided as is, without warranty of any kind. It changes Windows settings at your own risk; the ones it saves can be put back from the History page.

---

https://mraurevo.com
