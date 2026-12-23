# Contrat des pages de l'interface

Chaque page est une classe `ttk.Frame` : `__init__(self, master, app)` construit ses widgets, `refresh(self)` recharge
les données (appelée à chaque affichage de la page et quand l'investigation active change). La page affiche
son propre titre (`ttk.Label(..., style='Title.TLabel')`). Aucune page ne bloque le fil Tk : tout appel réseau ou
sous-processus passe par un `threading.Thread(daemon=True)` et revient avec `app.ui(fn, *args)`.

Objet `app` (fenêtre principale, `osint_launcher.App`) :

| Membre | Rôle |
|---|---|
| `app.db` | `store.Store` (investigations, events, results, reports, entities, links ; voir `store.py`) |
| `app.active` | id de l'investigation active, ou `None` |
| `app.set_active(inv_id)` | change l'investigation active (en-tête et pages rafraîchis) |
| `app.show(name)` | affiche une page : `dashboard`, `investigations`, `search`, `graph`, `enrich`, `file`, `tools`, `reports`, `localai`, `assistant`, `settings` |
| `app.search_category(cat)` | ouvre la page Recherche sur une catégorie de `CATEGORIES` |
| `app.ui(fn, *args)` | exécute `fn(*args)` sur le fil Tk (sûr depuis un autre fil) |
| `app.notify(text, level='info')` | bandeau non bloquant (`info`, `ok`, `error`), fil Tk seulement (sinon `app.ui(app.notify, ...)`) ; facultatif pour les pages (`pages._notify`) |
| `app.secrets()` | valeurs de `config.ini` à masquer (à passer à `exports.write`, à `security.redact`) |
| `app.open_investigation(target)` | investigation où ranger une recherche : l'active, sinon la plus récente sur la cible, sinon `None` |
| `app.ensure_investigation(target, categories='', confirmed=False)` | rend active et retourne l'investigation de `open_investigation` (un autre identifiant est relié à la cible, lien « possible ») ; s'il n'y en a pas, la crée après confirmation du cadre légal (`confirmed` : déjà demandée) ; `None` si refus |
| `app.close_investigation()` | plus d'investigation active : la recherche suivante ouvre la sienne |
| `app.fonts` | `{'base','title','h2','mono','big'}` |
| `app.L` | module `osint_launcher` : `TOOLS`, `CATEGORIES`, `INPUTS`, `tool_folder`, `install_command`, `open_console`, `open_path`, `resolve_exe`, `REPORT_DIR`, `rr` (`report_runner`) |
| `app.log` | `logging.Logger` (secrets masqués) |

Modules : `theme` (`C` couleurs, `CONF` couleur par confiance, `scrolled`, `text_dialog`), `settings`
(`FIELDS`, `get`, `put`, `ai_config`), `enrich`, `exports`, `assistant`, `security`.

Confiance : `store.CONFIDENCE = ('vérifié', 'possible', 'hypothèse')`. Les trois niveaux sont toujours affichés
séparément ; une hypothèse n'est jamais présentée comme un fait.

## Textes de l'interface (`tr`)

Les textes source restent en français. Tout texte affiché passe par `i18n.tr(texte, **champs)` : en langue « en » il renvoie la traduction de `launcher/lang_en.py` (dictionnaire `EN`), sinon le français ; un texte sans traduction reste en français (jamais d'erreur). Les champs variables sont des champs de format : `tr('{n} résultat(s)', n=3)`. Les valeurs internes comparées dans le code (catégories, états, niveaux de confiance, clés) restent en français : on ne traduit qu'à l'affichage. Langue : réglage `[ui] lang` (`fr` ou `en`, défaut `fr`, champ « Langue » de la page Paramètres), lu au démarrage ; la variable d'environnement `NOCTULE_LANG` est prioritaire. `launcher/test_i18n.py` vérifie que chaque littéral passé à `tr()` a une traduction anglaise : ajouter l'entrée dans `EN` avec le texte.
