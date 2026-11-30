# Sonar

Interface Tkinter pour Windows, Linux et macOS : on choisit un outil OSINT, on saisit uniquement la cible (email, pseudo, numéro, domaine...), la commande est construite, exécutée, et le rapport PDF est rangé par cible.

## Fonctionnalités

- Interface en 3 colonnes : usage (Email, Pseudo, Nom / Prénom, Réseaux sociaux, Téléphone, Domaine / Web, Réseau, Dark web, Bibliothèques), outil, saisie.
- Validation de la saisie (email, pseudo, numéro, IP/domaine, URL...). Un numéro français 06/07 est converti en format international.
- Aperçu de la commande pendant la saisie (secrets masqués).
- Sortie en direct dans la fenêtre, bouton « Arrêter ».
- Rapport PDF par lancement dans `Reports/<cible>/`, horodaté. Si l'outil produit son propre PDF (Blackbird, Maigret, user-scanner), il est conservé.
- Recherche par nom et prénom : liens de recherche sur le nom exact (Google, LinkedIn, Facebook, Pages Blanches, Pappers, Societe.com...) et pseudos probables (jeandupont, jean.dupont, jdupont...) testés avec Sherlock et Maigret.
- Liste des comptes / profils trouvés, double-clic pour ouvrir dans le navigateur.
- Entrée « ★ Tous les outils » : lance tous les outils d'une section à la suite, puis écrit une synthèse PDF avec tous les liens trouvés.
- Démarrage automatique de Tor pour les outils dark web (proxy SOCKS sur le port 9050).
- Bouton « Installer les dépendances » (pip) pour l'outil sélectionné, et bouton Consensus.
- Le `sessionid` Instagram est lu dans `launcher/config.ini` et n'apparaît jamais à l'écran ni dans les rapports : toute valeur de `config.ini` est masquée dans la sortie des outils, les rapports et le journal.
- Investigations : chaque cible a son investigation, enregistrée dans `Data/sonar.db` (SQLite local) avec la chronologie des opérations, les résultats dédupliqués et leurs outils sources, et les rapports. À la première recherche sur une cible, Sonar demande de confirmer le cadre légal ; la réponse est enregistrée.
- « Arrêter » coupe l'outil et tous ses sous-processus. Un outil bloqué est arrêté après 30 minutes.
- Journal de l'application : `Data/logs/sonar.log`.

- Interface sombre avec menu latéral (guide de démarrage au premier lancement, notifications) : Tableau de bord, Investigations, Graphe d'entités, Recherche (le lanceur d'outils), accès direct Email / Téléphone / Domaine / IP / Dark web, Enrichissement, Outils, Rapports, IA locale, Assistant IA, Paramètres.
- Investigations : liste et recherche, fiche (notes, cadre, chronologie filtrable, résultats, rapports), archivage, suppression confirmée, export / import JSON, comparaison de deux investigations.
- Graphe d'entités : faits vérifiés (vert), correspondances possibles (orange) et hypothèses (violet) toujours distingués ; déplacement, zoom, filtres, ajout manuel d'entités et de relations (avec justification), import des profils trouvés par les outils. Chaque relation garde origine, source, date, confiance, justification et historique ; une relation proposée par l'IA reste une hypothèse (en pointillés) tant que tu ne la valides pas. Clusters, filtres, export JSON / GraphML / DOT et comparaison de deux investigations.
- Enrichissement passif, lancé seulement après confirmation et sans aucun scan : DNS (DoH Cloudflare), RDAP, certificats crt.sh, Wayback Machine, Have I Been Pwned et Shodan (clé API), OpenStreetMap Nominatim, puis (phase 13) DNS de l'email, profil GitHub, numéro de téléphone (hors ligne), DNS inverse, ASN et technologies web. Les résultats alimentent le graphe.
- Gestionnaire d'outils : état (installé, absent, système), version (dernier commit), installation des dépendances.
- Rapports d'investigation PDF, HTML, JSON ou CSV, au choix en trois modèles (complet, synthèse, technique) : couverture, résumé exécutif, méthodologie, chronologie, résultats, entités, relations, sources, hypothèses, doublons, limites, conclusion, captures. Synthèse IA facultative (confirmée avant tout envoi externe). Secrets masqués.
- IA locale (Ollama) : page « IA locale » avec détection du matériel, modèle conseillé, installation guidée d'Ollama, catalogue de modèles, téléchargement avec progression et annulation, test et libération de la mémoire. Voir [docs/installation/local-ai.md](docs/installation/local-ai.md).
- Plugins : ajoutez un outil par un simple fichier JSON (voir `docs/plugins.md`), validé et approuvé avant toute exécution.
- Analyse : corrélations automatiques (même pseudo sur plusieurs sites, email ↔ pseudo, domaines...), suggestions de l'IA à valider avant d'entrer dans le graphe, analyse de plusieurs investigations par lots, discussion avec sources citées.
- Assistant IA optionnel (désactivé par défaut) : API Anthropic, API compatible OpenAI, ou modèle local (Ollama). Tout envoi vers un service externe est montré et confirmé avant ; les secrets sont masqués ; les réponses séparent faits, correspondances possibles et hypothèses.

