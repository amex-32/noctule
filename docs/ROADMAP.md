# Sonar : audit et feuille de route

## Audit (30/11/2026)

État de départ : lanceur Tkinter (`launcher/osint_launcher.py`, ~800 lignes), 43 outils déclarés dans une liste Python, rapports PDF ReportLab (`report_runner.py`), recherche par nom (`name_search.py`), installeurs `install.ps1` / `install.sh`, branches par système générées par GitHub Actions, tests en assertions (`test_launcher.py`).

Points solides, conservés :
- commandes passées en liste d'arguments, jamais par un shell : pas d'injection de commande ;
- saisies validées par type (email, pseudo, numéro...), arguments commençant par `-` refusés ;
- sessionid Instagram masqué dans l'aperçu et les rapports ;
- sortie lue en continu, interface non bloquée.

Problèmes trouvés :

| Problème | Risque | Statut |
|---|---|---|
| « Arrêter » ne tuait que le processus principal : les sous-processus des outils continuaient | outils fantômes, ressources | corrigé (groupe de processus, `taskkill /T` sous Windows) |
| Aucun délai maximal : un outil bloqué tournait sans fin | blocage | corrigé (30 min par défaut, réglable par outil) |
| Une cible `..` (pseudo valide) écrivait les rapports hors de `Reports/` | écriture hors dossier | corrigé (`security.safe_dirname`) |
| Un outil qui réaffiche ses arguments pouvait écrire le cookie dans le rapport | fuite de secret | corrigé (masquage de toutes les valeurs de `config.ini`) |
| « Arrêter » pendant le démarrage de Tor lançait quand même l'outil | lancement non voulu | corrigé |
| Aucun journal d'application | diagnostic impossible | corrigé (`Data/logs/sonar.log`, tournant, secrets masqués) |
| Aucune persistance : résultats perdus à la fermeture | perte de données | corrigé (base SQLite des investigations) |
| Pas de cadre d'autorisation | usage hors cadre légal | corrigé (confirmation enregistrée à chaque nouvelle cible) |
| Le sessionid est passé en argument de Toutatis / yesitsme : visible dans la liste des processus | fuite locale | limite des outils tiers, non corrigeable côté Sonar |
| TorBot et Katana ne s'installent pas sous Python 3.13 (versions figées) | outils indisponibles | ouvert |

## Fait

- Phase 1 : sécurisation (tableau ci-dessus), module `launcher/security.py`.
- Phase 2 (socle) : `launcher/store.py`, base `Data/sonar.db` avec migrations (`PRAGMA user_version`) :
  investigations (nom, description, cible, catégories, cadre, notes, dates, archivage), chronologie des opérations,
  résultats dédupliqués avec leurs outils sources, rapports générés. Recherche, comparaison, export / import JSON.
  Chaque lancement est enregistré automatiquement dans l'investigation de la cible.

- Phase 3 : interface sombre Tkinter/ttk (`theme.py`), menu latéral, pages chargées à la demande (`docs/ui-contract.md`).
- Phase 4 : écran Investigations (liste, recherche, fiche, chronologie filtrable, archivage, suppression confirmée, export / import, comparaison) et Tableau de bord (`pages.py`).
- Phase 5 : graphe d'entités (`graph.py`) : entités et relations en base (migration v2), trois niveaux de confiance distincts, déplacement, zoom, filtres, ajout manuel, import des profils trouvés.
- Phase 6 : enrichissement passif (`enrich.py` : DNS, RDAP, crt.sh, Wayback, HIBP, Shodan, Nominatim), lancé après confirmation ; gestionnaire d'outils (état, version, dépendances) (`intel.py`).
- Phase 7 : rapports d'investigation PDF / HTML / JSON / CSV (`exports.py`), secrets masqués.
- Phase 8 : assistant IA (`assistant.py`), désactivé par défaut, Anthropic / compatible OpenAI / local ; contexte montré et confirmé avant tout envoi externe ; secrets masqués.
- Phase 9 : tests (`test_*.py`, sans réseau) et documentation.

## Limites connues

- Tests automatiques sur Windows seulement pour cette version ; l'interface v2 reste à vérifier sur macOS et Linux.
- Modules d'enrichissement testés avec des réponses simulées ; seul le DNS a été vérifié en réel (crt.sh renvoyait une erreur 502 lors du test).
- Rendu visuel des rapports PDF / HTML non vérifié à l'œil ; leur contenu est testé.
- Le gestionnaire d'outils lit encore la liste des outils dans le code (pas de fichier d'adaptateurs externe).
- Assistant IA : appels testés avec un faux client ; aucun appel réel à un fournisseur.
