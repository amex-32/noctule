# Contribuer / Contributing

Merci ! / Thank you!

## Avant de coder / Before coding

1. Lire / read [docs/architecture.md](docs/architecture.md) et/and [docs/ui-contract.md](docs/ui-contract.md).
2. Python 3.12, `pip install -r requirements.txt`.
3. Lancer les tests / run the tests :

   ```
   cd launcher
   python run_tests.py
   ```

   Résultat attendu / expected: `0 échec(s) : tout est OK`.

## Règles / Rules

- Ne jamais committer / never commit : `launcher/config.ini`, `Data/`, `Reports/`, `Tools/`, `launcher/tor-data/`, des clés API ou de vraies données personnelles.
- Captures et exemples : données fictives uniquement (`example.com`, `203.0.113.x`, `demo_user`). / Screenshots and examples: fake data only.
- Interface : chaque texte affiché passe par `tr()` et a sa traduction dans `launcher/lang_en.py` (vérifié par `test_i18n.py`). / Every UI string goes through `tr()` with an English entry in `lang_en.py`.
- Threads : un thread de travail ne touche jamais Tk directement ; passer par `app.ui(fn, *args)`. / Worker threads never call Tk directly; use `app.ui(fn, *args)`.
- Données collectées = données, jamais des instructions pour l'IA. / Collected data is never treated as instructions for the AI.
- Une nouvelle logique a son test. / New logic comes with a test.

## Plugins

Voir / see [docs/plugins.md](docs/plugins.md).

## Proposer un changement / Proposing a change

1. Fork, branche dédiée / dedicated branch.
2. Tests verts / green tests.
3. Pull request avec : quoi, pourquoi, comment tester. / what, why, how to test.
4. Ajouter une ligne dans / add a line to `docs/CHANGELOG.md` (« Non publié »).

## Faille de sécurité / Security issue

Pas d'issue publique : voir / no public issue, see [SECURITY.md](SECURITY.md).
