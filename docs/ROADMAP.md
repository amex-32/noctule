# Noctule : audit et feuille de route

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
| Aucun journal d'application | diagnostic impossible | corrigé (`Data/logs/noctule.log`, tournant, secrets masqués) |
| Aucune persistance : résultats perdus à la fermeture | perte de données | corrigé (base SQLite des investigations) |
| Pas de cadre d'autorisation | usage hors cadre légal | corrigé (confirmation enregistrée à chaque nouvelle cible) |
| Le sessionid est passé en argument de Toutatis / yesitsme : visible dans la liste des processus | fuite locale | limite des outils tiers, non corrigeable côté Noctule |
| TorBot et Katana ne s'installent pas sous Python 3.13 (versions figées) | outils indisponibles | ouvert |

## Fait

- Phase 1 : sécurisation (tableau ci-dessus), module `launcher/security.py`.
- Phase 2 (socle) : `launcher/store.py`, base `Data/noctule.db` avec migrations (`PRAGMA user_version`) :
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

## Feuille de route v3 (phases 10 à 18)

Statuts : fait (testé), en cours, à faire.

| Phase | Contenu | Statut |
|---|---|---|
| 10 | IA locale (Ollama) : détection, installation guidée, catalogue, téléchargement, ressources | fait |
| 11 | Intelligence augmentée : analyse d'investigation, corrélations, analyse par lots, suggestions validées, chat avec sources | fait |
| 12 | Plugins et adaptateurs d'outils (fichiers de description au lieu du code) | fait |
| 13 | Enrichissement avancé | fait |
| 14 | Graphe avancé | fait |
| 15 | Rapports professionnels | fait |
| 16 | Tableau de bord et ergonomie | fait |
| 17 | Tests multi-systèmes et distribution | fait (CI verte sous Windows, Linux et macOS) |
| 18 | Documentation complète (installation par système, démarrage rapide, FAQ) | fait (liens et commandes vérifiés ; Linux et macOS non vérifiés à la main) |

### IA locale : dossier unique, textes guides, menus de l'assistant

