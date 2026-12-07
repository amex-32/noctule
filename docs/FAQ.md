# FAQ et dépannage

Sommaire :
[Noctule ne démarre pas](#noctule-ne-démarre-pas) ·
[Python est introuvable](#python-est-introuvable) ·
[Une dépendance ne s'installe pas](#une-dépendance-ne-sinstalle-pas) ·
[Un outil OSINT ne fonctionne pas](#un-outil-osint-ne-fonctionne-pas) ·
[Ollama n'est pas détecté](#ollama-nest-pas-détecté) ·
[Le téléchargement d'un modèle échoue](#le-téléchargement-dun-modèle-échoue) ·
[Le modèle est trop lourd](#le-modèle-est-trop-lourd) ·
[L'IA répond lentement](#lia-répond-lentement) ·
[Le GPU n'est pas détecté](#le-gpu-nest-pas-détecté) ·
[Une API externe ne fonctionne pas](#une-api-externe-ne-fonctionne-pas) ·
[Un rapport PDF ne se génère pas](#un-rapport-pdf-ne-se-génère-pas) ·
[Erreur de la base SQLite](#la-base-sqlite-présente-une-erreur) ·
[Sauvegarder](#comment-sauvegarder-une-investigation) ·
[Mettre à jour](#comment-mettre-noctule-à-jour) ·
[Désinstaller](#comment-désinstaller-noctule)

Avant tout : le journal de l'application est `Data/logs/noctule.log` (secrets masqués). Il aide à comprendre un problème et peut être joint à un signalement après relecture.

## Noctule ne démarre pas

1. Lancer depuis un terminal pour voir l'erreur : Windows `python launcher\osint_launcher.py`, Linux / macOS `python3 launcher/osint_launcher.py`.
2. `No module named 'tkinter'` : Tkinter manque. Linux `sudo apt install python3-tk`, macOS `brew install python-tk`, Windows : réinstaller Python depuis python.org (Tkinter est inclus par défaut).
3. `No module named 'reportlab'` : `python -m pip install -r requirements.txt`.
4. Windows : `Noctule.bat` utilise `pythonw` ; une erreur est alors invisible, donc passer par l'étape 1.
5. macOS : le raccourci `Noctule.app` écrit `launcher/noctule.log`.
6. Lire `Data/logs/noctule.log`.

## Python est introuvable

Message du type « python n'est pas reconnu » (Windows) ou `command not found` :
- Windows : installer Python 3.12 depuis <https://www.python.org/downloads/> en cochant **Add python.exe to PATH**, fermer et rouvrir le terminal. Vérifier : `python --version`.
- macOS : `brew install python python-tk`, puis `python3 --version`.
- Linux : `sudo apt install python3 python3-pip python3-tk`, puis `python3 --version`.
- Windows : la commande `py --version` peut fonctionner même si `python` ne répond pas (lanceur Python) ; l'installateur de Noctule, lui, cherche `python` dans le `PATH`.

## Une dépendance ne s'installe pas

- Relancer l'installateur affiche « Échecs : » avec les outils concernés ; il saute ceux qui sont déjà installés.
- Réseau, proxy d'entreprise ou pare-feu : vérifier l'accès à `github.com` et `pypi.org`.
- Mettre pip à jour : `python -m pip install --upgrade pip`.
- Linux récent : erreur `externally-managed-environment` : utiliser un environnement virtuel (voir [Linux](installation/linux.md#python-géré-par-le-système)).
- Certains outils tiers ne s'installent pas sous Python 3.13 (versions figées de leurs dépendances) : utiliser Python 3.12, la version testée. TorBot et Katana sont connus pour ce problème.
- Un seul outil : page **Outils** ou bouton « Installer les dépendances », ou `install.ps1 -Only <outil>` (Windows) / `./install.sh --only <outil>` (Linux, macOS).

## Un outil OSINT ne fonctionne pas

1. Page **Outils** : l'état indique installé, absent ou système, et la dernière erreur.
2. Cliquer sur « Installer les dépendances » pour l'outil.
3. Les outils sont des projets tiers : un site visé peut avoir changé. Vérifier le dépôt de l'outil (liens dans le [README](../README.md#outils-intégrés)) et mettre à jour son dossier dans `Tools/` (`git pull`).
4. Outils dark web : Tor doit tourner (proxy `127.0.0.1:9050`) ; Noctule essaie de le démarrer, sinon installer Tor (voir votre guide d'installation). Certains outils dark web demandent une configuration manuelle.
5. Nmap : doit être installé et dans le `PATH` (sous Windows, son dossier d'installation standard suffit). Un scan prend 2 à 5 minutes ; les ports ouverts et l'avancement s'affichent pendant le scan. Message « Could not import all necessary Npcap functions » : Nmap trop ancien (Windows : la 7.80 de winget) ; installer la dernière version depuis <https://nmap.org/download.html>.
6. Toutatis et yesitsme : `sessionid` Instagram dans `launcher/config.ini`, section `[instagram]`.
7. Un outil bloqué est arrêté après 30 minutes ; **Arrêter** le coupe tout de suite.

## Ollama n'est pas détecté

- Page **IA locale** > **Installer Ollama**, ou installation depuis <https://ollama.com/download>, puis **Actualiser**.
- Ollama installé mais « service arrêté » : **Démarrer le service**.
- Adresse personnalisée : champ « Assistant : adresse du service » des Paramètres ; vide = `http://localhost:11434`. Le moteur local doit tourner sur ce PC.
- Un proxy système n'est pas utilisé pour parler à Ollama (appels directs à `localhost`).
- Voir [IA locale](installation/local-ai.md).

## Le téléchargement d'un modèle échoue

- Vérifier la connexion Internet et l'espace libre (taille du modèle + 20 %).
- **Annuler** puis relancer : le téléchargement reprend là où il s'était arrêté.
- Dossier des modèles inaccessible en écriture : le changer (page IA locale, « Dossier des modèles »).
- Si Ollama tournait avant le changement de dossier, quitter Ollama puis **Démarrer le service**.
- Essayer un modèle plus petit.

## Le modèle est trop lourd

Passer au niveau inférieur du catalogue (STANDARD vers LITE), par exemple `llama3.2:3b` (2 Go, 4 Go de RAM estimés). Activer le **mode économie** (`keep_alive = 0`) pour libérer la mémoire après chaque réponse, ou **Libérer la mémoire**. Fermer les applications gourmandes. Supprimer les modèles inutiles pour libérer le disque.

## L'IA répond lentement

- Un modèle plus petit répond plus vite.
- Sans GPU compatible, tout tourne sur le processeur : c'est normal.
- Le premier appel charge le modèle en mémoire (plus long) ; `keep_alive` (par défaut `5m`) le garde chargé entre deux questions.
- Désactiver « Joindre les données de l'investigation active » dans la discussion réduit le texte à traiter.

## Le GPU n'est pas détecté

Noctule lit les GPU NVIDIA avec `nvidia-smi` (VRAM connue) ; sur Mac Apple Silicon, il indique la mémoire unifiée ; pour les autres GPU, il liste seulement le nom (VRAM « inconnue »). Un GPU non détecté n'empêche rien : le modèle tourne sur le processeur. Pistes : installer ou mettre à jour le pilote NVIDIA (`nvidia-smi` doit répondre dans un terminal), puis rouvrir Noctule (la détection a lieu au premier affichage de la page). L'utilisation réelle du GPU est décidée par Ollama, pas par Noctule.

## Une API externe ne fonctionne pas

Concerne l'assistant (Anthropic, Google Gemini, compatible OpenAI) et les enrichissements Have I Been Pwned et Shodan.
- Page **Paramètres** : fournisseur, modèle, clé API. La clé s'écrit dans `launcher/config.ini` et ne s'affiche jamais. Le modèle se choisit aussi dans le menu « Modèle » de la page **Assistant IA** (liste du fournisseur, ou nom tapé à la main).
- Message « Clé API refusée » (401 / 403) : clé invalide ou sans droit ; « Limite de requêtes atteinte » (429) : limite de débit ou quota.
- « Service surchargé » (502 / 503 / 504, fréquent chez Gemini) : Noctule réessaie deux fois, puis essaie deux autres modèles du même fournisseur ; la réponse indique quel modèle a répondu. Si tout échoue, le message liste les modèles essayés et le motif du service : réessayer plus tard ou choisir un modèle plus léger (« flash-lite »).
- « Délai dépassé » : aucune réponse en 5 minutes (grosse enquête, modèle qui réfléchit longtemps). Prendre un modèle plus rapide ou poser une question plus ciblée. Autre erreur réseau : le message donne la cause exacte.
- Adresse du service : vide = adresse par défaut du fournisseur. Les redirections vers un autre hôte sont refusées (pour ne pas envoyer la clé ailleurs).
- Noctule ne bascule jamais de lui-même vers un service externe.
- Repasser en local : fournisseur `local` (voir [IA locale](installation/local-ai.md)).

## Un rapport PDF ne se génère pas

- Page **Rapports** : si le PDF échoue, générer en **HTML** ou **JSON** (le contenu est le même) et signaler le problème.
- Vérifier `reportlab` : `python -c "import reportlab; print(reportlab.Version)"`. S'il manque : `python -m pip install -r requirements.txt`.
- Aucune investigation active : choisir d'abord une investigation.
- Le dossier cible doit être accessible en écriture (`Reports/<cible>/`).
- Lire `Data/logs/noctule.log`.

## La base SQLite présente une erreur

Les investigations sont dans `Data/noctule.db`.
1. **Fermer Noctule.** Copier `Data/noctule.db` (et les éventuels `noctule.db-wal` / `noctule.db-shm`) ailleurs avant toute manipulation.
2. Tester la base (lecture) : `python -c "import sqlite3; print(sqlite3.connect('Data/noctule.db').execute('PRAGMA integrity_check').fetchone())"` ; `('ok',)` signifie que la base est saine.
3. « database is locked » : une autre instance de Noctule est ouverte ; la fermer.
4. Base corrompue : récupérer vos exports JSON ([sauvegarde](#comment-sauvegarder-une-investigation)) ; renommer `Data/noctule.db` en `noctule.db.corrompu` ; au démarrage suivant Noctule crée une base neuve ; importer les JSON (page Investigations, **Importer**).
5. Les migrations de base s'appliquent automatiquement au démarrage, chacune dans une transaction.

## Comment sauvegarder une investigation

- Une investigation : page **Investigations** > sélectionner > **Exporter (JSON)**. Le fichier se réimporte avec **Importer** (les anciens exports restent lisibles). Les secrets sont masqués dans l'export.
- Tout : copier les dossiers `Data/` (base et journal) et `Reports/` (rapports par cible), et `launcher/config.ini` (vos clés, à garder privé) quand Noctule est fermé.
- Ces dossiers ne sont jamais versionnés ni distribués.

## Comment mettre Noctule à jour

Mise à jour intégrée : au premier lancement, Noctule demande s'il peut vérifier les nouvelles versions au démarrage (il lit seulement le numéro de la dernière release sur GitHub ; aucune donnée d'enquête n'est envoyée). Si une version est disponible, il propose de l'installer ; rien n'est installé sans votre accord. Bouton « Vérifier maintenant » et réglage dans **Paramètres → Mises à jour**. Copie Git : `git pull --ff-only` (refusé si vous avez modifié des fichiers). Copie issue d'une archive : l'archive officielle de votre système est téléchargée depuis GitHub, vérifiée puis copiée par-dessus ; les fichiers remplacés sont sauvegardés dans `Data/updates/`. Redémarrez ensuite Noctule.

À la main :
1. Sauvegarder (voir ci-dessus).
2. Avec Git : `git pull` dans le dossier de Noctule (branche de votre système). Sans Git : télécharger la nouvelle archive et l'extraire par-dessus.
3. Relancer l'installateur (`Installer.cmd`, `Installer.command` ou `./install.sh`) : les outils déjà présents sont sautés.
4. Relancer Noctule : les migrations de la base s'appliquent au démarrage.

`launcher/config.ini`, `Data/` et `Reports/` ne sont jamais écrasés par l'installateur ni présents dans les archives. Pour mettre à jour un outil tiers : `git pull` dans son dossier de `Tools/`.

## Comment désinstaller Noctule

1. Sauvegarder `Data/` et `Reports/` si besoin.
2. Supprimer le dossier de Noctule.
3. Supprimer le raccourci : `Noctule.lnk` (Bureau, Windows), `Noctule.app` (Bureau, macOS) ou `noctule.desktop` (Bureau et `~/.local/share/applications/noctule.desktop`, Linux).
4. Rien d'autre n'est supprimé automatiquement : les paquets Python installés par `pip`, et les logiciels installés séparément (Ollama et ses modèles, Nmap, Tor) restent. Ollama se désinstalle avec les outils du système ; ses modèles sont dans `~/.ollama/models` (ou le dossier choisi).

## Autres questions

**Noctule est-il gratuit ? Quelle licence ?** Oui. Noctule est gratuit et sous licence MIT ([LICENSE](../LICENSE)). Les outils tiers gardent leur propre licence. Voir le [README](../README.md#licence).

**Noctule envoie-t-il des données à l'extérieur ?** Il n'a ni serveur ni télémétrie. Les outils OSINT interrogent évidemment les sites qu'ils visent ; l'enrichissement demande confirmation ; l'IA externe, désactivée par défaut, montre et fait confirmer chaque envoi.

**Est-ce légal ?** Seulement sur vous-même ou avec l'autorisation explicite de la cible ou de son propriétaire, dans le respect du RGPD et de la loi locale. Voir l'[avertissement légal](../README.md#avertissement-légal).

**Comment ajouter un outil ?** Un fichier JSON dans `plugins/` : voir [plugins](plugins.md).
