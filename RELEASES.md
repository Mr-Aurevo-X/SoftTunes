# Release channels

SoftTunes ships through the GitHub Releases of this repository:

**https://github.com/Mr-Aurevo-X/SoftTunes/releases**

Each release carries:

| Asset | What it is |
|:--|:--|
| `SoftTunes-Setup-<version>.exe` | **Recommended.** Inno Setup installer: installs to Program Files, Start-menu shortcut, uninstaller. The app is a self-contained build (PyInstaller, one folder): no Python install needed. |
| `SoftTunes.zip` | Portable version: the same `SoftTunes` folder. SoftTunes runs as administrator and an extracted folder can usually be changed by any program of your session: prefer the installer. |
| `SHA256SUMS.txt` | The SHA-256 checksum of every other file of the release. |

Updates are never installed silently: when the optional version check finds a newer release, the app tells you and you choose what to do.

## Checking a download

Compare the installer's checksum with its line in `SHA256SUMS.txt`:

```powershell
Get-FileHash .\<installer>.exe -Algorithm SHA256
```

The two values must match. If they do not, delete the file and download it again from the release
page.

## Stable

Production tags (`vX.Y.Z`) on the default branch. GitHub "Latest" non-prerelease. Use this unless you are testing.

## Beta

Prerelease tags named `*-beta.*` (GitHub prerelease flag). Expect breakage. Not for daily machines.

## Nightly / Dev

Convention only: `nightly-YYYYMMDD`. There is no automated nightly build: build from source to test the latest code.

## Isolation

Keep the installer of a known-good version and use Windows Sandbox when you want the app to outlive host OS churn. See `ISOLATION.md`.