| Sous-étape | Fichiers | Tests | Statut |
|---|---|---|---|
| « Dossier de l'IA locale » : un seul dossier choisi (ex. `D:\Amex\local_ia`) ; modèles dans `<dossier>\models`, Ollama installé dans `<dossier>\Ollama` (option officielle `/DIR` de l'installateur Windows) ; réglage `[ai] home` | `launcher/local_ai.py`, `launcher/localai_page.py`, `launcher/settings.py` | `test_local_ai.py`, `test_localai_page.py` | fait |
| « Déplacer les modèles ici » : blobs puis manifestes, jamais d'écrasement, copie vérifiée avant suppression sur un autre disque ; refusé si Ollama tourne | `launcher/local_ai.py`, `launcher/localai_page.py` | `test_local_ai.py` | fait |
| Assistant : menu des investigations (envoi bloqué sans sélection, message clair) et menu des modèles installés (« absent » marqué) | `launcher/intel.py` | `test_assistant_page.py` | fait |
| Avertissement si le réglage « Model location » de l'application Ollama (Windows, lu en lecture seule dans `%LOCALAPPDATA%\Ollama\db.sqlite`) diffère du dossier de Noctule | `launcher/local_ai.py`, `launcher/localai_page.py` | `test_local_ai.py`, `test_localai_page.py` | fait |
| Graphe : bouton « Suggestions IA » (réutilise l'onglet Suggestions de l'assistant : aperçu de l'envoi, revue, confirmation avant ajout) | `launcher/graph.py` | `test_graph.py` | fait |
| Textes gris d'aide dans les champs vides : assistant, enrichissement, graphe, investigations | `launcher/theme.py`, `launcher/intel.py`, `launcher/graph.py`, `launcher/pages.py` | tests de pages, test de fumée | fait |

Limites : installation avec `/DIR` et déplacement réel entre deux disques non testés (faux fichiers seulement) ; les modèles déjà présents ailleurs ne bougent que sur demande.

Revue de sécurité : aucun problème trouvé. Déplacement sans écrasement ni suppression avant vérification de taille ; chemin `home` validé (accessible en écriture), rangé parmi les réglages non secrets ; texte d'aide jamais écrit dans le champ (pas de faux contenu envoyé).

### Outils externes : Consensus et FOCA, import pour l'IA

| Sous-étape | Fichiers | Tests | Statut |
|---|---|---|---|
| Bloc « Outils externes » du tableau de bord : Consensus (déplacé depuis Outils) et FOCA | `launcher/pages.py`, `launcher/osint_launcher.py` | `test_dashboard.py` | fait |
| FOCA (source officielle ElevenPaths, Windows) : lancé s'il est trouvé (`[foca] path` ou `Tools/FOCA/`), sinon page officielle des versions ; aucun téléchargement ni installation | `launcher/imports.py`, `launcher/settings.py` | `test_imports.py`, `test_dashboard.py` | fait |
| « Importer un résultat… » dans une investigation : HTML, TXT, CSV, JSON, XML, MD réduits en lignes de texte propres, rangés comme résultats (`kind='import'`) et vus par l'assistant IA | `launcher/imports.py`, `launcher/pages.py` | `test_imports.py`, `test_dashboard.py` | fait |

Limites : FOCA n'a jamais été lancé pour de vrai (lancement simulé) ; il garde ses résultats dans SQL Server, il faut donc les exporter depuis FOCA avant import. Un rapport importé perd sa structure (lignes de texte seulement), 2000 lignes et 2 Mo au plus ; le contexte de l'assistant reste coupé à 12000 caractères. Bouton FOCA désactivé hors Windows, non vérifié à la main.

Revue de sécurité : 1 correction (le chemin `[foca] path` doit finir par `.exe`, jamais un script). Fichier importé lu comme texte seulement, taille bornée, caractères de contrôle retirés ; XML lu par expat 2.7.1 (protégé contre l'expansion d'entités), sans entité externe ; contenu importé traité par l'assistant comme donnée non fiable ; FOCA lancé sans shell.

### Traduction anglaise

| Sous-étape | Fichiers | Tests | Statut |
|---|---|---|---|
| `tr()` : texte source français, table anglaise, repli sur le français | `launcher/i18n.py`, `launcher/lang_en.py` | `launcher/test_i18n.py` | fait |
| Réglage `[ui] lang` (fr / en) dans les Réglages, appliqué au redémarrage | `launcher/settings.py`, `launcher/config.example.ini` | `test_i18n.py`, smoke en anglais | fait |
| Interface traduite (pages, menus, dialogues, notifications, messages d'erreur IA) | `launcher/*.py` | analyse `ast` : chaque `tr()` a sa traduction | fait |
| Documentation anglaise miroir | `docs/en/` | liens relus | fait |

Limites : restent en français les contenus de rapport et d'export, les journaux, les sorties d'outils, les erreurs de manifeste de plugin et des valeurs internes affichées comme données (niveaux de confiance, types d'entité, modèle « Synthèse »). Les tests tournent en français (`NOCTULE_LANG=fr`). Captures d'écran en français. Ancres des liens de `docs/en/` non vérifiées une à une.

Revue de sécurité : 0 correction. `format()` n'est appliqué qu'aux textes source constants, jamais à une donnée collectée ; la langue est lue via `settings.get` sans afficher `config.ini`.

### Phase 18 : documentation et README

| Sous-étape | Fichier | Vérification | Statut |
|---|---|---|---|
| README refondu : sommaire cliquable, statut des fonctionnalités (disponible, facultatif, expérimental, non vérifié, en développement), catégories et outils, investigations, graphe, rapports, IA locale ou externe, confidentialité, compatibilité, prérequis, installation, mise à jour, licence, contributions, liens ; badge de statut du workflow « Tests » | `README.md` | liens relatifs vérifiés par script | fait |
| Guides d'installation par système (étapes, prérequis, avertissements SmartScreen et Gatekeeper sans désactiver de protection, depuis les sources) | `docs/installation/windows.md`, `linux.md`, `macos.md` | commandes comparées aux scripts réels ; `bash -n` des 4 scripts | fait |
| Guide IA locale enrichi sans perte (définition, Ollama, sans clé API, hors ligne ou Internet, matériel, disque, choix, changement, suppression, désactivation, dépannage) | `docs/installation/local-ai.md` | tableau mémoire comparé à `hardware.budget_gb` et au catalogue | fait |
| Démarrage rapide en 10 étapes | `docs/QUICKSTART.md` | libellés de boutons comparés au code | fait |
| FAQ et dépannage (15 sujets demandés + licence, données, légalité, plugins) | `docs/FAQ.md` | commande `PRAGMA integrity_check` essayée sur une base temporaire | fait |
| Captures d'écran réelles (tableau de bord, investigations, graphe, rapports, IA locale), données fictives, base temporaire, `config.ini` ni lu ni écrit, capture de la fenêtre par `PrintWindow` (pas de l'écran), relues une par une | `docs/images/*.png` (largeur 1096 px) | relues à l'œil ; aucun chemin utilisateur ni donnée personnelle | fait |
| Préparation de la traduction anglaise : plan de fichiers miroir, sans traduction | `docs/en/README.md` | - | fait |

Vérifications faites (30/11/2026, Windows, Python 3.12.10) :
- liens : 133 liens relatifs de `README.md` et `docs/**` (fichiers et ancres) contrôlés par script, 0 erreur ; liens externes listés, seuls `github.com/amex-32/noctule` (dépôt, branches `windows`, `mac`, `linux`, workflow `tests.yml`) et `ollama.com/download` ont répondu (HTTP 200) ;
- commandes : `python --version`, `git --version`, `bash -n` sur `install.sh`, `Installer.command`, `launcher/noctule.sh`, `launcher/Noctule.command`, import de `tkinter` et `reportlab`, `launcher/test_install.py` ; options `-Only` (install.ps1) et `--only` / `-o` (install.sh) relues dans les scripts. Aucun installateur n'a été exécuté.

Limites : seul Windows est vérifié en local. Les guides Linux et macOS décrivent ce que font les scripts ; `install.sh` n'a jamais été exécuté sur Linux ni sur macOS pour cette phase, et son comportement sur un Python « géré par le système » (erreur pip `externally-managed-environment` sur Debian / Ubuntu récents) est signalé sans avoir été reproduit. Les messages exacts de SmartScreen, de Gatekeeper et du pare-feu varient selon les versions et n'ont pas été reproduits. Les commandes `winget`, `brew`, `apt` et le script d'installation d'Ollama n'ont pas été exécutés. Les captures sont celles de Windows. Aucun fichier de licence dans le dépôt : le README le dit sans en choisir une. Le badge « Tests » est le badge officiel de GitHub : il reflète l'état réel de la CI, y compris tant que son premier passage n'est pas confirmé.

### Phase 17 : tests, optimisation et distribution

| Sous-étape | Fichier | Test | Statut |
|---|---|---|---|
| Lanceur de tests : un sous-processus par `test_*.py`, résumé OK / FAIL, code de sortie ; `--integration` pour les tests facultatifs | `launcher/run_tests.py` | lui-même (16 fichiers de test) | fait |
| Intégration continue : Windows, Linux (`xvfb-run`), macOS, Python 3.12, permissions en lecture seule, sans secret | `.github/workflows/tests.yml` | validation YAML | fait (Windows vérifié en local ; Linux et macOS via CI, à confirmer au premier passage) |
| Installateurs vérifiés sans exécution : `bash -n`, analyseur PowerShell, chemins cités, pas de `config.ini`, pas de `curl` vers `sh` | `launcher/test_install.py` | idem | fait |
| Migrations : bases v0 et v1 jusqu'à la dernière version sans perte ; ancien export v1 (v2 : `test_graph.py`) | `launcher/test_migration.py` | idem | fait |
| Intégration facultative : vrai Ollama local (lecture seule), DNS ; `SKIP` sans Ollama ni réseau | `launcher/test_integration_ollama.py` | lancé seulement avec `--integration` | fait |
| Distribution : version unique `VERSION`, archives par système depuis `git ls-files`, workflow sur tag `v*` (artefacts, aucune release) | `launcher/build_release.py`, `.github/workflows/release.yml` | `launcher/test_build_release.py` | fait |
| Documentation technique, procédure de mise à jour et de désinstallation | `docs/architecture.md` | relue contre le code | fait |

Mesures (Windows, Python 3.12, base de 300 entités et 299 relations ; aucun code d'optimisation modifié, donc mesures identiques avant et après) :

| Point | Mesure | Décision |
|---|---|---|
| Démarrage de l'application | 334 ms ; 3,7 Mo en pic | rien à corriger |
| Rafraîchissement du tableau de bord | 14 ms | rien à corriger |
| Disposition du graphe, 300 nœuds | 582 ms ; 0,1 Mo | déjà bornée (moins d'itérations au-delà de 150 nœuds) ; 1 000 nœuds : 1,9 s |
| Rapport HTML / PDF (300 entités, 299 relations) | 7 ms / 669 ms ; 5,5 Mo en pic (PDF) | rien à corriger |

Limites : tests exécutés en local sous Windows seulement ; Linux et macOS passent la CI (`tests.yml`, 2026-11-30), sans test manuel de l'interface. `install.ps1` n'est qu'analysé (jamais exécuté), les installateurs ne sont pas lancés en test, et un `bash -n` ou une analyse PowerShell impossibles sont affichés « SKIP ». Les archives reprennent l'arbre de travail des fichiers suivis par git (un nouveau fichier, dont `VERSION`, doit être ajouté à git pour y figurer). Mise à jour et désinstallation : procédure documentée, aucun mécanisme automatique. Téléchargement, interruption et reprise d'un modèle testés avec un faux serveur Ollama (`test_local_ai.py`), jamais avec un vrai ; appels aux fournisseurs d'IA simulés. Mesures faites une seule fois sur un seul PC.

Revue de sécurité : 0 correction. Archives construites uniquement depuis `git ls-files` avec refus explicite de config.ini, Data/, Reports/, Tools/, tor-data et .env ; workflows en lecture seule (`contents: read`), sans secret, release.yml sur tag seulement et sans publication automatique.

### Phase 16 : tableau de bord et ergonomie

| Sous-étape | Fichier | Test | Statut |
|---|---|---|---|
| Fonctions pures : `dashboard_stats` (compteurs, outils disponibles / en échec via `last_error`, résultats par jour sur 14 jours, outils les plus utilisés), `histogram` (jours vides à 0), `ai_status` (aucun / local / externe + modèle, sans clé ni adresse) ; `Store.results_by_day`, `Store.tool_usage` | `dashboard.py`, `store.py` | `test_dashboard.py` | fait |
| Page Tableau de bord : cartes, histogramme Canvas aux couleurs du thème, dernières investigations (double-clic), dernières opérations, bloc Assistant IA (modèle local actif détecté dans un fil, localhost, délai court), bloc Outils en échec (clic -> Outils) | `pages.py` | `test_dashboard.py`, `smoke_app.py` | fait |
| `app.notify(texte, niveau)` : bandeau non bloquant (6 s), historique des 50 dernières (bouton « Notifications ») ; branché sur fin d'outil, rapport généré, enrichissement ; `getattr` côté pages (faux app) | `osint_launcher.py`, `pages.py`, `intel.py` | `test_dashboard.py` | fait |
| Guide de démarrage en 3 étapes (Suivant / Passer), affiché au 1er lancement (`[ui] onboarded` absent, seulement via `App(onboarding=True)` donc jamais dans les tests), ré-ouvrable depuis le tableau de bord | `dashboard.py`, `osint_launcher.py` | `test_dashboard.py` | fait |
| Paramètres en deux niveaux : « Essentiel » (assistant IA : fournisseur, modèle) et « Avancé » replié (tous les autres champs, secrets toujours masqués) | `pages.py` | `test_dashboard.py` | fait |

Limites : pas de helper central d'erreurs dans le code actuel, donc aucune refonte des messages ; pas de réglage « dossier des rapports » (il n'existe pas dans `settings.FIELDS`) ; la détection d'Ollama utilise `local_ai.version()` (délai 3 s) à chaque affichage du tableau de bord ; bandeau de notification d'un seul message à la fois.

Revue de sécurité : 1 correction (texte des notifications et des erreurs d'outils nettoyé : caractères de contrôle et bidi retirés, une ligne, 200 caractères max). Vérification visuelle du tableau de bord, des paramètres et du guide faite le 30/11/2026 sous Windows. Limites : non testé sous Linux ni macOS ; le smoke test utilise la vraie base `Data/`.

### Phase 15 : rapports professionnels

| Sous-étape | Fichier | Test | Statut |
|---|---|---|---|
| Structure PDF / HTML : couverture (« Document confidentiel »), informations, résumé exécutif sans IA, méthodologie, chronologie, résultats, entités, relations (origine, source, date, confiance, justification), sources (dates de collecte, liens http/https cliquables), niveaux de confiance, hypothèses, doublons, historique des modifications, limites, conclusion | `exports.py` | `test_exports.py` | fait |
| Modèles `TEMPLATES` : `complet`, `synthese` (couverture, infos, résumé, hypothèses, conclusion), `technique` (sans résumé exécutif) ; `write(..., template, ai_summary)` rétrocompatible | `exports.py` | `test_exports.py` | fait |
| `duplicates(data)` (casse, espaces, `www.`, slash final) ; CSV : colonnes `origine`, `justification` ajoutées à la fin ; export store : `history` joint à chaque relation (import : ignoré) | `exports.py`, `store.py` | `test_exports.py`, `test_graph.py` | fait |
| Captures .png / .jpg listées dans les rapports (10 max, 2 Mo, signature vérifiée) : miniature PDF, `data:` base64 en HTML | `exports.py` | `test_exports.py` | fait |
| Page Rapports : choix du modèle, case « Ajouter une synthèse IA (facultatif) » décochée ; service externe : texte montré et confirmation ; échec ou refus : rapport généré sans synthèse, message affiché | `pages.py` | `smoke_app.py` | fait |

Sécurité : tout texte échappé (HTML, Paragraph reportlab), liens `javascript:` jamais cliquables, secrets masqués y compris dans la synthèse IA, synthèse étiquetée « hypothèse, à vérifier ». Limites : police PDF cp1252 (caractères hors jeu retirés) ; tableaux tronqués (500 événements, 300 liens) ; la page Rapports n'a pas de test automatisé dédié ; aucune mise en page de logo.

Revue de sécurité : 2 corrections (captures lues seulement dans `Reports/`, chemins résolus ; images trop grandes refusées, 40 M pixels max). Vérification visuelle d'un exemple PDF et HTML faite le 30/11/2026. Limites : le texte visible dans une capture n'est pas masqué ; page Rapports couverte seulement par le smoke test.

### Phase 14 : graphe avancé

| Sous-étape | Fichier | Test | Statut |
|---|---|---|---|
| Migration v3 rétrocompatible : `links.reason`, `links.origin` (manuel / module / corrélation / IA / import), table `link_history` ; `link()` (reason, origin), `update_link()`, `link_history()` ; export / import avec les nouveaux champs (ancien export accepté, origine `import`) | `store.py` | `test_graph.py` (base v2 réelle migrée) | fait |
| Origines posées par les appelants : enrichissement -> `module`, corrélation -> `corrélation`, suggestion de l'IA -> `IA` en « hypothèse » avec la justification du modèle, ajout manuel -> `manuel` | `store.py`, `analysis.py`, `graph.py` | `test_graph.py`, `test_analysis.py` | fait |
| Fonctions pures : `filter_graph`, `clusters`, `export_graph` (json, graphml, dot, valeurs échappées), `compare_graphs` | `graph.py` | `test_graph.py` (injection XML / DOT) | fait |
| Page : filtres type / confiance / texte, bouton Clusters (couleur et disposition par composante), onglet Lien (origine, source, date, confiance, justification, historique, modification), relation manuelle avec justification, hypothèses en pointillés et « (hypothèse) », Exporter, Comparer | `graph.py` | `test_graph.py` (faux app, dialogues simulés) | fait |
| Validation d'une relation IA : « Valider » (après confirmation) la passe de « hypothèse » à « possible », jamais à « vérifié », et l'historique le journalise | `graph.py`, `store.py` | `test_graph.py` | fait |

Revue de sécurité : 2 corrections (import JSON hostile validé et annulé en bloc, erreur d'écriture à l'export affichée). Limites : disposition en O(n²), lente au-delà de ~3 000 entités ; l'historique n'est pas exporté (seuls origine et justification le sont) ; « Valider » ne concerne que les relations IA (origine `IA` ou source « assistant IA », donc aussi celles d'avant la migration) ; les liens créés avant la migration ont une origine vide (« inconnue ») ; l'export et le filtre « sources » portent sur le graphe affiché (filtres actifs), les secrets de `config.ini` sont masqués dans l'export ; la comparaison porte sur le type et la valeur (casse et espaces ignorés), pas sur la confiance ; la disposition en clusters est une grille de cellules (pas de recherche de communautés) ; la relation manuelle se crée par Maj + clic sur deux entités.

### Phase 13 : enrichissement avancé

| Sous-étape | Fichier | Test | Statut |
|---|---|---|---|
| Email : MX, SPF, DMARC du domaine (DoH), domaine jetable (liste locale de 22 domaines), lien email -> domaine | `enrich.py` (`email_dns`) | `test_enrich.py` | fait |
| Pseudo : nouveau type `username` ; profil GitHub public sans clé (nom, site, lieu, entreprise, création, en « possible ») ; Nominatim reste utilisable | `enrich.py` (`github`, `kind_of`), `intel.py` | `test_enrich.py` | fait |
| Téléphone : nouveau type `phone` ; module `phone` hors ligne (E.164, pays par indicatif, 69 indicatifs) | `enrich.py` | `test_enrich.py` | fait |
| IP : DNS inverse (`ptr`) et ASN / préfixe / pays / nom de l'AS (`asn`, Team Cymru via DoH) | `enrich.py` | `test_enrich.py` | fait |
| Domaine : technologies web (`webtech`, en-têtes Server / X-Powered-By, meta generator, 200 Ko, redirection vers un autre hôte refusée) ; la confirmation affiche le domaine cible | `enrich.py`, `intel.py` | `test_enrich.py` | fait |
| Corrélation entre catégories : `derive` (email -> domaine, url -> hôte) ajoutée au graphe, `ips_for_asn` | `enrich.py`, `intel.py` | `test_enrich.py` | fait |

Extracteurs : aucun extracteur d'entités n'existe dans `graph.py` / `analysis.py` (les rapports d'outils ne produisent que des URL, `report_runner.extract_links`) ; les pseudos d'URL de profils sont déjà gérés par `analysis.correlate`. Numéros de téléphone non extraits des rapports.

Revue de sécurité : 5 corrections (SSRF webtech vers IP internes et ports, caractères invisibles, plantage d'affichage, message GitHub 403, service « aucun (hors ligne) »). Limites : type de ligne et opérateur d'un numéro impossibles hors ligne ; `derive` rattache le lien à la cible (pas à l'entité source) ; `www.x` et `x` sont considérés comme le même hôte pour les redirections ; l'ASN et le PTR passent par Cloudflare DoH ; webtech : l'IP est vérifiée publique avant la requête, mais un rebinding DNS ou un proxy système peut contourner ce contrôle ; extraction de numéros depuis les rapports d'outils non faite (aucun extracteur d'entités dans les rapports) ; tout testé avec un faux accès réseau.

### Phase 12 : gestionnaire de plugins

| Sous-étape | Fichier | Test | Statut |
|---|---|---|---|
| Manifeste JSON par plugin (`plugins/<id>.json`) : nom, description, catégorie, version, saisies, commande, délai, sorties, dépendances, installation, conditions, source, licence | `plugins.py` | `test_plugins.py` | fait |
| Validation stricte (clés, tailles, chemins, interpréteurs refusés, pip à version fixe, git limité à github / gitlab / codeberg) | `plugins.py` | `test_plugins.py` | fait |
| Approbation par empreinte sha256 : manifeste modifié = à réapprouver ; rien ne s'exécute ni ne s'installe sans approbation | `plugins.py`, `intel.py` | `test_plugins.py`, `test_tools_page.py` | fait |
| Vérifier les dépendances, installer, mettre à jour (commande exacte confirmée), activer / désactiver (aussi les outils intégrés) | `plugins.py`, `intel.py` | tests | fait |
| Catalogue local (`plugins/catalog.json`) et distant (https, hôtes autorisés, sur clic) ; ajout d'un plugin depuis un fichier | `plugins.py`, `intel.py` | tests | fait |
| Dernière exécution et dernière erreur (masquée) par outil | `osint_launcher.py` | `test_tools_page.py` | fait |

Les 44 outils intégrés restent déclarés dans le code. Revue de sécurité : 8 corrections (types invalides, récursion, ids réservés, `.bat`/`.cmd` refusés, caractères invisibles, mise à jour git depuis l'adresse validée, robustesse de la page). Limites : `git clone` / `pip install` jamais lancés pour de vrai en test ; catalogue distant non testé en réseau ; page testée avec un faux `app`.

### Phase 11 : intelligence augmentée

| Sous-étape | Fichier | Test | Statut |
|---|---|---|---|
| Corrélations sans IA : valeur trouvée par plusieurs outils, même pseudo sur plusieurs plateformes, email ↔ pseudo, domaine d'email (hors webmails), pseudos proches | `analysis.py` | `test_analysis.py` | fait |
| Suggestions IA : JSON strict, types et tailles contrôlés, confiance forcée à « hypothèse », 30 au plus | `analysis.py` | `test_analysis.py` | fait |
| Validation : rien n'entre dans le graphe sans « Ajouter la sélection » ; jamais « vérifié » | `analysis.py`, `intel.py` | `test_analysis.py`, `test_assistant_page.py` | fait |
| Analyse par lots (corrélations + synthèse IA facultative), annulable, une confirmation pour tout envoi externe | `analysis.py`, `intel.py` | tests | fait |
| Discussion avec historique (10 derniers messages) et sources citées `[E<id>]` ; sources inconnues signalées | `assistant.py`, `analysis.py` | `test_assistant.py`, `test_analysis.py` | fait |

Revue sécurité (8 corrections) : ajout au graphe figé avant la confirmation, regex bornées (ReDoS), lot envoyé tel que confirmé, URL malformées tolérées, historique masqué avec les secrets actuels, caractères bidi refusés.

Limites : plateforme d'un profil estimée par les deux derniers éléments du nom d'hôte (`co.uk` mal géré) ; interface testée sans vrai fournisseur d'IA.

### Phase 10 : IA locale

| Sous-étape | Fichier | Test | Statut |
|---|---|---|---|
| Fournisseur local sur l'API native d'Ollama (`/api/chat`, `keep_alive`), anciennes adresses `/v1` acceptées | `assistant.py` | `test_assistant.py` | fait |
| État du service : binaire, version, modèles installés et chargés | `local_ai.py` | `test_local_ai.py` (faux serveur) | fait |
| Téléchargement de modèle : progression par couche, vitesse, annulation, reprise par Ollama ; suppression ; libération mémoire ; test | `local_ai.py` | `test_local_ai.py` | fait |
| Installation guidée sans terminal (Windows : installateur officiel, signature Authenticode vérifiée ; macOS : app officielle, signature Apple vérifiée ; Linux : script officiel ouvert dans un terminal, sudo demandé) ; jamais si Ollama est déjà installé | `local_ai.py` | URL et signature testées ; installation réelle non testée | fait (partiel) |
| Matériel : RAM totale et libre, CPU, GPU et VRAM, disque ; recommandation prudente | `hardware.py` | `test_local_ai.py` | fait |
| Catalogue LITE / STANDARD / ADVANCED (tailles et licences relevées sur ollama.com le 30/11/2026) | `model_catalog.py` | `test_local_ai.py` | fait |
| Page « IA locale » et premier choix (IA locale, externe, sans IA) | `localai_page.py`, `intel.py` | `test_localai_page.py`, test de fumée | fait |
| Ressources : aucun modèle chargé au démarrage, `keep_alive` réglable, mode économie (`keep_alive = 0`), une opération longue à la fois | `settings.py`, page | tests | fait |

Problèmes et limites de la phase 10 :
- Ollama n'est pas installé sur le PC de test : tout est testé avec un faux serveur Ollama ; l'installation réelle et un vrai téléchargement restent à vérifier.
- Installation macOS (zip officiel, `ditto`, `codesign`, `spctl`) écrite mais non testée.
- Linux : le script officiel demande les droits administrateur ; Noctule ne fait que l'ouvrir dans un terminal après confirmation.
- Recommandation de modèle : estimation (taille du fichier + marge), pas une mesure. Un modèle « ADVANCED » n'est conseillé que s'il tient en mémoire GPU.
- Revue de sécurité (5 problèmes corrigés et testés) : trafic local qui pouvait passer par un proxy système, redirections de l'installateur vérifiées à chaque saut, signataire Authenticode exigé exactement « Ollama Inc. », fichiers temporaires nettoyés, durée `keep_alive` validée.
- Nom exact du signataire Windows et Team ID macOS non confirmés sur un vrai installateur : en cas d'écart, l'installation est refusée (sens sûr) ; installer alors depuis https://ollama.com/download.
- Licences de `qwen3:4b` et `qwen3:14b` non vérifiées tag par tag (Apache 2.0 vérifiée pour `qwen3:8b`) ; conditions des licences Llama et Gemma à lire sur leur page.

## Limites connues

- Tests automatiques sur Windows seulement pour cette version ; l'interface v2 reste à vérifier sur macOS et Linux.
- Modules d'enrichissement testés avec des réponses simulées ; seul le DNS a été vérifié en réel (crt.sh renvoyait une erreur 502 lors du test).
- Rendu visuel des rapports PDF / HTML non vérifié à l'œil ; leur contenu est testé.
- Le gestionnaire d'outils lit encore la liste des outils dans le code (pas de fichier d'adaptateurs externe).
- Assistant IA : appels testés avec un faux client ; aucun appel réel à un fournisseur.
