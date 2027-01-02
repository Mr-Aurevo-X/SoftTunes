# Changelog

## 2.1.10

- **Update before you apply a session, the visual effects or Game Mode.** In earlier versions, doing so could erase
  Windows settings of yours: dark mode and colours, other Game Bar and capture settings, and the list of games Windows
  keeps for Game Mode. This version stops that. It does not bring back what was already erased: check those settings in
  Windows.
- "Undo" now puts Windows settings back as they were, including the DNS servers you had chosen (not only automatic), and
  says what it could not restore.
- Cleaned files do not come back and closed programs are not restarted. The app's texts now say so.
- A change made with an earlier version can be undone only as far as that version had recorded it.

Windows builds are not code-signed; SmartScreen may warn. Each asset is listed with its SHA-256 in `SHA256SUMS.txt`.

## 2.1.8

- Caches: the Steam shader cache is now found where Steam is really installed, including your other Steam libraries. It
  was almost always shown as empty before. Only folders ending in `steamapps\shadercache` are ever cleaned.
- Caches: the temporary files entry is now translated in English.
- Caches: "Clean" with nothing ticked no longer cleans every cache. Nothing is deleted and a message says so.

Windows builds are not code-signed; SmartScreen may warn. Each asset is listed with its SHA-256 in `SHA256SUMS.txt`.

## 2.1.7

- About shows the project's new address: github.com/MrAurevo/SoftTunes.

Windows builds are not code-signed; SmartScreen may warn. Each asset is listed with its SHA-256 in `SHA256SUMS.txt`.

## 2.1.6

- Security: SoftTunes runs as administrator and is now better protected against interference from other programs on the PC.
- The title bar shows the app name and version.
- The author's name is now shown as Mr-Aurevo.
- Updates: release pages are also accepted from the project's new GitHub home, MrAurevo. Install this version so that the
  button of an update notice keeps opening the release page after the move; earlier versions refuse the new address.

Windows builds are not code-signed; SmartScreen may warn. Each asset is listed with its SHA-256 in `SHA256SUMS.txt`.

## 2.1.5

- New app icon.
- Home subtitle correct at startup, round help button, history messages translated.
- Close button translated.

Windows builds are not code-signed; SmartScreen may warn. Each asset is listed with its SHA-256 in `SHA256SUMS.txt`.

## 2.1.4

- **The first-run notice and the tips now open on top of the page** instead of being pushed into it.
- After you cancel an action, its late result can no longer replace the result of the next one.
- A settings file that cannot be read is no longer replaced when you change the language or an option, which erased
  the settings shared with the other Mr-Aurevo-X apps. The "check for updates" box in About says when a choice cannot
  be saved.

Windows builds are not code-signed; SmartScreen may warn. Each asset is listed with its SHA-256 in `SHA256SUMS.txt`.

## 2.1.3

Security patch release.

- Security: the MSI Afterburner page now opens only over HTTPS; the plain HTTP address was removed from the allowed links.

Windows builds are not code-signed; SmartScreen may warn. Each asset is listed with its SHA-256 in `SHA256SUMS.txt`.

## 2.1.2

Security patch release.

- Security: values shown in the interface are escaped before display, as protection against HTML injection.
- Crypto tips: the dialog now works the same way in every app; the Discord and tips buttons no longer open twice per click; XRP and XLM are shown with no destination tag or memo.
- Build: every Python dependency of the app is now pinned to an exact version.

Windows builds are not code-signed; SmartScreen may warn. Each asset is listed with its SHA-256 in `SHA256SUMS.txt`.

## 2.1.1

- Security: the page can no longer swap the window object the app controls.
- French: Windows features use their official French names (« Mode Jeu », « Assistant de concentration »), and the tips say « Anti-triche » and « Saccades ».
- English: "Copy URL" and "Crypto tips", like the other apps.
- Legal: the in-app terms now say they are governed by Belgian law, like `TERMS.md`; About states the GPL, the source link and the absence of warranty.

Windows builds are not code-signed; SmartScreen may warn. Each asset is listed with its SHA-256 in `SHA256SUMS.txt`.

## 2.1.0

- License changed to GPL-3.0-or-later. Versions 2.0.8 and earlier stay under the PolyForm Noncommercial License 1.0.0.
- Installs to Program Files (one folder, nothing unpacked to `%TEMP%`), with the same AppId and data folder. A copy installed per user by an older version is detected: the installer tells you to uninstall it from Settings › Apps (your settings are kept).
- Undo entries saved by a version before 2.1.0 are no longer replayed: they are unsigned, and the History page now says why (new entries are signed).
- The window engine (WebView2) keeps its working files in `%ProgramData%\Mr-Aurevo-X\SoftTunes\WebView2`, in folders only administrators can change, instead of `%TEMP%` (see PRIVACY.md).
- Security: the elevated host and the PowerShell backend accept only known actions, start system tools from system folders, refuse junctions and links, and expose no host object to the page: the page can only call a fixed list of methods, and system changes always need a confirmation.
- Removed features that were no longer reachable or maintained: app debloat, timer resolution, process priority, game profiles, network TCP tweaks.
- Title bar: the window buttons are no longer covered by the resize edges, maximise follows the real window state, the window keeps its size after a restore, dialogs are centred.
- Everything visible is in French and English, including backend and FPS capture messages.
- Crypto donations: clearer wording (voluntary, not a license fee), XLM marked "no memo" and XRP "no tag"; third-party notices and GPL texts in the app.
- New portable `SoftTunes.zip` next to the installer (the installer is recommended).

## 2.0.8

- The About dialog and header show the real app version; smaller build from a dedicated build environment.

## 2.0.7

- Uninstall and upgrade no longer leave `SoftTunes.exe` behind when SoftTunes is still running as admin; the installer asks you to close it first.

## 2.0.6

- Legal texts resynced; installer kit 1.1.0; exe version resource generated from `version.json`.

## 2.0.5

- Windows installer (Inno Setup) replaces the zip.

## 2.0.4

- Discord and crypto tip dialog (copy addresses).

## 2.0.2

- One-file build.

## 2.0.1

- Runtime-only zip; launch from Downloads fixed (Mark-of-the-Web).

## 2.0.0

- Void Glow UI (confirmations, update banner, title bar); live state for session and NVIDIA settings; About page (legal, local paths, update check opt-out); FPS HUD color presets.
