# Journal des versions

## Non publié

- Recherche et Enrichissement : une recherche lancée avec une investigation ouverte y est rattachée ; l'identifiant est relié à la cible dans le graphe (lien « possible »). Le cadre légal n'est demandé qu'à la création de l'investigation. Bouton **Fermer** : la recherche suivante ouvre sa propre investigation.
- Catalogue de plugins : **Osintgram** (profil Instagram public ; clé HikerAPI payante ou session instagrapi).
- Documentation : nom de compte Windows masqué dans la capture « IA locale » et la démo ; `make_screenshots.py` le masque désormais tout seul.

## v3.6.0 (2026-12-10)

- IP / Réseau : nouvel outil **ipinfo** (localisation approximative, pays, opérateur, nom d'hôte ; sans clé). Un domaine est d'abord résolu en IP ; une plage est refusée.
- Enrichissement et Fichier / image : résultats copiables (Ctrl+C ou Cmd+C copie la valeur ; clic droit : « Copier la valeur » ou « Copier la ligne »).
- Enrichissement : nouveaux modules adresse crypto (BTC, ETH, solde BlockCypher), ipwho.is, PeeringDB, relais Tor (Onionoo), typosquatting (dnstwister), Common Crawl, RansomLook, TweetFeed, .onion (AIL), YouTube archivée, entreprises françaises ; liens pré-remplis (crypto, IP, domaine, coordonnées GPS).
- Nouvelle page **Fichier / image** (menu Analyse) : métadonnées locales (EXIF, GPS, prompt IA, PDF, Office, OpenDocument), hors ligne ; rien n'est envoyé.
- Nouvelle section **Vidéo** : sous-titres, commentaires et chat de direct YouTube.
- Web : Photon et identifiants Analytics ; Recherche rapide reconnaît clés d'API, jetons, IBAN, empreintes, cartes (pyWhat) ; 7 outils comptes et réseaux au catalogue de plugins.
- Les scans actifs (Photon, Nmap) ne sont plus lancés dans les séries « Tous les outils ».
- Rapports PDF : nouvelle mise en page (couverture, en-tête/pied de page) ; colonnes à la bonne largeur, plus de mots coupés.
- Aperçu social : Noctule au lieu de Sonar.

## v3.5.0 (2026-12-09)

- Enrichissement : les modules tournent en parallèle (8 à la fois, jamais deux appels simultanés vers le même service) ; chaque résultat s'affiche dès qu'il arrive ; délai global de 60 s, au-delà le module affiche « Délai dépassé ».
- Enrichissement : une ligne d'état par module (n résultat(s), rien trouvé, erreur, délai dépassé, depuis le cache).
- Enrichissement : nouveau module **Comptes liés à l'email** (holehe, environ 120 sites, sans les modules de récupération de mot de passe). Si la plupart des sites bloquent, une erreur claire remplace « rien trouvé ».
- Enrichissement : boutons **Chercher aussi** à la fin d'un lancement (IP, domaine, pseudo ou email trouvés) ; un clic prépare l'analyse, rien n'est envoyé sans confirmation.
- Nmap : scan aussi des IP qui ne répondent pas au ping (`-Pn` ; avant, « Host seems down » et 0 résultat) ; ports ouverts et avancement affichés pendant le scan. Windows : installer Nmap depuis nmap.org, winget ne propose que la 7.80 de 2019. Nmap est aussi cherché dans son dossier d'installation (`Program Files (x86)\Nmap`) : une mise à jour peut le retirer du PATH.

## v3.4.4 (2026-12-07)

- Assistant IA : nouveau fournisseur **Google Gemini** (clé Google AI Studio, API compatible OpenAI).
- Assistant IA : menu « Modèle » avec les modèles du fournisseur (Anthropic, OpenAI, Gemini), dans la page Assistant IA et dans les Paramètres ; un nom peut toujours être tapé à la main.
- Assistant IA : service surchargé (502/503/504) réessayé deux fois, puis deux autres modèles du même fournisseur ; délai porté à 5 minutes ; messages d'erreur avec la cause exacte (motif du service, erreur réseau).
- Linux : sur Debian, Ubuntu, Kali, Arch (Python géré par le système, PEP 668), `install.sh` crée `.venv` et y installe les dépendances ; `noctule.sh` et `Noctule.command` l'utilisent. Même chose avec le Python de Homebrew sur macOS.
- Linux : `install.sh` s'arrête s'il reste moins de 1 Go ou si `requirements.txt` échoue ; raccourci du Bureau approuvé aussi sous XFCE ; erreurs de démarrage dans `launcher/noctule.log`.
- Linux : texte à la bonne taille (DPI du bureau, `Xft.dpi`) ; nouveau réglage « Taille du texte en % » ; les boutons de la fenêtre d'envoi restent visibles avec une grande police.
- `config.ini`, l'état des plugins et les fichiers de mise à jour sont écrits d'un seul coup : un disque plein ou une coupure ne les vide plus.
- Installateurs : un clone raté ne laisse plus de dossier partiel ; relancer l'installateur réessaie l'outil.

- Page Outils : bouton **Ajouter depuis GitHub…** (adresse du dépôt, nom, section, type de saisie, commande) et bouton **Tutoriel**. Nouveau tutoriel [ajouter-un-outil.md](ajouter-un-outil.md).
- Recherche : pendant la frappe, les outils adaptés à la cible s'affichent en cartes sous la barre (6 au plus) ; un clic choisit l'outil sans le lancer.
- Windows : le logo de Noctule s'affiche dans la barre des tâches, au lieu de celui de Python.
- Toutatis, yesitsme et instagrapi sont désactivés par défaut : Instagram refuse leurs appels, et leur collecte est contraire aux conditions de Meta. Ils se réactivent dans la page Outils.
- Nmap demande une confirmation avant chaque scan, avec un rappel de la loi.
- Enrichissement : mentions de source obligatoires (HIBP, OpenStreetMap, ipinfo...) en bas de la page ; la confirmation rappelle que les conditions des services s'appliquent.
- Paramètres : un lien « Conditions » à côté des clés HIBP, Shodan et EmailRep.
- Nouveau [THIRD_PARTY.md](../THIRD_PARTY.md) : dépôt et licence de chaque outil, conditions de chaque service.

- Sonar devient **Noctule** : le nom « Sonar » est une marque logicielle de SonarSource. Votre base `Data/sonar.db` est reprise automatiquement sous `Data/noctule.db` au premier lancement, et les anciens exports JSON restent importables. Les archives de mise à jour gardent le nom `sonar-*` pour que les versions installées se mettent à jour. Lanceurs : `Noctule.bat`, `Noctule.command`, `noctule.sh` (les anciens raccourcis continuent de marcher).
- Nouveau [docs/LEGAL.md](LEGAL.md) : usages permis, interdits, RGPD, conditions des services tiers, attributions.
- Enrichissement : le User-Agent envoyé aux services indique le projet et son lien (politique de Nominatim).

## v3.4.3 (2026-12-01)

- Assistant : l'IA peut chercher sur le web (DuckDuckGo), au-delà des outils : mentions, forums, articles, dépôts. Elle lit ensuite les résultats utiles. Au plus 3 recherches par tour, seulement sur une donnée déjà connue. Si le modèle ne demande rien, Sonar cherche lui-même la cible.
- Assistant : recherches web et lectures de page passent par Tor (démarré au besoin, résolution DNS par Tor) ; ni le moteur ni les sites ne voient votre IP. Sans Tor : accès direct, signalé.
- IA locale : le mode réflexion (qwen3, deepseek) est coupé pour l'enquête ; une enquête en plusieurs tours prend beaucoup moins de temps. Un Ollama qui refuse l'option reçoit la requête sans elle.
- Assistant : les pages anti-robot (Cloudflare, « Client Challenge »…) comptent comme non vérifiées, plus comme profils lus ; le pied de réponse résume les pages lues (profils lus, comptes absents, non vérifiables).

## v3.4.2 (2026-12-01)

- Assistant : chaque page lue reçoit un verdict (profil lu, compte absent, accès refusé, page en JavaScript). Les comptes absents sont signalés comme faux positifs des outils, au modèle comme dans le pied de réponse ; sans profil confirmé, le modèle doit le dire au lieu d'inventer des comptes.
- Le raisonnement interne des modèles (balises `<think>` de qwen3, deepseek) n'apparaît plus dans les réponses.

## v3.4.1 (2026-12-01)

- Assistant : si le modèle ne demande aucune action (petits modèles locaux), Sonar lit lui-même jusqu'à 4 profils trouvés (ceux qui portent le pseudo d'abord) et lui demande de les analyser, au lieu d'une réponse générique.
- Liens parasites retirés des résultats et du contexte de l'IA : fichiers statiques (images, scripts) et liens de dons des auteurs d'outils.
- Les notes de l'enquête sont présentées à l'IA comme notes de l'utilisateur, pouvant contenir d'anciennes réponses non vérifiées.

