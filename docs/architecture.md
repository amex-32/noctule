# Architecture technique de Noctule

Lanceur de bureau (Python 3.12, Tkinter, bibliothèque standard + `reportlab` pour le PDF). Aucun serveur, aucune télémétrie.

## Modules (`launcher/`)

| Module | Rôle |
|---|---|
| `osint_launcher.py` | fenêtre `App`, liste `TOOLS`, lancement des outils (liste d'arguments, jamais de shell), navigation |
| `pages.py`, `dashboard.py`, `graph.py`, `intel.py`, `localai_page.py` | pages de l'interface (contrat : `docs/ui-contract.md`) |
| `store.py` | base SQLite (`Data/noctule.db`), migrations, export / import JSON |
| `report_runner.py`, `exports.py` | nettoyage de la sortie des outils, rapports PDF / HTML / JSON / CSV (`Reports/`) |
| `enrich.py`, `analysis.py`, `assistant.py` | enrichissement passif, corrélations, fournisseurs d'IA (local ou externe) |
| `local_ai.py`, `hardware.py`, `model_catalog.py` | Ollama : état, téléchargement de modèles, matériel, catalogue |
| `plugins.py` | manifestes JSON (`plugins/`), validation, approbation par sha256 |
| `security.py`, `settings.py`, `theme.py` | masquage des secrets, arrêt des processus, journal ; `config.ini` ; thème |

## Flux de données

Saisie de la cible (validée par type) -> `ensure_investigation` (cadre légal confirmé) -> outil lancé dans un sous-processus (sortie lue en continu dans un fil) -> `report_runner` : lignes nettoyées, liens extraits -> `Store` (événements, résultats, rapports) -> enrichissement / corrélations -> entités et relations du graphe -> `exports.write` (PDF, HTML, JSON, CSV). Les secrets de `config.ini` sont masqués dans les rapports, exports, journaux et envois à l'IA.

## Contrat d'une page

Classe `ttk.Frame` : `__init__(master, app)` et `refresh()`. Aucun appel réseau ni sous-processus sur le fil Tk : fil `daemon` puis `app.ui(fn, ...)`. Détail et objet `app` : `docs/ui-contract.md`.

## Base et migrations

`store.MIGRATIONS` : liste de scripts SQL ; l'index + 1 est le `PRAGMA user_version` atteint. `store.connect` applique les migrations manquantes, chacune dans une transaction avec la mise à jour de `user_version`. Règles : ne jamais modifier une migration publiée, en ajouter une à la suite. Une base sans `user_version` (v0) part du début. Les anciens exports JSON (`version` 1 à 3) restent importables ; les champs absents prennent des valeurs par défaut (origine `import`).

## Sécurité

Commandes en liste d'arguments ; arguments commençant par `-` refusés ; noms de dossiers de rapports assainis (`security.safe_dirname`) ; arrêt de tout le groupe de processus ; délai maximal par outil ; secrets de `config.ini` masqués (`security.redact`) ; fichiers de données en accès privé (`security.private`) ; import JSON hostile validé et annulé en bloc ; un plugin ne s'exécute qu'après approbation de son empreinte ; appels à Ollama sans proxy système. `config.ini`, `Data/`, `Reports/`, `Tools/` et `launcher/tor-data` ne sont jamais versionnés (`.gitignore`) ni distribués.

## Tests

```
cd launcher
python run_tests.py                 # tous les test_*.py (sans Internet), un sous-processus chacun ; code 1 si échec
python run_tests.py --integration   # + test_integration_*.py (réseau, vrai Ollama), facultatifs
```

Linux sans écran : `xvfb-run -a python run_tests.py`. Les tests unitaires utilisent des faux serveurs et des dialogues simulés. Un test d'intégration sans Ollama ni réseau affiche `SKIP` et sort avec 0. Intégration continue : `.github/workflows/tests.yml` (Windows, Linux, macOS, Python 3.12).

| Test | Couvre |
|---|---|
| `test_install.py` | installateurs vérifiés sans exécution (syntaxe bash et PowerShell, chemins, pas de `config.ini`, pas de `curl` vers `sh`) |
| `test_migration.py`, `test_graph.py` | migrations v0, v1, v2 vers la dernière version, anciens exports |
| `test_build_release.py` | archives de distribution sans fichier sensible |
| `test_local_ai.py`, `test_assistant*.py` | fournisseurs d'IA simulés, téléchargement, annulation, reprise |
| `test_exports.py` | contenu des rapports |

## Distribution

`VERSION` (racine) est la version unique. `python launcher/build_release.py [windows|mac|linux] [--out dossier]` écrit `dist/sonar-<version>-<système>.zip` (dossier `dist/` ignoré par git) à partir de `git ls-files` : seuls les fichiers suivis, avec les mêmes exclusions par système que `.github/workflows/branches-os.yml`, `.github` retiré, fins de ligne LF pour `.sh` / `.command`. Le contenu archivé est celui de l'arbre de travail ; un fichier non suivi par git (par exemple `VERSION` avant son premier commit) n'y figure pas. `.github/workflows/release.yml` (tag `v*` seulement) construit les trois archives et les joint au run comme artefacts ; il ne crée pas de release.

Utilisateur débutant : télécharger l'archive de son système, lancer l'installateur (`Installer.cmd`, `Installer.command`, `install.sh`), qui crée le raccourci. Utilisateur avancé : cloner le dépôt, `pip install -r requirements.txt`, puis `python launcher/osint_launcher.py` (ou `Noctule.bat`, `noctule.sh`, `Noctule.command`).

## Mise à jour et désinstallation

Aucun mécanisme automatique. Mise à jour : `git pull` (branche de son système) ou nouvelle archive extraite par-dessus, puis relancer l'installateur (les outils déjà présents sont sautés). `launcher/config.ini`, `Data/` et `Reports/` ne sont jamais écrasés par l'installateur ni présents dans les archives ; les migrations de la base s'appliquent au prochain démarrage. Désinstallation : supprimer le dossier de Noctule (après avoir sauvegardé `Data/` et `Reports/` si besoin), le raccourci du Bureau (`Noctule.lnk`, `noctule.desktop`, `Noctule.app`) et, sous Linux, `~/.local/share/applications/noctule.desktop`. Les paquets Python installés par `pip` et les outils installés par ailleurs (Ollama, Nmap, Tor) restent en place.
