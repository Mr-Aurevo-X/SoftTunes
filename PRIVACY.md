# Privacy — SoftTunes

Publisher: Mr-Aurevo-X
Product: SoftTunes
Copyright (C) 2026 Mr-Aurevo-X

## 1. No collection

SoftTunes has no server, no account, no analytics and no telemetry. The publisher receives no data from the app.

## 2. What stays on your computer

- Settings, logs, sessions, the undo journal, the FPS overlay layout and the WebView2 cache of the window: `%LOCALAPPDATA%\SoftTunes`.
- Shared preferences of the Mr-Aurevo-X apps (accent color, language, update check on or off): `%LOCALAPPDATA%\Mr-Aurevo-X\user-settings.json`.
- The key that signs the undo journal: `HKLM\SOFTWARE\SoftTunes` (readable by administrators only).
- Frame times (PresentMon), hardware sensors (LibreHardwareMonitor) and `nvidia-smi` readings are read locally and are not sent anywhere.

Uninstalling removes the program and that registry key. Your data folder is kept: delete `%LOCALAPPDATA%\SoftTunes` yourself to remove it.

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