## v3.4.0 (2026-12-01)

### Assistant
- L'IA locale mène l'enquête elle-même : elle lit les pages de profil trouvées (nom affiché, bio, lieu, liens), pivote sur chaque nouvelle donnée et recoupe avant de conclure. Jusqu'à 4 outils et 4 pages par tour, 5 tours. La lecture de page ne vise que des adresses publiques déjà trouvées.
- Conclusion orientée cible (identité probable, lieux, comptes confirmés, avec preuve et niveau de confiance) au lieu d'un résumé outil par outil.
- Contexte du modèle local élargi à 16 384 jetons : Ollama coupait l'enquête et les résultats d'outils à 2-4k jetons. Demande plus de mémoire vive ou vidéo.

## v3.3.0 (2026-12-01)

### Assistant
- Les réponses ne suivent plus un modèle figé (« Faits / Correspondances / Hypothèses » à chaque fois) : l'IA répond à la question posée, trie et classe les pistes, et marque les hypothèses dans le texte. Elle répond dans la langue de la question.
- L'IA locale peut lancer elle-même les outils installés de recherche passive pour vérifier ses pistes (au plus 3 lancements par tour, 3 tours ; cible déjà présente dans la question ou l'enquête ; résultats ajoutés à l'investigation). Case à décocher et bouton « Arrêter » sur la page Assistant.
- Les requêtes d'API interrogées par les outils (Blackbird : inscription, `email_available`, `lookup`...) ne sont plus enregistrées comme résultats ni envoyées à l'IA comme des faits (entités comprises).
- L'IA lance d'abord les outils pour « qui est derrière », « approfondis » ou « vérifie » ; un nom d'outil approché (« Blackbird ») est reconnu, et un lancement refusé lui est renvoyé avec les noms exacts pour qu'elle corrige.

