# Installer Noctule sur macOS

Statut : **Partiellement vérifié**. L'utilisateur-auteur a fait fonctionner Noctule sur un Mac pendant les phases 1 à 9 (« ça fonctionne » : interface et lancement d'outils). Les phases 10 à 18 (IA locale, graphe avancé, rapports, tableau de bord) n'ont pas été vérifiées à la main sur macOS ; le code est testé sur macOS par l'intégration continue (`.github/workflows/tests.yml`, Python 3.12), dont le premier passage est en cours de confirmation. L'installation d'Ollama par Noctule sur macOS n'est **pas testée**.

## Versions de macOS

- Noctule lui-même : aucune version minimale vérifiée ; il demande Python 3 avec Tkinter (testé avec 3.12).
- Ollama (IA locale, facultative) : application officielle, macOS 14 ou plus récent d'après la fonction d'installation de Noctule. Voir <https://ollama.com/download> pour les conditions à jour.

## Apple Silicon et Intel

`install.sh` détecte l'architecture (`arm64` ou `x86_64`) pour télécharger les bons binaires de PhoneInfoga et xurlfind3r. Homebrew s'installe dans `/opt/homebrew` (Apple Silicon) ou `/usr/local` (Intel) : suivre les instructions affichées par Homebrew à la fin de son installation pour que `brew` soit dans le `PATH`. Pour l'IA locale, la mémoire du Mac est partagée avec le GPU (« mémoire unifiée ») : Noctule en tient compte pour conseiller un modèle. Aucune des deux architectures n'a été vérifiée séparément par l'auteur.

## Prérequis

| Élément | Obligatoire | Détail |
|---|---|---|
| Homebrew | conseillé | <https://brew.sh> ; sert à installer les paquets ci-dessous |
| `git`, `python` (3.12), `python-tk` | oui | `python-tk` fournit Tkinter pour le Python de Homebrew |
| `curl` | oui | présent par défaut sur macOS |
| `nmap`, `tor` | facultatifs | outils Nmap et dark web ; Tor Browser est aussi reconnu |

## Installer Python et les dépendances

```sh
brew install git python python-tk nmap tor
```

Vérifier :

```sh
python3 --version
python3 -c "import tkinter; print('Tkinter ok')"
```

La seule dépendance Python de Noctule (`reportlab`, rapports PDF) est installée par `install.sh`.

## Installer Noctule

```sh
git clone -b mac https://github.com/amex-32/noctule noctule
cp noctule/launcher/config.example.ini noctule/launcher/config.ini    # facultatif : clés API, assistant IA
```

Sans Git : sur la page GitHub, branche `mac`, **Code** > **Download ZIP**, puis extraire. Il n'existe pas encore de version publiée (« release »).

### Utiliser `install.sh` (installation des outils)

Deux manières, équivalentes :

- **Double-clic** sur `Installer.command` (ouvre Terminal, lance `./install.sh`, attend Entrée à la fin) ;
- ou dans un terminal : `cd noctule && ./install.sh` (option `--only sherlock,holehe` pour certains outils).

Il installe les outils dans `Tools/`, leurs dépendances Python, les binaires adaptés à votre Mac, et propose un raccourci **Noctule.app** sur le Bureau. Il saute ce qui est déjà installé.

## Autorisations macOS

- **Gatekeeper** : un fichier téléchargé (`Installer.command`, `Noctule.command`) peut être bloqué (« développeur non identifié »). Méthode normale, sans rien désactiver : clic droit sur le fichier > **Ouvrir** > confirmer. Vérifiez d'abord que le fichier vient bien de <https://github.com/amex-32/noctule>. Ne désactivez pas Gatekeeper.
- **Droit d'exécution** : après un ZIP, si le fichier ne se lance pas : `chmod +x Installer.command install.sh launcher/Noctule.command launcher/noctule.sh`.
- **Accès aux dossiers** : macOS peut demander si Terminal ou Noctule peut accéder au Bureau, aux Documents ou aux volumes externes (dossier de Noctule, dossier des modèles IA). Accepter pour le dossier concerné.
- **Raccourci `Noctule.app`** : créé par `install.sh` (applet AppleScript signée localement). Son lancement écrit un journal dans `launcher/noctule.log`. Premier lancement : clic droit > Ouvrir si macOS l'exige.

Ces comportements dépendent de la version de macOS et n'ont pas tous été revus par l'auteur.

## Premier démarrage

- Double-clic sur `launcher/Noctule.command` (lance `osint_launcher.py` avec le Python de `.venv` s'il existe, sinon `python3`), ou
- le raccourci `Noctule.app`, ou
- `python3 launcher/osint_launcher.py` dans un terminal (`.venv/bin/python3` si `.venv` existe).

Le Python de Homebrew refuse `pip install` hors environnement virtuel (PEP 668) : `install.sh` crée alors `.venv` à la racine du projet et y installe les dépendances. `Noctule.command` et `Noctule.app` l'utilisent.

Un guide en 3 étapes s'affiche au premier lancement. Ensuite : [démarrage rapide](../QUICKSTART.md).

## Outils OSINT

Page **Outils** : état, version, dépendances. Liste : [README](../../README.md#outils-intégrés). Tor : paquet `tor` de Homebrew (ou Tor Browser dans `/Applications`).

## Ollama (facultatif) et choix d'un modèle

IA locale désactivée par défaut. Page **IA locale** > **Installer Ollama** : Noctule télécharge l'application officielle, vérifie la signature Apple et l'installe dans `~/Applications` (non testé : sinon, installer depuis <https://ollama.com/download>).

Choix du modèle (RAM du Mac, mémoire partagée avec le GPU) :

| RAM du Mac | Niveau conseillé | Exemple |
|---|---|---|
| 8 Go | LITE | `llama3.2:3b` |
| 16 Go | STANDARD | `qwen3:8b` (conseillé par Noctule quand il tient) |
| 32 Go | ADVANCED possible | `qwen3:14b` |
| 48 Go et plus | ADVANCED | `mistral-small3.2:24b`, `gemma3:27b` |

Ce tableau est indicatif (calcul : environ 60 % de la RAM utilisable sur mémoire unifiée, comparée à la « RAM estimée » du catalogue) (voir [IA locale](local-ai.md#choisir-un-modèle)) : Noctule affiche le modèle conseillé d'après le matériel détecté.

## Dépannage

| Problème | Piste |
|---|---|
| `No module named '_tkinter'` | `brew install python-tk` |
| Le fichier est bloqué par macOS | clic droit > Ouvrir (voir ci-dessus) |
| `permission denied` | `chmod +x` (voir ci-dessus) |
| `brew: command not found` | suivre les instructions de fin d'installation de Homebrew |
| Raccourci `Noctule.app` ne s'ouvre pas | lire `launcher/noctule.log` ; utiliser `Noctule.command` |
| Autre | [FAQ](../FAQ.md) |
