[Français](README.md) · [English](README.en.md)

# SoftTunes

Préparation de session Windows **indépendante** et **gratuite** (**v2.0.5**, nom produit **SoftTunes**). Ce n’est **pas** un « booster FPS +500 ».

![SoftTunes Accueil — Void Glow](docs/softtunes-v2-accueil.png)

## Important

> **SoftTunes ne promet aucun gain de FPS.** Ce n’est pas un « booster +500 FPS ». L’app prépare Windows pour une session (plan d’alimentation, Game Mode, bureau allégé, overlays) et **mesure** le FPS via PresentMon. Toute variation de frames dépend du jeu, du matériel et de vos réglages in-game.

| Fait | Ne fait pas |
|------|-------------|
| Plan perf, Game Mode, visuel bureau | Garantir +XXX FPS |
| Fermer overlays (opt-in) | Remplacer GPU / undervolt sérieux |
| Mesurer FPS / frametime | Téléchargement auto de mises à jour |
| Undo / sessions | Optimiser les graphismes in-game |

Éditeur : Mr-Aurevo-X (copyright). SoftTunes **n’appartient pas** à la suite PC Command.

> Dépôt GitHub : **`Mr-Aurevo-X/SoftTunes`**. Latest : [v2.0.5](https://github.com/Mr-Aurevo-X/SoftTunes/releases/tag/v2.0.5). Installeur : `SoftTunes-Setup-2.0.5.exe`.

La release = **`SoftTunes-Setup-2.0.5.exe`** : installation sans droits admin dans `%LOCALAPPDATA%\Programs\SoftTunes\`, raccourci menu Démarrer, désinstallation via Paramètres → Applications. Mise à jour : relance le nouveau setup (tes réglages restent).

### v2.0.5

- Installeur Windows (Inno Setup) à la place du zip
- Textes légaux : nom du produit corrigé (SoftTunes)

### v2.0.4

- Discord + modal dons crypto (copie d’adresses) — plus PayPal / Revolut

### v2.0.2

- Zip **onefile** comme les hubs (un exe, plus de dossier `_internal` / `host` / `api`)

### v2.0.1

- Zip runtime only (plus de dump `host` / `tools` / `docs`)
- Lancement depuis Downloads : plus de crash pythonnet (Mark of the Web)

### v2.0.0

- UI **Void Glow** (confirmations, banner maj, chrome)
- Session / NVIDIA : feedback d’état réel (power, PL, Soft OC)
- À propos SoftTunes (legal, chemins locaux, maj GitHub opt-out)
- HUD FPS : presets couleur (Void Glow + fluo)

- Prépare Windows pour une **session de jeu** (plan d’alimentation, Game Mode, overlays Xbox, caches)
- Mesure le FPS réel via **PresentMon** (overlay HUD) — sans garantir un gain de frames
- Soft OC **NVIDIA uniquement** → verrous horloge bornés (pas d’undervolt)
- 100 % local — aucune collecte
- Si une release GitHub est plus récente : notification in-app + bouton vers la page (pas de téléchargement auto)

## Emplacement (Dev Central Tree)

| Chemin | Rôle |
|--------|------|
| **`Dev Central Tree\03_Standalones\Opti\`** (clone local) | Clone Git de [Mr-Aurevo-X/SoftTunes](https://github.com/Mr-Aurevo-X/SoftTunes) — **source of truth** pour éditer, build, commit/push |
| **`Dev Central Tree\builds\Opti\`** | Distribution / setup (`OptiSetup.exe`, copies runtime) |

**Ship :** `SoftTunes.zip` sur les [Releases SoftTunes](https://github.com/Mr-Aurevo-X/SoftTunes/releases).

## Où s’installe

| Mode | Emplacement |
|------|-------------|
| **Installer** (`OptiSetup.exe` / setup) | `%LOCALAPPDATA%\Programs\SoftTunes` — `SoftTunes.exe` |
| **Portable** (`SoftTunes.zip`) | Extraire `SoftTunes.exe` où tu veux (comme un hub) |
| **Données** (sessions, undo, réglages) | `%LOCALAPPDATA%\SoftTunes` |
| **Dev (sources)** | Clone `03_Standalones\Opti\` + `Lancer.cmd` |

Anciens chemins `%LOCALAPPDATA%\Programs\Opti`, `OptiBy-Mr-Aurevo-X`, `%LOCALAPPDATA%\Opti` : encore détectés au premier lancement (migration des données vers SoftTunes si besoin).

## Lancer

- Portable / install : lancez l’exe depuis le dossier d’installation ci-dessus
- Dev : `Lancer.cmd` à la racine du clone local

Windows peut afficher « potentiellement dangereux » : les binaires ne sont pas signés Authenticode (pas de certificat éditeur payant). C’est un avertissement de réputation SmartScreen, pas un verdict antivirus.

Dev :

```powershell
cd "C:\Users\aurel\Documents\Dev Central Tree\03_Standalones\Opti"
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\Lancer.cmd
```

## Build

```bat
tools\build_opti.bat
tools\build_setup.bat
```

## Sync GitHub

Les mises à jour se prennent **manuellement** (clone GitHub ou zip de release). L’app peut afficher une notification si GitHub Latest est plus récent.

## Soutien

Coups de pouce volontaires (SoftTunes reste gratuit) :

[![Discord](https://img.shields.io/badge/Discord-Mr--Aurevo--X-5865F2?style=for-the-badge&logo=discord&logoColor=white&labelColor=050807)](https://discord.com/users/406891052516114442)
[![Crypto](https://img.shields.io/badge/Crypto-dons_·_tips-f7931a?style=for-the-badge&logo=bitcoin&logoColor=050807&labelColor=050807)](https://github.com/Mr-Aurevo-X#user-content-support)

---

Rêvée par **Mr-Aurevo-X**. Cursor a réalisé le rêve.
