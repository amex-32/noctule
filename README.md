<p align="center">
  <img src="launcher/icon.png" alt="Logo Noctule" width="96">
</p>

<h1 align="center">Noctule</h1>

<p align="center">
  Lanceur OSINT de bureau pour Windows, Linux et macOS : investigations, graphe d'entités, rapports et assistant IA facultatif, avec des données qui restent sur votre ordinateur.
</p>

<p align="center">
  <a href="https://github.com/amex-32/noctule/actions/workflows/tests.yml"><img src="https://github.com/amex-32/noctule/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <img src="https://img.shields.io/badge/Python-3.12-blue" alt="Python 3.12">
  <a href="LICENSE"><img src="https://img.shields.io/github/license/amex-32/noctule" alt="Licence"></a>
  <a href="https://github.com/amex-32/noctule/releases/latest"><img src="https://img.shields.io/github/v/release/amex-32/noctule" alt="Dernière version"></a>
  <img src="https://img.shields.io/badge/OS-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey" alt="Systèmes">
  <img src="https://img.shields.io/badge/donn%C3%A9es-100%25%20locales-brightgreen" alt="Données 100 % locales">
</p>

English: [docs/en/README.md](docs/en/README.md)

![Démo de Noctule : tableau de bord, investigations, graphe, rapports, IA locale (données fictives)](docs/images/demo.gif)

*Captures d'écran réelles avec des données fictives (`example.com`, `example.org`, `203.0.113.x`, `demo_user`).*

## Sommaire

