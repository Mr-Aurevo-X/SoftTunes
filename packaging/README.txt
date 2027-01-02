SoftTunes - Mr-Aurevo
=======================

Windows 10 or 11, 64-bit. Easiest: SoftTunes-Setup-<version>.exe (installer,
handles WebView2, installs to Program Files). Zip version: extract the whole
SoftTunes folder, install the prerequisites below, run SoftTunes.exe and
accept the admin prompt (UAC). Keep the _internal folder next to
SoftTunes.exe.

Security: prefer the installer. SoftTunes runs as administrator, and the
folder where you extract this zip can usually be changed by any program of
your session, which could then act with those rights. Program Files cannot.

Prerequisites (PowerShell)
--------------------------

WebView2 (usually already on Windows 11):

    winget install -e --id Microsoft.EdgeWebView2Runtime

.NET Framework 4.7.2 or later (already on Windows 10 1803+ and Windows 11),
for the hardware sensors.

PawnIO (optional: CPU temperatures through LibreHardwareMonitor):

    winget install -e --id namazso.PawnIO

SoftTunes changes Windows settings (power plan, Game Mode, services, startup
items, DNS, NVIDIA limits). The History page puts saved settings back; files
deleted by the cleanup do not come back and closed programs are not
restarted. It promises no FPS gain.

Source code, help and releases: https://github.com/MrAurevo/SoftTunes

License: GNU GPL v3.0 or later (LICENSE). Provided as is, without warranty:
system settings are changed at your own risk.
Third-party licenses: THIRD_PARTY_NOTICES.md. Notice: NOTICE.

---

Français : préférez l'installateur SoftTunes-Setup-<version>.exe. SoftTunes
tourne en administrateur ; le dossier où vous extrayez ce zip peut en général
être modifié par n'importe quel programme de votre session, qui agirait alors
avec ces droits. Program Files ne le peut pas. Logiciel fourni tel quel, sans
garantie : les réglages système sont modifiés à vos risques.
