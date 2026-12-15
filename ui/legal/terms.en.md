# Terms of use — SoftTunes

Publisher: Mr-Aurevo-X
Product: SoftTunes
Copyright (C) 2026 Mr-Aurevo-X

## 1. License

SoftTunes is free software under the GNU General Public License v3.0 or later (`LICENSE`). You may use, study, change and share it under that license. These terms describe how the official builds work; they add no restriction to the GPL.

Source code and official builds: https://github.com/Mr-Aurevo-X/SoftTunes (installer `SoftTunes-Setup-<version>.exe`).

Versions published before 2.1.0 stay under the PolyForm Noncommercial License 1.0.0 they were released with.

## 2. No warranty

THE SOFTWARE IS PROVIDED AS IS, WITHOUT WARRANTY OF ANY KIND (GPL sections 15 and 16).

SoftTunes changes Windows settings when you ask it to: power plan, Game Mode and Game Bar, visual effects, services, startup entries, DNS servers, cache cleanup, and the power and clock limits of an NVIDIA graphics card (through `nvidia-smi`). These changes can make a system slower, less stable or unable to start a program. Results depend on your hardware, drivers and Windows version; SoftTunes promises no FPS gain. You apply every change at your own risk. Create a restore point first (SoftTunes offers one) and keep your own backups.

The undo journal restores what SoftTunes saved before a change. Some changes cannot be fully undone (for example programs closed during a session, or cache files deleted).

## 3. No updates guaranteed

The publisher has no obligation to ship future versions, fixes or maintenance. SoftTunes never downloads or installs anything by itself. If the option is on, it says when a newer GitHub release exists and links to its page. You install a newer build yourself.

## 4. Administrator rights

SoftTunes runs as administrator: most of its changes need it, and so does PresentMon to read frame times. Actions that change the system ask for a confirmation first.

Official builds are not Authenticode-signed. Windows SmartScreen may warn about them. That is a reputation warning, not an antivirus verdict. Each release lists the SHA-256 of its files so you can check a download.

## 5. Optional support

Discord and crypto donations are voluntary. A donation is not a license fee: it buys no support, no update and no right. Crypto transactions cannot be reversed, so there is no refund. Check the address and the network before you send anything.

## 6. Contributions

Issues (bugs, ideas) are welcome on GitHub. Pull requests are not accepted. Security issues: private report, see `SECURITY.md`.

## 7. Governing law

Belgian law, subject to the mandatory rules of your country. Nothing in these terms limits the rights the GPL gives you.
