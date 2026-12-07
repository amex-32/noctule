# Installer Noctule sur Linux

Statut : **Non vérifié en local**. L'auteur n'a pas de machine Linux : le code est testé sur Linux uniquement par l'intégration continue (`.github/workflows/tests.yml`, Ubuntu, Python 3.12, écran virtuel `xvfb`), dont le premier passage est en cours de confirmation. L'installateur `install.sh` n'a jamais été exécuté sur Linux par l'auteur : sa syntaxe est vérifiée (`bash -n`), pas son déroulement complet. Ce guide décrit ce que font les scripts ; signalez les écarts.

## Distributions prises en charge

| Distribution | Statut |
|---|---|
| Ubuntu (version récente, celle de la CI) | tests unitaires via CI ; installation non vérifiée |
| Debian | commandes `apt` identiques à Ubuntu, **non vérifié** |
| Autres (Fedora, Arch, openSUSE...) | **non vérifié**. `install.sh` n'utilise que `bash`, `git`, `curl`, `python3`, donc cela peut fonctionner ; installez les paquets équivalents avec le gestionnaire de votre distribution |

Noctule n'est pas annoncé comme compatible avec toutes les distributions.

## Prérequis

| Élément | Obligatoire | Détail |
|---|---|---|
| Python 3.12 (3.x récent) avec Tkinter | oui | paquet `python3-tk` ; Python 3.12 est la version testée |
| `git`, `curl`, `python3` | oui | utilisés par `install.sh` (il s'arrête s'ils manquent) |
| `pip` | oui | `python3 -m pip` |
| Environnement graphique (X11 ou Wayland avec XWayland) | oui | Noctule est une application de bureau |
| `nmap`, `tor` | facultatifs | outils Nmap et dark web (binaire `tor` dans le `PATH`) |
| Terminal graphique | facultatif | `x-terminal-emulator`, `gnome-terminal`, `konsole` ou `xterm` pour les outils interactifs |

## Installation

Les commandes d'**installation** (une seule fois) :

```sh
# 1. dépendances système (Debian / Ubuntu ; droits administrateur)
sudo apt update
sudo apt install git curl python3-tk python3-pip python3-venv nmap tor

# 2. télécharger Noctule (branche linux)
git clone -b linux https://github.com/amex-32/noctule noctule
cd noctule

# 3. installer les outils OSINT
./install.sh                         # tout
./install.sh --only sherlock,holehe  # ou seulement certains outils (-o, --only)

# 4. réglages (facultatif : clés API, assistant IA)
cp launcher/config.example.ini launcher/config.ini
```

`install.sh` :
- installe `reportlab` (`python3 -m pip install -r requirements.txt`) ;
- clone chaque outil dans `Tools/` et installe ses dépendances Python ;
- télécharge les binaires PhoneInfoga et xurlfind3r de leur release Linux ;
- ajoute « Noctule » au menu des applications (`~/.local/share/applications/noctule.desktop`) ;
- propose un raccourci sur le Bureau (question posée seulement dans un terminal) ;
- saute les outils déjà présents : il peut être relancé.

### Permissions

- `sudo` n'est nécessaire que pour `apt install`. **Ne lancez pas `install.sh` avec `sudo`** : il écrit dans votre dossier personnel.
- Si une archive ZIP a fait perdre le droit d'exécution : `chmod +x install.sh launcher/noctule.sh`.
- Un fichier `.desktop` du Bureau peut demander « Autoriser le lancement » (clic droit). Sur GNOME et XFCE (Kali, Xubuntu), `install.sh` essaie de le marquer comme approuvé.

### Python géré par le système

Sur Debian, Ubuntu, Kali, Arch et leurs dérivés récents, `pip` refuse d'installer dans le Python du système (erreur `externally-managed-environment`, PEP 668). `install.sh` le détecte et crée tout seul un environnement virtuel `.venv` à la racine du projet (avec les paquets du système, dont Tkinter). Toutes les dépendances y sont installées. Il faut seulement le paquet `python3-venv` :

```sh
sudo apt install python3-venv
./install.sh
```

Le lanceur du menu (`noctule.sh`) utilise `.venv` s'il existe, sinon `python3` du système. Pour lancer Noctule à la main avec le même Python : `.venv/bin/python3 launcher/osint_launcher.py`.

Si Noctule ne s'ouvre pas depuis le menu ou le Bureau (pas de terminal, donc pas de message), les erreurs de démarrage sont dans `launcher/noctule.log`.

## Démarrer Noctule (utilisation normale)

- Menu des applications > **Noctule**, ou
- `./launcher/noctule.sh` (lance `osint_launcher.py` avec le Python de `.venv` s'il existe, sinon `python3`).

## Outils OSINT

Page **Outils** de Noctule : état, version, installation des dépendances. Liste des outils : [README](../../README.md#outils-intégrés). Pour dark web : `tor` dans le `PATH` (`sudo apt install tor`) ou un proxy Tor sur le port 9050.

## Ollama et IA locale (facultatif)

L'IA est désactivée par défaut. Depuis la page **IA locale**, « Installer Ollama » ouvre un terminal avec la commande officielle :

```sh
curl -fsSL https://ollama.com/install.sh | sh
```

Ce script officiel installe un service système et demande votre mot de passe administrateur (`sudo`). Noctule ne l'exécute qu'après votre confirmation. Si vous préférez, installez Ollama vous-même depuis <https://ollama.com/download>, après avoir lu le script.

Télécharger un modèle : page **IA locale** > choisir > **Télécharger** (taille et licence affichées). Détails : [IA locale](local-ai.md).

## Dépannage

| Problème | Piste |
|---|---|
| `ModuleNotFoundError: No module named 'tkinter'` | `sudo apt install python3-tk` |
| `git introuvable dans le PATH` (ou `curl`, `python3`) | installer le paquet manquant |
| `externally-managed-environment` | installer `python3-venv`, puis relancer `./install.sh` (voir ci-dessus) |
| Texte trop gros ou trop petit | Noctule règle la taille d'après le DPI du bureau (`Xft.dpi`, sinon 96). Pour ajuster : Paramètres > « Taille du texte en % » (ex. `80`), puis redémarrer |
| Noctule ne s'ouvre pas depuis le menu ou le Bureau | lire `launcher/noctule.log` |
| `Moins de 1 Go libre sur le disque` | libérer de la place : un disque plein vide les fichiers en cours d'écriture |
| Le menu n'affiche pas Noctule | relancer la session ; vérifier `~/.local/share/applications/noctule.desktop` |
| Un outil échoue | page Outils, bouton d'installation des dépendances ; voir la [FAQ](../FAQ.md#un-outil-osint-ne-fonctionne-pas) |
| Aucune fenêtre (serveur sans écran) | Noctule a besoin d'un écran ; les tests utilisent `xvfb-run -a python run_tests.py` |

Autres questions : [FAQ](../FAQ.md). Mise à jour : `git pull`, voir [FAQ](../FAQ.md#comment-mettre-noctule-à-jour). Premier usage : [démarrage rapide](../QUICKSTART.md).

## Installation depuis les sources (utilisateurs avancés)

```sh
git clone https://github.com/amex-32/noctule noctule
cd noctule
python3 -m pip install -r requirements.txt
python3 launcher/osint_launcher.py
```