Audit et feuille de route : [docs/ROADMAP.md](docs/ROADMAP.md). Changements : [docs/CHANGELOG.md](docs/CHANGELOG.md).

## Paramètres et clés API

Dans l'app : page « Paramètres ». Les clés sont écrites dans `launcher/config.ini` (local, exclu du dépôt), jamais dans la base SQLite ni à l'écran. Exemple :

```ini
[hibp]
api_key = ...
[shodan]
api_key = ...
[ai]
provider = local          ; anthropic, openai, local, ou vide (désactivé)
model =                   ; vide = modèle par défaut
endpoint =                ; vide = adresse par défaut (local : http://localhost:11434)
keep_alive = 5m           ; local : durée en mémoire après une réponse (0 = mode économie)
api_key =
```

## Outils intégrés

Les outils ne sont pas inclus dans ce dépôt : ce sont des projets tiers à cloner dans `Tools/`.

| Outil | Dépôt d'origine |
|---|---|
| Eyes | https://github.com/N0rz3/Eyes |
| GitSint | https://github.com/N0rz3/GitSint |
| Zehef | https://github.com/N0rz3/Zehef |
| Blackbird | https://github.com/p1ngul1n0/blackbird |
| h8mail | https://github.com/khast3x/h8mail |
| Holehe | https://github.com/megadose/holehe |
| Toutatis | https://github.com/megadose/toutatis |
| instagrapi | https://github.com/subzeroid/instagrapi |
| Maigret | https://github.com/soxoj/maigret |
| socid-extractor | https://github.com/soxoj/socid-extractor |
| Nmap | https://github.com/nmap/nmap |
| PhoneInfoga | https://github.com/sundowndev/phoneinfoga |
| robofinder | https://github.com/Spix0r/robofinder |
| Sherlock | https://github.com/sherlock-project/sherlock |
| stem | https://github.com/torproject/stem |
| torrequest | https://github.com/erdiaker/torrequest |
| twint | https://github.com/twintproject/twint |
| user-scanner | https://github.com/kaifcodec/user-scanner |
| xurlfind3r | https://github.com/hueristiq/xurlfind3r |
| yesitsme | https://github.com/0x0be/yesitsme |

Dark web (dossier `Tools/DarkWeb/`) : OnionSearch, Darkdump, TorCrawl, TorBot, onioff, Katana (dorks), Darkus, Robin, VigilantOnion, OnionIngestor, Midnight Sea, Prying Deep, OnionScan, Onion-nmap, Darkfox, Ahmia (site), deepdarkCTI. Les dépôts sont listés dans `install.ps1`. Seuls OnionSearch, Darkdump, TorCrawl, TorBot et onioff sont lancés automatiquement ; Katana et Darkus s'ouvrent dans une console ; les autres demandent une configuration manuelle.

