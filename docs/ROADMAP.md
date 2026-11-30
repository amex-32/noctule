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

## Phases suivantes

3. Interface : thème sombre, navigation latérale. Choix retenu : rester sur Tkinter/ttk (aucune dépendance lourde, même code sur les 3 systèmes). Migration PySide6 seulement si le graphe l'exige.
4. Écrans Investigations : liste, recherche, fiche (notes, chronologie filtrable, résultats, rapports), archivage, suppression confirmée, export / import, comparaison. Le stockage est prêt.
5. Entity Graph : entités typées (pseudo, email, profil, domaine, IP...), relations avec niveau de confiance (vérifié / possible / hypothèse), canevas avec déplacement, zoom, filtres.
6. Gestionnaire d'outils : déclaration des outils hors du code (adaptateurs : commande, cibles, délai, formats de sortie JSON / CSV / TXT), vérification d'installation et de version, enrichissement (DNS/MX, RDAP, crt.sh, Wayback) sans scan intrusif automatique.
7. Rapports : couverture, résumé, méthodologie, chronologie, résultats par catégorie, sources, confiance, limites ; export PDF / HTML / JSON / CSV.
8. Assistant IA : désactivé par défaut, fournisseur configurable ou modèle local, confirmation avant tout envoi externe, hypothèses jamais présentées comme des faits.
9. Tests multi-systèmes et documentation.
