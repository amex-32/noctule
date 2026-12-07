# Installer Noctule sur Windows

Statut : **Disponible**. Windows est le système testé en local par l'auteur (tests automatiques et vérification visuelle). Les commandes de ce guide viennent des scripts du dépôt (`Installer.cmd`, `install.ps1`, `launcher/Noctule.bat`).

Sommaire : [1. Télécharger](#1-télécharger-noctule) · [2. Version](#2-choisir-la-bonne-version) · [3. Prérequis](#3-vérifier-les-prérequis) · [4. Python](#4-installer-python-et-git-si-nécessaire) · [5. Dépendances](#5-installer-les-dépendances) · [6. Installateur](#6-lancer-linstallateur-officiel) · [7. Démarrer](#7-démarrer-noctule) · [8. Première configuration](#8-première-configuration) · [9. Outils OSINT](#9-configurer-les-outils-osint) · [10. IA locale](#10-installer-lia-locale-facultatif) · [11. Modèle](#11-télécharger-un-modèle-ia) · [12. Premier test](#12-premier-test) · [Avertissements Windows](#avertissements-windows-smartscreen) · [Depuis les sources](#installation-depuis-les-sources-utilisateurs-avancés)

## 1. Télécharger Noctule

Noctule est sur GitHub : <https://github.com/amex-32/noctule>. Aucune version publiée (« release ») n'existe pour le moment : on télécharge la branche `windows`, qui ne contient que les fichiers utiles à Windows.

- **Avec Git** (recommandé, permet de mettre à jour avec `git pull`) :
  ```bat
  git clone -b windows https://github.com/amex-32/noctule noctule
  ```
- **Sans Git** : sur la page GitHub, choisir la branche `windows`, puis **Code** > **Download ZIP**, et extraire l'archive. Git reste nécessaire à l'étape 6 (l'installateur clone les outils OSINT).

## 2. Choisir la bonne version

| Branche | Pour |
|---|---|
| `windows` | Windows (ce guide) |
| `mac`, `linux` | autres systèmes, voir [macOS](macos.md) et [Linux](linux.md) |
| `main` | tout le code, pour développeurs |

Prendre `windows`. Le fichier `VERSION` à la racine indique la version en cours (actuellement `3.0.0-dev` : version de développement).

## 3. Vérifier les prérequis

| Élément | Obligatoire | Détail |
|---|---|---|
| Windows | oui | seule la version Windows 11 est vérifiée par l'auteur |
| Python 3.12 avec Tkinter | oui | Python 3.12 est la version testée ; Tkinter est inclus dans l'installateur officiel de python.org |
| Git | oui, pour l'installateur | `git` doit être dans le `PATH` |
| Connexion Internet | oui pendant l'installation | clone des outils, dépendances |
| Espace disque | environ quelques Go pour les outils, plus la taille du modèle IA si utilisé | non mesuré précisément |
| Nmap | facultatif | installateur officiel sur <https://nmap.org/download.html> (droits administrateur, Npcap compris), pour l'outil Nmap. `winget` ne propose que la 7.80 de 2019, trop ancienne pour le Npcap actuel |
| Tor Browser sur le Bureau | facultatif | pour les outils dark web (`%USERPROFILE%\Desktop\Tor Browser`) ou un proxy Tor sur le port 9050 |
| ngrok | facultatif | compte ngrok requis, non automatisé |

Matériel pour l'IA locale : voir [IA locale](local-ai.md#quel-matériel). Sans IA, aucun matériel particulier.

Vérifier dans une invite de commandes :

```bat
python --version
git --version
```

## 4. Installer Python et Git si nécessaire

- Python : télécharger Python 3.12 sur <https://www.python.org/downloads/>. Dans l'installateur, cocher **Add python.exe to PATH**, puis installer (l'option par défaut inclut Tkinter).
- Git : <https://git-scm.com/download/win>.

Fermer puis rouvrir l'invite de commandes, puis relancer les deux commandes de vérification. Si `python` est introuvable, voir la [FAQ](../FAQ.md#python-est-introuvable).

## 5. Installer les dépendances

La seule dépendance de Noctule est `reportlab` (rapports PDF), listée dans `requirements.txt`. L'installateur de l'étape 6 l'installe lui-même. Pour le faire à la main :

```bat
python -m pip install -r requirements.txt
```

Les dépendances de chaque outil OSINT sont installées par l'installateur (ou par le bouton « Installer les dépendances » de Noctule).

## 6. Lancer l'installateur officiel

Dans le dossier de Noctule, **double-cliquer sur `Installer.cmd`**. Il exécute `install.ps1` et laisse la fenêtre ouverte à la fin.

Ce qu'il fait :
- clone chaque outil dans le bon dossier de `Tools/` ;
- installe ses dépendances Python (`requirements.txt`, sinon `pip install .`) ;
- télécharge les exécutables Windows de PhoneInfoga et xurlfind3r dans `bin/` ;
- télécharge le paquet de la dernière release de Consensus dans `Tools/Consensus/` ;
- saute les outils déjà présents : il peut être relancé sans risque ;
- propose un raccourci « Noctule » sur le Bureau, avec le logo de l'application.

Depuis une invite de commandes, un seul outil : `powershell -ExecutionPolicy Bypass -File install.ps1 -Only sherlock` (supprimer d'abord son dossier dans `Tools/` pour un nouveau clone). L'option `-ExecutionPolicy Bypass` ne s'applique qu'à cette commande ; elle ne change aucun réglage de sécurité de Windows.

Certains outils peuvent échouer (réseau, outil tiers qui a changé). L'installateur affiche alors « Échecs : » avec leur nom, et on peut le relancer.

## 7. Démarrer Noctule

- Raccourci « Noctule » du Bureau (s'il a été créé), ou
- double-clic sur `launcher\Noctule.bat` (lance `pythonw osint_launcher.py`, sans fenêtre noire).

## 8. Première configuration

Au premier lancement, un guide en 3 étapes s'affiche (rouvrable depuis le tableau de bord, bouton « Guide de démarrage »).

Les clés API et réglages vont dans `launcher\config.ini` (local, jamais publié). Pour le créer :

```bat
copy launcher\config.example.ini launcher\config.ini
```

Puis page **Paramètres** : clés Have I Been Pwned et Shodan (facultatives), assistant IA. Les clés ne s'affichent jamais en clair. Le `sessionid` Instagram (outils Toutatis et yesitsme) se renseigne dans `config.ini`, section `[instagram]` (compte secondaire conseillé). Ne jamais publier ce fichier.

## 9. Configurer les outils OSINT

Page **Outils** : état de chaque outil (installé, absent, système), version, installation des dépendances. Les outils sont des projets tiers clonés dans `Tools/` ; la liste est dans le [README](../../README.md#outils-intégrés). Certains outils dark web demandent une configuration manuelle (voir leur propre README).

## 10. Installer l'IA locale (facultatif)

L'IA est **désactivée par défaut** et Noctule fonctionne sans. Pour une IA qui reste sur votre PC : page **IA locale**, bouton **Installer Ollama**. Noctule télécharge l'installateur officiel, vérifie sa signature, puis le lance (pas de droits administrateur). Détails : [IA locale](local-ai.md).

## 11. Télécharger un modèle IA

Page **IA locale** : le modèle conseillé selon votre matériel est marqué ★. Sélectionner > **Télécharger** > confirmer (taille, licence, espace disque). Tailles de 2 à 17 Go selon le modèle. Le téléchargement demande Internet.

## 12. Premier test

Suivre le [démarrage rapide](../QUICKSTART.md) : créer une investigation sur une cible qui vous appartient ou que vous avez le droit d'étudier, lancer un outil, regarder le graphe, générer un rapport.

## Avertissements Windows (SmartScreen)

Noctule n'est pas signé numériquement. Les fichiers `Installer.cmd` et `Noctule.bat` sont des scripts texte que vous pouvez ouvrir et lire dans le Bloc-notes avant de les lancer. Selon la façon dont vous les avez téléchargés, Windows peut afficher :

- **« Windows a protégé votre ordinateur » (SmartScreen)** : l'éditeur est inconnu. Vérifier que vous avez bien téléchargé depuis <https://github.com/amex-32/noctule>, lire le script si vous le souhaitez, puis seulement si vous faites confiance à la source : **Informations complémentaires** > **Exécuter quand même**. Ne désactivez pas SmartScreen ni l'antivirus pour installer Noctule.
- **Un antivirus signale un outil OSINT** : certains outils tiers (scanners, Nmap, outils dark web) sont parfois détectés comme suspects par leur nature. Vérifiez leur dépôt d'origine ; Noctule n'a pas besoin que vous désactiviez la protection.
- **Pare-feu Windows** : peut demander l'autorisation lors du démarrage d'Ollama ou de Tor ; autorisez seulement les réseaux privés/locaux si possible, Noctule parle à Ollama sur `localhost`.

Ce comportement n'a pas été reproduit sur toutes les configurations : les messages exacts varient selon la version de Windows.

## Installation depuis les sources (utilisateurs avancés)

```bat
git clone https://github.com/amex-32/noctule noctule
cd noctule
python -m pip install -r requirements.txt
python launcher\osint_launcher.py
```

Les outils OSINT se clonent ensuite avec `Installer.cmd` (ou `powershell -ExecutionPolicy Bypass -File install.ps1`). Sur `main`, tous les fichiers de tous les systèmes sont présents. Lancer les tests :

```bat
cd launcher
python run_tests.py
```

Mise à jour, sauvegarde et désinstallation : [FAQ](../FAQ.md#comment-mettre-noctule-à-jour).
