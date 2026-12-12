# Confidentialité — SoftTunes

Éditeur : Mr-Aurevo-X
Produit : SoftTunes
Copyright (C) 2026 Mr-Aurevo-X

## 1. Aucune collecte

SoftTunes n'a ni serveur, ni compte, ni statistiques d'usage, ni télémétrie. L'éditeur ne reçoit aucune donnée de l'application.

## 2. Ce qui reste sur votre ordinateur

- Réglages, journaux, sessions, journal d'annulation et disposition de l'overlay FPS : `%LOCALAPPDATA%\SoftTunes`.
- Préférences communes des apps Mr-Aurevo-X (couleur, langue, vérification des mises à jour) : `%LOCALAPPDATA%\Mr-Aurevo-X\user-settings.json`.
- La clé qui signe le journal d'annulation : `HKLM\SOFTWARE\SoftTunes` (lisible par les administrateurs seulement).
- Le dossier WebView2 de la fenêtre : `%ProgramData%\Mr-Aurevo-X\SoftTunes\WebView2\<identifiant de votre compte Windows>` quand SoftTunes tourne en administrateur (toujours, une fois installé), dans des dossiers que seuls les administrateurs peuvent modifier ; `%LOCALAPPDATA%\SoftTunes\WebView2` sinon. Il contient les fichiers de travail du moteur de la fenêtre ; il tourne en mode privé, aucune donnée de navigation n'y est gardée.
- Les temps d'image (PresentMon), les capteurs (LibreHardwareMonitor) et les lectures de `nvidia-smi` sont lus localement et ne sont envoyés nulle part.

La désinstallation supprime le programme et cette clé de registre. Vos dossiers de données sont conservés : pour tout effacer, supprimez `%LOCALAPPDATA%\SoftTunes` et `%ProgramData%\Mr-Aurevo-X\SoftTunes` (droits administrateur nécessaires), et `user-settings.json` si aucune autre app Mr-Aurevo-X ne s'en sert.

## 3. Réseau

| Quand | Où | Ce qui est envoyé |
|------|-------|--------------|
| Au démarrage, si la vérification des mises à jour est activée (désactivable dans À propos) | `api.github.com` | Une demande de la dernière version de `Mr-Aurevo-X/SoftTunes`, avec l'agent `SoftTunes/<version>` |
| Vous cliquez sur un lien (Discord, MSI Afterburner, pilotes AMD, GitHub) | `discord.com`, `www.msi.com`, `www.amd.com`, `github.com` | Ouvert dans votre navigateur, selon la politique de confidentialité du site |
| Vous choisissez un préréglage DNS | Cloudflare (`1.1.1.1`), Google (`8.8.8.8`) ou Quad9 (`9.9.9.9`) | Windows envoie ensuite vos requêtes DNS à ce fournisseur |

Les adresses crypto sont copiées dans votre presse-papiers ; rien n'est envoyé.

La compilation depuis le code source télécharge aussi PresentMon et LibreHardwareMonitor depuis `github.com` (vérifiés par SHA-256).

## 4. Contact

Issues : https://github.com/Mr-Aurevo-X/SoftTunes/issues
Sécurité : voir `SECURITY.md`.
