# Télécharger

**Ce que vous allez faire :** installer StatFlow Studio sur Windows. **Durée :** 2 minutes.

| Fichier | Pour qui |
|---|---|
| [**StatFlow-Studio-Setup-x64.exe**](https://github.com/azzazrachid/statflow-studio/releases/latest/download/StatFlow-Studio-Setup-x64.exe) | La plupart des gens. S'installe pour votre compte uniquement — **aucun droit d'administrateur nécessaire**. |
| Zip portable (`StatFlow-Studio_<version>_x64-portable.zip`) | Ordinateurs d'université ou d'entreprise où vous ne pouvez rien installer. Décompressez puis double-cliquez sur `StatFlow Studio.exe`. |
| MSI (`StatFlow-Studio_<version>_x64_en-US.msi`) | Administrateurs informatiques (déploiement géré). |

Tous les fichiers sont sur la [page des versions](https://github.com/azzazrachid/statflow-studio/releases).

## Configuration requise
- Windows 10 ou 11, 64 bits ; 4 Go de RAM (8 Go conseillés) ; environ 300 Mo d'espace disque.
- Microsoft Edge WebView2 — déjà présent dans Windows 11 et dans Windows 10 à jour. L'installateur l'ajoute
  s'il manque (connexion internet nécessaire seulement dans ce cas).
- Ni Python, ni R, ni connexion internet ne sont nécessaires pour utiliser StatFlow.

## « Windows a protégé votre ordinateur » (SmartScreen)
L'installateur n'est pas encore signé numériquement. En attendant, Windows peut afficher une fenêtre bleue
SmartScreen :

1. Cliquez sur **Informations complémentaires**.
2. Vérifiez que l'éditeur indiqué est *Éditeur inconnu* et que le nom du fichier est celui que vous avez
   téléchargé.
3. Cliquez sur **Exécuter quand même**.

## Mises à jour
Ouvrez la palette de commandes (**Ctrl+K**) et choisissez **Rechercher des mises à jour**, ou activez
*Vérifier au démarrage de StatFlow* dans cette fenêtre (désactivé par défaut). StatFlow affiche les
nouveautés et n'installe la mise à jour qu'après un clic sur **Installer et redémarrer** ; chaque mise à
jour est d'abord vérifiée avec la signature de StatFlow. Enregistrez votre projet avant d'installer. Le zip
portable et le MSI ne se mettent pas à jour automatiquement : téléchargez la nouvelle version.

## Vérifier le téléchargement (facultatif)
Chaque version contient `SHA256SUMS.txt`. Dans PowerShell :
```powershell
Get-FileHash .\StatFlow-Studio-Setup-x64.exe -Algorithm SHA256
```
La valeur doit être identique à la ligne du même fichier dans `SHA256SUMS.txt`.

## Désinstaller
*Paramètres → Applications → StatFlow Studio → Désinstaller*. Vos projets (fichiers `.sflow`) ne sont
jamais supprimés.

## macOS et Linux
Pas encore de paquet. Vous pouvez lancer StatFlow depuis le code source
([installation pour développeurs](../developer/setup.md), en anglais).