## v3.2.1 (2026-12-01)

### IA locale
- Retirés du catalogue : `dolphin3`, `dolphin-mistral`, `huihui_ai/qwen3-abliterated:8b` (modèles de discussion libre et de roleplay, hors sujet pour l'OSINT). Reste un seul modèle sans restriction, orienté cybersécurité : `huihui_ai/foundation-sec-abliterated:8b`.

## v3.2.0 (2026-12-01)

### IA locale
- Catalogue : 7 modèles ajoutés (`mistral-nemo`, `gemma3:12b`, `qwen3:30b-a3b`, `dolphin3`, `dolphin-mistral`, `huihui_ai/qwen3-abliterated:8b`, `huihui_ai/foundation-sec-abliterated:8b`). Les modèles **sans restriction** (filtres de refus retirés) sont signalés dans la colonne Usage, jamais conseillés d'office, et un avertissement s'affiche avant leur téléchargement.

## v3.1.0 (2026-12-01)

### Mises à jour
- Mise à jour intégrée (`launcher/updater.py`) : vérification au démarrage avec accord demandé une fois, bouton « Vérifier maintenant » dans Paramètres ; installation sur confirmation par `git pull --ff-only` ou par l'archive officielle (hôtes GitHub seulement, chemins vérifiés, `config.ini`, `Data/`, `Reports/`, `Tools/` jamais touchés, sauvegarde dans `Data/updates/`). Test `test_updater.py`.

### Assistant
- Les réponses de l'IA s'affichent mises en forme (titres, gras, italique, code, listes, citations) au lieu du Markdown brut (`###`, `**`, `- `). Module `launcher/mdview.py`, test `test_mdview.py`.

## v3.0.0 (2026-12-01)

### Dépôt GitHub
- Licence MIT (`LICENSE`).
- `SECURITY.md` (signalement privé des failles), `CONTRIBUTING.md`, modèles d'issue (bug, idée) et de pull request.
- Dependabot (pip, GitHub Actions).
- README : GIF de démo, badges licence, version, systèmes, données locales.

### IA locale et ergonomie
- README : encadré « Tout est local » (aucun compte, aucun accès, données sur l'ordinateur).
- « Dossier de l'IA locale » : tout dans un seul dossier (modèles dans `models`, Ollama dans `Ollama`) ; nouveau réglage `[ai] home`.
- « Déplacer les modèles ici » : rapatrie les modèles existants sans écrasement.
- Assistant : menu des investigations et menu des modèles installés.
- Page « IA locale » : avertissement si le dossier des modèles de l'application Ollama (Windows, « Model location ») diffère de celui de Sonar ; cause fréquente du 404.
- Textes gris d'aide dans les champs vides (assistant, enrichissement, graphe, investigations).
- Graphe : bouton « Suggestions IA » ; l'IA propose entités et liens, rien n'est ajouté sans revue et confirmation.
- Assistant, discussion : suivi pendant l'attente (barre animée, étapes, temps écoulé, durée de la réponse) ; textes gris dans les onglets Entité et Lien du graphe.

### Corrections
- GitSint (email) : « aucun compte GitHub » n'est plus signalé comme un échec (l'outil sort en code 1) ; c'est un résultat, avec son rapport.
- Assistant IA local : délai porté de 2 à 10 min (chargement du modèle et réponse entière) ; le message de dépassement conseille un modèle plus léger. Les erreurs inattendues sont tracées dans le journal.
- « Déplacer les modèles ici » déplace aussi `manifests-v2` et `metadata` (Ollama récent) ; sans eux, les modèles déplacés n'étaient pas vus.
- Assistant IA local : une erreur 404 d'Ollama (modèle absent du dossier qu'il lit) donne un message clair au lieu de « Erreur HTTP 404 ».