- [Présentation](#présentation)
- [Statut des fonctionnalités](#statut-des-fonctionnalités)
- [Fonctionnalités](#fonctionnalités)
- [Catégories OSINT prises en charge](#catégories-osint-prises-en-charge)
- [Investigations](#investigations)
- [Graphe d'entités](#graphe-dentités)
- [Rapports](#rapports)
- [Assistant IA](#assistant-ia)
- [IA locale ou API externe](#ia-locale-ou-api-externe)
- [Confidentialité et sécurité](#confidentialité-et-sécurité)
- [Compatibilité](#compatibilité)
- [Prérequis](#prérequis)
- [Installation](#installation)
- [Utilisation](#utilisation)
- [Paramètres et clés API](#paramètres-et-clés-api)
- [Outils intégrés](#outils-intégrés)
- [Mise à jour](#mise-à-jour)
- [Dépannage](#dépannage)
- [FAQ](#faq)
- [Tests](#tests)
- [Licence](#licence)
- [Contributions](#contributions)
- [Avertissement légal](#avertissement-légal)
- [Liens utiles](#liens-utiles)

## Présentation

Noctule est une interface Tkinter (Python 3.12) qui rassemble des outils OSINT : on choisit un outil, on saisit uniquement la cible (email, pseudo, numéro, domaine...), la commande est construite et exécutée, et tout est rangé dans une **investigation** (base SQLite locale) : chronologie, résultats dédupliqués, entités et relations, rapports. Aucun serveur, aucune télémétrie.

Démarrage en quelques minutes : [guide de démarrage rapide](docs/QUICKSTART.md).

## Statut des fonctionnalités

| Fonctionnalité | Statut |
|---|---|
| Lanceur d'outils, investigations, graphe d'entités, rapports, tableau de bord, paramètres | **Disponible** |
| Enrichissement passif (DNS, RDAP, crt.sh, Wayback...) | **Disponible** (seul le DNS vérifié en réel ; les autres modules testés avec des réponses simulées) |
| Plugins (outils décrits par un fichier JSON) | **Disponible** |
| Assistant IA, IA locale (Ollama), API externe (Anthropic, Google Gemini, compatible OpenAI) | **Facultatif**, désactivé par défaut. Appels aux fournisseurs externes testés avec un faux client, jamais avec un vrai |
| Installation d'Ollama par Noctule sous macOS et Linux | **Non vérifié** |
| Outils dark web « configuration manuelle » | **Expérimental** : clonés, non lancés automatiquement |
| Traduction anglaise | **Disponible** : interface (Réglages → langue) et [documentation](docs/en/README.md) |
| Publication d'une version (release) | **Disponible** : [dernière version](https://github.com/amex-32/noctule/releases/latest) |

Vérification réelle : seul **Windows** est testé en local par l'auteur. Linux et macOS sont couverts par l'intégration continue (premier passage en cours de confirmation, voir le badge « Tests » ci-dessus) ; l'auteur a utilisé Noctule sur un Mac pour les phases 1 à 9.

## Fonctionnalités

- **Lanceur d'outils** en 3 colonnes (usage, outil, saisie) ; validation de la saisie ; aperçu de la commande (secrets masqués) ; sortie en direct ; bouton « Arrêter » qui coupe l'outil et tous ses sous-processus ; arrêt automatique d'un outil bloqué après 30 minutes.
- **Rapport PDF** par lancement dans `Reports/<cible>/`, horodaté ; si l'outil produit son propre PDF (Blackbird, Maigret, user-scanner), il est conservé.
- **Fichier / image** : métadonnées d'un fichier de votre ordinateur, sans rien envoyer (photo : appareil, date, position GPS avec bouton carte, image générée par IA ; PDF, Word, Excel, PowerPoint, OpenDocument : auteur, logiciel, dates), empreinte SHA-256, ajout à l'investigation ; liens vers Aperisolve et la recherche d'image inversée.
- **Barre de recherche** : reconnaît aussi, sans rien envoyer, une clé d'API ou un jeton (GitHub, AWS, Stripe...), un IBAN, une empreinte (MD5, SHA, bcrypt), une carte bancaire, un JWT, des coordonnées GPS (motifs de pyWhat). Pour une clé ou un IBAN, aucun outil n'est proposé : rien ne part vers des sites tiers.
- **Recherche par nom et prénom** : liens de recherche (Google, LinkedIn, Facebook, Pages Blanches, Pappers, Societe.com...) et pseudos probables testés avec Sherlock et Maigret.
- **« ★ Tous les outils »** : lance tous les outils d'une section à la suite, puis écrit une synthèse PDF avec tous les liens trouvés (avancement « Outil i/N » à l'écran ; la synthèse s'ouvre avec le bouton « Ouvrir la synthèse »).
- **Dark web** : démarrage automatique de Tor (proxy SOCKS, port 9050) pour les outils concernés.
- **Enrichissement passif**, lancé seulement après confirmation et sans aucun scan : DNS (DoH Cloudflare), RDAP, certificats crt.sh, Wayback Machine, Have I Been Pwned et Shodan (clé API), LeakCheck public (noms des fuites seulement, sans clé), EmailRep (clé gratuite), Gravatar, URLScan, AlienVault OTX, ipinfo, OpenStreetMap Nominatim, DNS de l'email, profil GitHub, numéro de téléphone (hors ligne), DNS inverse, ASN, technologies web. Les mentions de source (HIBP, OpenStreetMap, ipinfo...) sont affichées en bas de la page Enrichissement ; les conditions de ces services s'appliquent.
- **Liens à ouvrir**, sans aucune requête : explorateurs crypto (mempool.space, Blockpath, Etherscan), bgp.he.net et Netcraft pour une IP ou un domaine, et pour des coordonnées GPS (« 48.8584, 2.2945 » ou position d'une photo) Street View, Google Earth, images satellite Copernicus et NASA Worldview.
- **Gestionnaire d'outils** : état (installé, absent, système), version, installation des dépendances, plugins.
- **Analyse** : corrélations automatiques (même pseudo sur plusieurs sites, email et pseudo, domaines...), suggestions à valider, analyse de plusieurs investigations par lots.
- **Interface sombre** avec menu latéral, guide de démarrage au premier lancement, notifications non bloquantes.

Historique détaillé : [docs/CHANGELOG.md](docs/CHANGELOG.md) ; audit et feuille de route : [docs/ROADMAP.md](docs/ROADMAP.md).

## Catégories OSINT prises en charge

| Catégorie | Cible | Outils |
|---|---|---|
| Email | adresse email | Holehe, GitSint, Blackbird, user-scanner, Eyes, Zehef, h8mail |
| Pseudo | nom d'utilisateur | Sherlock, Maigret, Blackbird, user-scanner, GitSint |
| Nom / Prénom | nom et prénom | recherche web (liens), Sherlock et Maigret sur pseudos probables |
| Réseaux sociaux | profil Instagram | Toutatis, yesitsme (désactivés par défaut, voir plus bas) |
| Téléphone | numéro (un 06/07 français est converti en format international) | PhoneInfoga |
| Domaine / Web | domaine, URL | xurlfind3r, Photon (parcours du site, confirmation demandée), robofinder, bbot (Docker) |
| Réseau | adresse IP, domaine | Nmap (scan actif, confirmation demandée), ngrok |
| Vidéo | lien YouTube | Sous-titres YouTube (youtube-transcript-api), Commentaires YouTube (youtube-comment-downloader), Chat de direct YouTube (yt-dlp) |
| Dark web | recherche sur Tor | OnionSearch, Darkdump, TorCrawl, TorBot, onioff, Katana, Darkus et d'autres (voir plus bas) |
| Bibliothèques | à utiliser dans vos scripts | instagrapi (désactivé par défaut), twint, socid-extractor, stem, torrequest |

La liste exacte, avec l'état de chaque outil, est dans les pages « Recherche » et « Outils » de l'application. En haut de « Recherche », une barre unique détecte le type de la saisie (e-mail, pseudo, téléphone, domaine, IP, URL, nom) et propose les outils adaptés, en cartes sous la barre pendant la frappe (6 au plus ; un clic choisit l'outil sans le lancer) ; Entrée lance aussitôt la série « Tous les outils » de ce type (jamais Nmap, scan actif) ; « Enrichir » envoie la même saisie à l'enrichissement.

## Investigations

Chaque cible a son investigation, enregistrée dans `Data/noctule.db` (SQLite local) : notes, cadre d'autorisation, chronologie filtrable, résultats dédupliqués avec leurs outils sources, rapports. À la première recherche sur une cible, Noctule demande de **confirmer le cadre légal** ; la réponse est enregistrée. Liste et recherche, archivage, suppression confirmée, export / import JSON, comparaison de deux investigations.

![Page Investigations](docs/images/investigations.png)

## Graphe d'entités

Faits vérifiés (citron), correspondances possibles (ambre) et hypothèses (violet) sont **toujours distingués**. Déplacement, zoom, filtres, clusters, ajout manuel d'entités et de relations avec justification, import des profils trouvés par les outils, export JSON / GraphML / DOT, comparaison de deux investigations. Chaque relation garde origine, source, date, confiance, justification et historique ; une relation proposée par l'IA reste une hypothèse (en pointillés) tant que vous ne la validez pas.

![Graphe d'entités](docs/images/graph.png)

## Rapports

Rapports d'investigation en **PDF, HTML, JSON ou CSV**, au choix en trois modèles (Complet, Synthèse, Technique) : couverture, résumé exécutif, méthodologie, chronologie, résultats, entités, relations, sources, hypothèses, doublons, limites, conclusion, captures. Les secrets sont masqués. Une synthèse IA est facultative et confirmée avant tout envoi externe. Les rapports d'outils (un par lancement) sont rangés dans `Reports/<cible>/`, fichiers horodatés `AAAA-MM-JJ_HH-MM-SS_<outil>.pdf`.

![Page Rapports](docs/images/reports.png)

## Assistant IA

Facultatif et **désactivé par défaut**. Discussion avec sources citées, suggestions de relations à valider avant d'entrer dans le graphe, analyse par lots. Les réponses s'adaptent à la question et distinguent faits et hypothèses. Avec l'IA locale, l'assistant peut lancer lui-même les outils de recherche passive installés (email, pseudo, numéro, domaine, nom) chercher sur le web (DuckDuckGo : mentions, forums, articles, dépôts que les outils ne voient pas) et lire les pages trouvées, pour mener l'enquête : pivots et recoupements, au plus 4 outils, 3 recherches et 4 pages par tour et 5 tours, uniquement sur une valeur ou une URL déjà présente dans la question, l'enquête ou ses résultats, sans commande ni argument libre ; recherche web et lecture de page passent par Tor (démarré au besoin) : ni DuckDuckGo ni les sites ne voient votre IP ; sans Tor, accès direct, signalé dans la réponse ; adresses publiques uniquement ; case à décocher et bouton « Arrêter » sur la page Assistant. Si le modèle ne demande rien, Noctule cherche lui-même la cible sur le web, lit les profils trouvés les plus parlants et les lui fait analyser. Il n'a accès ni au terminal ni aux fichiers, et les données collectées sont traitées comme non fiables, jamais comme des instructions. Sans IA, les corrélations automatiques restent disponibles.

## IA locale ou API externe

| | IA locale (Ollama) | API externe (Anthropic, Google Gemini, compatible OpenAI) |
|---|---|---|
| Où | modèle exécuté sur votre PC | serveurs du fournisseur |
| Données | restent sur le PC | envoyées au fournisseur, montrées et confirmées avant chaque envoi |
| Clé API | non | oui |
| Internet | seulement pour installer et télécharger le modèle | à chaque réponse |

**Avantages du local** : confidentialité des données d'enquête, pas de compte ni de clé, pas de coût à l'usage, fonctionne hors ligne une fois le modèle téléchargé. **Limites** : demande de la RAM et de l'espace disque (2 à 17 Go selon le modèle), modèles plus petits, plus lent sans GPU.

La page « IA locale » détecte le matériel, conseille un modèle, installe Ollama (guidé) et télécharge les modèles avec progression et annulation. Guide complet : [docs/installation/local-ai.md](docs/installation/local-ai.md).

Exemples de modèles proposés au téléchargement (12 au total, liste complète dans le guide) :

| Modèle | Taille | Usage |
|---|---|---|
| `qwen3:8b` (conseillé) | 5,2 Go | Analyse et corrélation, bon en français |
| `llama3.2:3b` | 2,0 Go | PC modeste, résumés courts |
| `mistral-nemo` | 7,1 Go | Rédaction, polyvalent |
| `gemma3:12b` | 8,2 Go | Analyse, texte et images |

![Page IA locale](docs/images/local-ai.png)

## Confidentialité et sécurité

> **Tout est local.** Noctule et ses outils s'installent et tournent sur votre ordinateur. L'application ne demande **aucun compte, aucune connexion et aucun accès** (ni contacts, ni caméra, ni micro, ni localisation ; elle n'écrit que dans son dossier et là où vous choisissez d'exporter). Vos investigations, résultats, rapports et clés **restent sur votre ordinateur** : rien n'est envoyé à l'auteur ni à un serveur Noctule, il n'y en a pas.
>
> Seule sortie réseau : les outils OSINT interrogent les sites publics avec la cible que vous saisissez (par exemple GitSint demande à GitHub si un compte existe pour un email). Ces requêtes ne publient rien. La vérification des mises à jour (facultative, demandée au premier lancement) lit seulement le numéro de version sur GitHub. L'assistant IA externe, facultatif, n'envoie rien sans vous montrer le texte et demander confirmation.

- Données d'enquête dans `Data/` et `Reports/`, locaux, jamais versionnés ni distribués ; aucun serveur, aucune télémétrie.
- Clés API dans `launcher/config.ini` (local, exclu du dépôt), jamais dans la base ni à l'écran ; toute valeur de `config.ini` est masquée dans la sortie des outils, les rapports, les exports, le journal et les envois à l'IA.
- Commandes lancées en liste d'arguments, jamais par un shell ; arguments commençant par `-` refusés ; noms de dossiers assainis.
- Tout envoi vers un service externe est montré et confirmé ; aucune bascule automatique de l'IA locale vers un service externe ; aucun modèle téléchargé sans confirmation.
- Plugin : exécuté seulement après approbation de son empreinte.
- Journal de l'application : `Data/logs/noctule.log` (secrets masqués).

Détail technique : [docs/architecture.md](docs/architecture.md#sécurité).

## Compatibilité

| Système | Guide | Vérification |
|---|---|---|
| Windows | [docs/installation/windows.md](docs/installation/windows.md) | **Testé en local** (Windows 11) |
| macOS | [docs/installation/macos.md](docs/installation/macos.md) | utilisé par l'auteur pour les phases 1 à 9 ; tests par la CI ; installation d'Ollama non vérifiée |
| Linux (Ubuntu en CI ; Debian non vérifié) | [docs/installation/linux.md](docs/installation/linux.md) | tests par la CI uniquement ; `install.sh` jamais exécuté par l'auteur sur Linux |

Les autres distributions Linux ne sont pas annoncées comme compatibles.

## Prérequis

| Élément | Détail |
|---|---|
| Système | Windows, Linux ou macOS (voir tableau ci-dessus) |
| Python | 3.12 (testé) avec Tkinter |
| Git, `curl` (Linux / macOS) | pour l'installateur |
| Dépendance Python de Noctule | `reportlab` (`requirements.txt`) |
| Connexion Internet | pour l'installation, les outils OSINT, l'enrichissement |
| Tor | facultatif, pour le dark web : Tor Browser (Bureau sous Windows) ou `tor` dans le `PATH`, ou un proxy sur le port 9050 |
| Nmap, ngrok | facultatifs, dans le `PATH` si utilisés |
| IA locale | facultative : 4 Go de RAM minimum pour le plus léger des modèles, 8 Go et plus conseillés ; 2 à 17 Go de disque par modèle |

## Installation

Chaque système a sa branche, sans les fichiers des autres (générées automatiquement depuis `main`, qui contient tout). On clone la branche (ou on télécharge son ZIP depuis GitHub) ; les versions publiées sont sur la [page des releases](https://github.com/amex-32/noctule/releases/latest).

| Système | Clone | Guide pas à pas |
|---|---|---|
| Windows | `git clone -b windows https://github.com/amex-32/noctule noctule` | [Windows](docs/installation/windows.md) |
| macOS | `git clone -b mac https://github.com/amex-32/noctule noctule` | [macOS](docs/installation/macos.md) |
| Linux | `git clone -b linux https://github.com/amex-32/noctule noctule` | [Linux](docs/installation/linux.md) |

### Windows (résumé)

```bat
git clone -b windows https://github.com/amex-32/noctule noctule
cd noctule
Installer.cmd
copy launcher\config.example.ini launcher\config.ini
```

`Installer.cmd` (script `install.ps1`) clone chaque outil dans `Tools/`, installe ses dépendances, télécharge les exécutables Windows de PhoneInfoga et xurlfind3r, le paquet de Consensus, saute les outils déjà présents (relançable sans risque) et propose un raccourci « Noctule » sur le Bureau. Un seul outil : `powershell -ExecutionPolicy Bypass -File install.ps1 -Only sherlock`. Les avertissements Windows (SmartScreen) sont expliqués dans le guide.

### macOS (résumé)

```sh
brew install git python python-tk nmap tor
git clone -b mac https://github.com/amex-32/noctule noctule
cp noctule/launcher/config.example.ini noctule/launcher/config.ini
```

Puis double-clic sur `Installer.command` (installe les outils), ensuite sur `launcher/Noctule.command` pour lancer l'app. Si macOS bloque le fichier : clic droit > Ouvrir.

### Linux (résumé)

```sh
sudo apt install git curl python3-tk python3-pip python3-venv nmap tor     # Debian / Ubuntu / Kali
git clone -b linux https://github.com/amex-32/noctule noctule
cd noctule
./install.sh            # ou : ./install.sh --only sherlock,holehe
cp launcher/config.example.ini launcher/config.ini
```

`install.sh` ajoute « Noctule » au menu des applications.

### Depuis les sources (utilisateurs avancés)

```sh
git clone https://github.com/amex-32/noctule noctule
cd noctule
python -m pip install -r requirements.txt
python launcher/osint_launcher.py
```

Non automatisés : Nmap (sous Windows : installateur officiel sur <https://nmap.org/download.html>, Npcap compris ; winget ne propose qu'une version de 2019), ngrok et Tor Browser. Les outils dark web « configuration manuelle » sont clonés sans dépendances.

Structure obtenue :

```
noctule/
├─ launcher/
├─ Tools/
│  ├─ holehe/  GitSint/  blackbird/  user-scanner/  Eyes/  Zehef/  h8mail/
│  ├─ sherlock/  maigret/  toutatis/  yesitsme/  phoneinfoga/  xurlfind3r/
│  ├─ robofinder/  nmap/  instagrapi/  twint/  socid-extractor/  stem/  torrequest/
│  ├─ Consensus/
│  └─ DarkWeb/  OnionSearch/ darkdump/ TorCrawl/ TorBot/ onioff/ Katana/ Darkus/ ...
├─ Data/      (créé automatiquement : base et journal)
└─ Reports/   (créé automatiquement)
```

## Utilisation

- Windows : double-clic sur `launcher\Noctule.bat` (ou le raccourci du Bureau).
- macOS : double-clic sur `launcher/Noctule.command` (ou `Noctule.app` du Bureau).
- Linux : « Noctule » dans le menu des applications, ou `./launcher/noctule.sh`.

Puis suivre le [démarrage rapide](docs/QUICKSTART.md). Les consoles (outils interactifs, installation de dépendances, Consensus) s'ouvrent dans Terminal (macOS) ou x-terminal-emulator / gnome-terminal / konsole / xterm (Linux).

## Paramètres et clés API

Dans l'application : page « Paramètres ». Les clés sont écrites dans `launcher/config.ini`. Exemple (voir `launcher/config.example.ini`) :

```ini
[hibp]
api_key = ...
[shodan]
api_key = ...
[ai]
provider = local          ; anthropic, openai, gemini, local, ou vide (désactivé)
model =                   ; vide = modèle par défaut
endpoint =                ; vide = adresse par défaut (local : http://localhost:11434)
keep_alive = 5m           ; local : durée en mémoire après une réponse (0 = mode économie)
models_dir =              ; local : dossier des modèles (vide = défaut d'Ollama)
api_key =
```

Le `sessionid` Instagram (Toutatis, yesitsme) se met dans la section `[instagram]` de `config.ini`, de préférence d'un compte secondaire. Ne jamais publier ce fichier. Ces deux outils et instagrapi sont **désactivés par défaut** : Instagram refuse leurs appels et leur collecte est contraire aux conditions de Meta. Ils se réactivent dans la page « Outils ». À côté des clés HIBP, Shodan et EmailRep, un lien « Conditions » ouvre les conditions du service.

## Outils intégrés

Les outils ne sont pas inclus dans ce dépôt : ce sont des projets tiers clonés dans `Tools/` par l'installateur. Licence et conditions de chacun : [THIRD_PARTY.md](THIRD_PARTY.md).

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
| bbot | https://github.com/blacklanternsecurity/bbot |
| yesitsme | https://github.com/0x0be/yesitsme |

Dark web (dossier `Tools/DarkWeb/`) : OnionSearch, Darkdump, TorCrawl, TorBot, onioff, Katana (dorks), Darkus, Robin, VigilantOnion, OnionIngestor, Midnight Sea, Prying Deep, OnionScan, Onion-nmap, Darkfox, Ahmia (site), deepdarkCTI. Les dépôts sont listés dans `install.ps1` et `install.sh`. Seuls OnionSearch, Darkdump, TorCrawl, TorBot et onioff sont lancés automatiquement ; Katana et Darkus s'ouvrent dans une console ; les autres demandent une configuration manuelle (**expérimental**).

Autres : ngrok (exposer un port local, compte ngrok requis) et Consensus (https://github.com/OSINT-Experts-Society/Consensus-OSINT, installé depuis `Tools/Consensus/` avec le bouton Consensus du tableau de bord, bloc « Outils externes »). Le bouton FOCA (https://github.com/ElevenPaths/FOCA, GPL-3.0, Windows, .NET 4.7.1 + SQL Server) lance `FOCA.exe` (réglage `[foca] path` ou `Tools/FOCA/`) ou ouvre la page officielle des versions : rien n'est téléchargé ni installé automatiquement. Les rapports de ces outils (dossier `Reports/`) s'importent dans une investigation (« Importer un résultat… ») : leur texte devient une donnée pour l'Assistant IA, jamais une instruction.

Ajouter un outil sans modifier le code : [docs/plugins.md](docs/plugins.md). Dans la page « Outils », le bouton « Ajouter depuis GitHub… » demande l'adresse du dépôt, le nom, la section, le type de saisie et la commande ; le bouton « Tutoriel » explique les étapes. Pas à pas : [docs/ajouter-un-outil.md](docs/ajouter-un-outil.md).

## Mise à jour

Mise à jour intégrée : la vérification au démarrage est désactivée par défaut ; un bandeau au premier lancement indique où l'activer (**Paramètres → Mises à jour**). Une fois activée, Noctule lit seulement le numéro de la dernière release sur GitHub ; aucune donnée d'investigation n'est envoyée). Si une version est disponible, il propose de l'installer ; rien n'est installé sans votre accord. Bouton « Vérifier maintenant » et réglage dans **Paramètres → Mises à jour**. Copie Git : `git pull --ff-only` (refusé si vous avez modifié des fichiers). Copie issue d'une archive : l'archive officielle de votre système est téléchargée depuis GitHub, vérifiée puis copiée par-dessus ; les fichiers remplacés sont sauvegardés dans `Data/updates/`. Redémarrez ensuite Noctule.

À la main : sauvegarder `Data/` et `Reports/`, puis `git pull` (ou extraire la nouvelle archive par-dessus), relancer l'installateur (les outils présents sont sautés) et redémarrer Noctule : les migrations de la base s'appliquent seules. `launcher/config.ini`, `Data/` et `Reports/` ne sont jamais écrasés. Détail : [FAQ](docs/FAQ.md#comment-mettre-noctule-à-jour). Désinstallation : [FAQ](docs/FAQ.md#comment-désinstaller-noctule).

## Dépannage

Les problèmes courants (Noctule ne démarre pas, Python introuvable, outil en échec, Ollama non détecté, téléchargement de modèle, GPU, API externe, PDF, base SQLite) sont dans la [FAQ et dépannage](docs/FAQ.md). Le journal est `Data/logs/noctule.log`.

## FAQ

[docs/FAQ.md](docs/FAQ.md) : démarrage, dépendances, outils, IA locale, API externes, rapports, base de données, sauvegarde, mise à jour, désinstallation.

## Tests

```sh
cd launcher
python run_tests.py                 # tous les tests (sans Internet), code 1 en cas d'échec
python run_tests.py --integration   # + tests d'intégration facultatifs (réseau, vrai Ollama)
```

Aucun test unitaire n'utilise le réseau externe ni le vrai `config.ini` (l'IA locale est testée avec un faux serveur Ollama sur 127.0.0.1). Intégration continue : Windows, Linux et macOS (`.github/workflows/tests.yml`). Détail : [docs/architecture.md](docs/architecture.md#tests).

## Licence

Noctule est sous licence **MIT** : voir [LICENSE](LICENSE). Vous pouvez l'utiliser, le modifier et le redistribuer en gardant la mention de copyright. Les outils tiers listés ci-dessus ont chacun leur propre licence, consultable dans leur dépôt.

## Contributions

Guide : [CONTRIBUTING.md](CONTRIBUTING.md). Faille de sécurité : signalement privé, voir [SECURITY.md](SECURITY.md). Questions : [Discussions](https://github.com/amex-32/noctule/discussions). Pour signaler un bug, utilisez les [Issues](https://github.com/amex-32/noctule/issues/new/choose) avec la version (`VERSION`), le système, et l'extrait pertinent de `Data/logs/noctule.log` après relecture (aucun secret). Avant de proposer du code : lire [docs/architecture.md](docs/architecture.md) et [docs/ui-contract.md](docs/ui-contract.md), lancer `python run_tests.py`, ne jamais committer `config.ini`, `Data/`, `Reports/` ni `Tools/`.

## Avertissement légal

Cet outil est destiné à un usage éthique et légal uniquement : sur soi-même ou avec l'autorisation explicite de la personne ou du propriétaire de la cible. Respectez le RGPD et la législation locale. Ne scannez que ce que vous avez le droit de scanner. L'auteur décline toute responsabilité en cas de mauvais usage. Détails (interdits, RGPD, conditions des services tiers, attributions) : [docs/LEGAL.md](docs/LEGAL.md).

## Liens utiles

| | |
|---|---|
| Dépôt | <https://github.com/amex-32/noctule> |
| Démarrage rapide | [docs/QUICKSTART.md](docs/QUICKSTART.md) |
| Guides d'installation | [Windows](docs/installation/windows.md) · [Linux](docs/installation/linux.md) · [macOS](docs/installation/macos.md) · [IA locale](docs/installation/local-ai.md) |
| FAQ | [docs/FAQ.md](docs/FAQ.md) |
| Architecture | [docs/architecture.md](docs/architecture.md) |
| Plugins | [docs/plugins.md](docs/plugins.md) |
| Ajouter un outil | [docs/ajouter-un-outil.md](docs/ajouter-un-outil.md) |
| Outils tiers (licences, conditions) | [THIRD_PARTY.md](THIRD_PARTY.md) |
| Aspects légaux | [docs/LEGAL.md](docs/LEGAL.md) |
| Contrat des pages | [docs/ui-contract.md](docs/ui-contract.md) |
| Feuille de route | [docs/ROADMAP.md](docs/ROADMAP.md) |
| Journal des versions | [docs/CHANGELOG.md](docs/CHANGELOG.md) |
| Documentation anglaise | [docs/en/README.md](docs/en/README.md) |
| Ollama | <https://ollama.com> |