Autres : ngrok (exposer un port local, compte ngrok requis) et Consensus (https://github.com/OSINT-Experts-Society/Consensus-OSINT, `Tools/Consensus/Install.cmd`).

## Prérequis

- Windows, Linux ou macOS, Python 3.12 (testé) avec Tkinter.
- Tor Browser installé sur le Bureau (`%USERPROFILE%\Desktop\Tor Browser`) ou un proxy Tor sur le port 9050, pour les outils dark web.
- Nmap et ngrok dans le `PATH` si utilisés.
- Linux / macOS : `git`, `curl`, `python3` avec Tkinter ; `brew install nmap tor python-tk` (macOS) ou `apt install nmap tor python3-tk python3-pip` (Debian/Ubuntu). Tor : binaire `tor` du `PATH` (ou Tor Browser sur macOS).

## Installation

Prérequis pour l'installation : Git et Python dans le `PATH`.

Chaque système a sa branche, sans les fichiers des autres (générées automatiquement depuis `main`, qui contient tout) :

| Système | Clone |
|---|---|
| Windows | `git clone -b windows https://github.com/amex-32/sonar App` |
| macOS | `git clone -b mac https://github.com/amex-32/sonar App` |
| Linux | `git clone -b linux https://github.com/amex-32/sonar App` |

### Windows

```bat
git clone -b windows https://github.com/amex-32/sonar App
cd App
Installer.cmd
copy launcher\config.example.ini launcher\config.ini
```

`Installer.cmd` (script `install.ps1`) installe tout automatiquement :
- clone chaque outil dans le bon dossier de `Tools/` ;
- installe ses dépendances Python (`requirements.txt`, sinon `pip install -e .`) ;
- télécharge les exécutables Windows de PhoneInfoga et xurlfind3r dans `bin/` ;
- télécharge le paquet de la dernière release de [Consensus](https://github.com/OSINT-Experts-Society/Consensus-OSINT) dans `Tools/Consensus/` (son installation se lance ensuite avec le bouton Consensus du lanceur) ;
- saute les outils déjà présents : on peut le relancer sans risque ;
- propose à la fin un raccourci « Sonar » sur le Bureau, avec le logo de l'app (aussi sur macOS et Linux).

Réinstaller un seul outil : `powershell -ExecutionPolicy Bypass -File install.ps1 -Only sherlock` (supprimer d'abord son dossier pour un nouveau clone).

### macOS

```sh
brew install git python python-tk nmap tor
git clone -b mac https://github.com/amex-32/sonar App
cp App/launcher/config.example.ini App/launcher/config.ini
```

Puis double-clic sur `Installer.command` (installe les outils), et ensuite sur `launcher/Sonar.command` pour lancer l'app. Si macOS bloque le fichier : clic droit → Ouvrir.

### Linux

```sh
sudo apt install git curl python3-tk python3-pip nmap tor     # Debian / Ubuntu
git clone -b linux https://github.com/amex-32/sonar App
cd App
./install.sh            # ou : ./install.sh --only sherlock,holehe
cp launcher/config.example.ini launcher/config.ini
```

`install.sh` ajoute « Sonar » au menu des applications : on lance l'app depuis le menu, comme une app normale. Sinon : `./launcher/sonar.sh`.

`install.sh` fait la même chose que `install.ps1` (binaires PhoneInfoga et xurlfind3r de la release Linux/macOS, `python3 -m pip`).

Non automatisés (Windows) : Nmap (`winget install Insecure.Nmap`), ngrok et Tor Browser. Les outils dark web « configuration manuelle » sont clonés sans dépendances.

Éditer `launcher\config.ini` et renseigner le `sessionid` Instagram (compte secondaire conseillé). Ne jamais publier ce fichier.

Structure obtenue :

```
App/
├─ launcher/
├─ Tools/
│  ├─ holehe/  GitSint/  blackbird/  user-scanner/  Eyes/  Zehef/  h8mail/
│  ├─ sherlock/  maigret/  toutatis/  yesitsme/  phoneinfoga/  xurlfind3r/
│  ├─ robofinder/  nmap/  instagrapi/  twint/  socid-extractor/  stem/  torrequest/
│  ├─ Consensus/
│  └─ DarkWeb/  OnionSearch/ darkdump/ TorCrawl/ TorBot/ onioff/ Katana/ Darkus/ ...
└─ Reports/   (créé automatiquement)
```

Le bouton « Installer les dépendances » du lanceur fait le `pip install` de l'outil sélectionné.

## Utilisation

Double-cliquer sur `launcher\Sonar.bat` (lance `osint_launcher.py` via `pythonw`), choisir un usage et un outil, saisir la cible, cliquer sur « Lancer ».

macOS : double-clic sur `launcher/Sonar.command`. Linux : « Sonar » dans le menu des applications (ou `./launcher/sonar.sh`). Les consoles (outils interactifs, installation de dépendances, Consensus) s'ouvrent dans Terminal (macOS) ou x-terminal-emulator / gnome-terminal / konsole / xterm (Linux).

## Rapports

Dans `Reports/<cible>/` (un dossier par cible), fichiers horodatés `AAAA-MM-JJ_HH-MM-SS_<outil>.pdf`. Les sorties très longues ont aussi un `.txt` complet. `Reports/` et `Data/` sont locaux et exclus du dépôt.

## Tests

```bat
cd launcher
python test_launcher.py
python test_enrich.py
python test_exports.py
python test_assistant.py
python test_graph.py
python test_local_ai.py
python test_localai_page.py
python test_analysis.py
python test_assistant_page.py
python test_plugins.py
python test_tools_page.py
```

Aucun test n'utilise le réseau externe ni le vrai `config.ini` (l'IA locale est testée avec un faux serveur Ollama sur 127.0.0.1).

## Avertissement légal

Cet outil est destiné à un usage éthique et légal uniquement : sur soi-même ou avec l'autorisation explicite de la personne ou du propriétaire de la cible. Respectez le RGPD et la législation locale. Ne scannez que ce que vous avez le droit de scanner. L'auteur décline toute responsabilité en cas de mauvais usage.