### Outils externes
- Bloc « Outils externes » dans le tableau de bord : Consensus (déplacé depuis la page Outils) et FOCA (Windows ; lancé s'il est installé, sinon lien vers sa page officielle).
- Nouveau réglage avancé `[foca] path`.
- « Importer un résultat… » dans une investigation : un rapport Consensus ou un export FOCA devient un résultat, visible par l'assistant IA comme donnée.

### Traduction anglaise
- Interface en anglais : choix de la langue (fr / en) dans les Réglages, appliqué au redémarrage ; texte français gardé si une traduction manque.
- Documentation anglaise : `docs/en/` (README, démarrage rapide, FAQ, installation par système, IA locale, plugins).
- Test `launcher/test_i18n.py` : chaque texte traduisible a sa version anglaise.
- CI verte sous Windows, Linux et macOS.

### Phase 18 : documentation
- README refondu : sommaire, statut de chaque fonctionnalité, catégories et outils, investigations, graphe, rapports, IA locale ou externe, confidentialité, compatibilité, installation, mise à jour, licence (pas encore de licence), contributions, badge de statut du workflow « Tests ».
- Nouveaux guides : `docs/installation/windows.md`, `linux.md`, `macos.md`, `docs/QUICKSTART.md`, `docs/FAQ.md` ; `docs/installation/local-ai.md` enrichi (hors ligne ou Internet, matériel, disque, changement, suppression, désactivation, dépannage).
- Captures d'écran réelles à données fictives dans `docs/images/` ; préparation de la documentation anglaise (`docs/en/README.md`).
- Liens relatifs et commandes citées vérifiés ; Linux et macOS non vérifiés à la main.

### Phase 17 : tests et distribution
- `launcher/run_tests.py` lance tous les tests (`--integration` pour ceux qui touchent au réseau ou à un vrai Ollama, facultatifs) ; intégration continue sur Windows, Linux et macOS (`.github/workflows/tests.yml`).
- Nouveaux tests : installateurs (sans exécution), migrations v0 / v1 et ancien export, archives de distribution, intégration Ollama / DNS facultative.
- `VERSION` et `launcher/build_release.py` : archives `dist/sonar-<version>-<système>.zip` sans `config.ini`, `Data/`, `Reports/` ni `Tools/` ; workflow `release.yml` sur tag `v*` (artefacts, aucune release).
- Documentation technique : `docs/architecture.md` (modules, base, sécurité, tests, build, mise à jour, désinstallation).

### Phase 16 : tableau de bord et ergonomie
- Tableau de bord : nombre d'investigations, résultats, entités, outils disponibles et en échec ; histogramme des résultats sur 14 jours ; dernières investigations (double-clic) et opérations ; état de l'assistant IA et modèle local actif (détecté en arrière-plan) ; liste cliquable des outils en échec.
- Notifications : bandeau non bloquant en bas de la fenêtre (fin d'outil, rapport généré, enrichissement terminé) et historique des 50 dernières (bouton « Notifications »).
- Guide de démarrage en 3 étapes au premier lancement, ré-ouvrable depuis le tableau de bord (« Guide de démarrage »).
- Paramètres : niveau « Essentiel » (assistant IA) visible, niveau « Avancé » replié ; aucun champ retiré, secrets toujours masqués.
- Nouveau module `dashboard.py`, nouveau test `test_dashboard.py`.

### Phase 15 : rapports professionnels
- Rapports PDF / HTML en sections numérotées : couverture, informations, résumé exécutif (sans IA), méthodologie, chronologie, résultats, entités, relations (origine, source, date, confiance, justification), sources, niveaux de confiance, hypothèses, doublons, historique des modifications, limites, conclusion.
- Trois modèles (complet, synthèse, technique) ; synthèse IA facultative, étiquetée « hypothèse, à vérifier », masquée des secrets, confirmée avant tout envoi externe ; le rapport est généré même si l'IA échoue.
- Captures .png / .jpg incluses en miniature ; CSV : colonnes origine et justification ; export JSON des relations avec leur historique.
- Tests dans `test_exports.py` (ordre des sections, hypothèses, doublons, échappement, liens `javascript:`, PDF, image).

### Phase 14 : graphe avancé
- Chaque relation conserve origine (manuel, module, corrélation, IA, import), source, date, confiance et justification ; historique des modifications (migration v3 rétrocompatible, anciens exports importables).
- Page Graphe : filtres type / confiance / texte, clusters, panneau d'un lien (modification de la confiance et de la justification), relation manuelle avec justification, hypothèses en pointillés avec la mention « (hypothèse) », export JSON / GraphML / DOT, comparaison avec une autre investigation.
- Relations proposées par l'IA : toujours « hypothèse » ; le bouton « Valider » les passe en « possible » après confirmation, jamais en « vérifié », et le journalise.
- Tests dans `test_graph.py` (fonctions pures, export échappé, migration depuis une base v2, page avec dialogues simulés).

### Phase 13 : enrichissement avancé
- Email : DNS du domaine (MX, SPF, DMARC) et détection de domaine jetable. Pseudo : profil GitHub public. Téléphone : format E.164 et pays, hors ligne. IP : DNS inverse et ASN. Domaine : technologies web.
- Nouveaux types de cible `username` et `phone` ; liens dérivés (email -> domaine, url -> hôte) ajoutés au graphe.
- Tests dans `test_enrich.py` (faux accès réseau).

### Phase 12 : gestionnaire de plugins
- Plugins décrits par un fichier JSON (`plugins/`), validés, approuvés par l'utilisateur (empreinte sha256) avant toute exécution.
- Page Outils : source, dernière exécution, vérification des dépendances, installation et mise à jour confirmées, activation / désactivation, catalogue, ajout d'un plugin.
- Nouveau module `plugins.py` ; tests `test_plugins.py`, `test_tools_page.py` ; documentation `docs/plugins.md`.

### Phase 11 : intelligence augmentée
- Assistant en trois onglets : Discussion (historique, sources citées), Suggestions, Analyse par lots.
- Corrélations automatiques sans IA ; suggestions de l'IA toujours en « hypothèse » et ajoutées au graphe seulement après validation.
- Nouveau module `analysis.py` ; tests `test_analysis.py`, `test_assistant_page.py`.

### IA locale : dossier des modèles
- Choix du dossier où sont téléchargés les modèles (page « IA locale », réglage `[ai] models_dir`), transmis à Ollama ; option Windows `OLLAMA_MODELS`.

### Phase 10 : IA locale
- Page « IA locale » : matériel détecté, modèle conseillé, état d'Ollama, installation guidée, catalogue LITE / STANDARD / ADVANCED, téléchargement avec progression, annulation et reprise, suppression, test, activation, libération de la mémoire.
- Premier choix dans « Assistant IA » : IA locale, IA externe ou sans IA.
- Fournisseur local sur l'API native d'Ollama ; modèle par défaut `qwen3:8b` ; nouveau réglage `[ai] keep_alive` et mode économie.
- Nouveaux modules : `local_ai.py`, `hardware.py`, `model_catalog.py`, `localai_page.py` ; tests `test_local_ai.py`, `test_localai_page.py`.
- Documentation : `docs/installation/local-ai.md`.

## v2 (phases 3 à 9)
- Interface sombre avec menu latéral, investigations, graphe d'entités, enrichissement passif, gestionnaire d'outils, rapports PDF / HTML / JSON / CSV, assistant IA optionnel, tests sans réseau.
- Revue de sécurité : injection CSV, masquage des secrets dans les exports, redirections refusées pour l'assistant, https obligatoire pour un service externe.

## v1 (phases 1 et 2)
- Sécurisation du lanceur (arrêt des sous-processus, délai maximal, chemins de rapports, masquage des secrets, journal).
- Base SQLite des investigations.
