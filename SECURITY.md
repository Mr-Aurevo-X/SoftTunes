# Security policy — SoftTunes

## Supported versions

Only the latest release on https://github.com/Mr-Aurevo-X/SoftTunes/releases
gets security fixes. Older versions and modified builds are not covered.

## Reporting a vulnerability

Please report privately through GitHub: **Security › Report a vulnerability**
on this repository (private vulnerability reporting). Do not post exploit
details in a public issue. You will get an answer on a best-effort basis:
this is a one-person project, without a bug bounty.

## Scope

SoftTunes runs **as administrator** and changes Windows settings. In scope:

- anything that lets a non-elevated program or a web page run code, read or
  write files, change settings or start programs with SoftTunes' admin rights;
- the WebView bridge (`host/opti_host.py`, `host/webview_guard.py`) and the
  local UI (`ui/`): script injection, navigation outside the bundled UI;
- the PowerShell backend (`api/`, `modules/`): the requests it accepts, the
  undo journal, the files and registry keys it writes;
- the update check (`host/release_notice.py`) and the installer.

Out of scope: vulnerabilities of PresentMon, LibreHardwareMonitor, PawnIO,
`nvidia-smi`, WebView2 or Windows themselves (report them upstream), a
computer that is already compromised, the expected effect of a setting you
chose to change, and SmartScreen warnings on the unsigned binaries.

## Design notes

- No server, no account, no telemetry. The only automatic network request is
  the optional update check to `api.github.com` (see PRIVACY.md).
- The build is one folder (PyInstaller onedir), never a one-file exe that
  unpacks itself to `%TEMP%`. The installer always puts it in Program Files,
  which only an administrator can change. WebView2 drops the admin rights of
  its own processes, so its profile cannot live there: elevated, it goes to
  `%ProgramData%\Mr-Aurevo-X\SoftTunes\WebView2\<your SID>`. SoftTunes creates
  each folder on the way with rights only SYSTEM and administrators can change
  and refuses to start if one is a link or is owned by anyone else. A folder
  your own account created there first (any program can, in `%ProgramData%`)
  is taken over instead: opened without following a link, it gets
  administrators as owner, is set aside (`<name>.old-…`) and a new one is made. Only the last
  folder lets your account write inside it, for WebView2. SoftTunes never
  writes or deletes inside it (pywebview's cleanup on close is turned off).
  Never `%TEMP%`.
- The installer's "Launch SoftTunes" box starts it as the user who ran the
  setup, not with the setup's admin token; SoftTunes then asks for UAC itself.
- The portable zip is for people who cannot use the installer: the folder
  where it is extracted can usually be changed by any program of the session,
  which could then act with SoftTunes' admin rights. Use the installer.
- PowerShell and the tools it calls (`powercfg`, `nvidia-smi`…) are started
  from system folders asked from Windows, with modules from System32 only.
  Requests go to PowerShell over stdin, never through temporary files.
- The undo journal sits in the user's data folder; each entry is signed with
  a key only administrators can read, and an unsigned entry is never replayed.
- Admin writes and deletions in user folders refuse junctions and links.
- Links open through the user's shell, without the admin token.
