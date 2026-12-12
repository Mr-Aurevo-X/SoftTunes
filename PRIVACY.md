# Privacy — SoftTunes

Publisher: Mr-Aurevo-X
Product: SoftTunes
Copyright (C) 2026 Mr-Aurevo-X

## 1. No collection

SoftTunes has no server, no account, no analytics and no telemetry. The publisher receives no data from the app.

## 2. What stays on your computer

- Settings, logs, sessions, the undo journal and the FPS overlay layout: `%LOCALAPPDATA%\SoftTunes`.
- Shared preferences of the Mr-Aurevo-X apps (accent color, language, update check on or off): `%LOCALAPPDATA%\Mr-Aurevo-X\user-settings.json`.
- The key that signs the undo journal: `HKLM\SOFTWARE\SoftTunes` (readable by administrators only).
- The WebView2 folder of the window: `%ProgramData%\Mr-Aurevo-X\SoftTunes\WebView2\<your Windows account ID>` when SoftTunes runs as administrator (always, once installed), in folders only administrators can change; `%LOCALAPPDATA%\SoftTunes\WebView2` otherwise. It holds the window engine's working files; it runs in private mode, so no browsing data is kept there.
- Frame times (PresentMon), hardware sensors (LibreHardwareMonitor) and `nvidia-smi` readings are read locally and are not sent anywhere.

Uninstalling removes the program and that registry key. Your data folders are kept: to erase everything, delete `%LOCALAPPDATA%\SoftTunes` and `%ProgramData%\Mr-Aurevo-X\SoftTunes` (administrator rights needed), and `user-settings.json` if no other Mr-Aurevo-X app uses it.

## 3. Network

| When | Where | What is sent |
|------|-------|--------------|
| At startup, if the update check is on (About → can be turned off) | `api.github.com` | A request for the latest release of `Mr-Aurevo-X/SoftTunes`, with the user agent `SoftTunes/<version>` |
| You click a link (Discord, MSI Afterburner, AMD drivers, GitHub) | `discord.com`, `www.msi.com`, `www.amd.com`, `github.com` | Opened in your browser, under that site's privacy policy |
| You pick a DNS preset | Cloudflare (`1.1.1.1`), Google (`8.8.8.8`) or Quad9 (`9.9.9.9`) | Windows then sends your DNS queries to that provider |

Crypto addresses are copied to your clipboard; nothing is sent.

Building from source also downloads PresentMon and LibreHardwareMonitor from `github.com` (checked by SHA-256).

## 4. Contact

Issues: https://github.com/Mr-Aurevo-X/SoftTunes/issues
Security: see `SECURITY.md`.
