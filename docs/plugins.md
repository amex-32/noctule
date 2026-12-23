# Plugins

Un plugin ajoute un outil à Noctule sans modifier le code : un fichier JSON (le manifeste) dans `noctule/plugins/<id>.json`.
Gestion dans la page **Outils** (installer, mettre à jour, activer, approuver, catalogue).
Le plus simple : le bouton **Ajouter depuis GitHub…**, expliqué pas à pas dans [ajouter-un-outil.md](ajouter-un-outil.md).

## Manifeste

| Champ | Obligatoire | Règle |
|---|---|---|
| `id` | oui | `[a-z0-9_-]`, 40 caractères au plus ; égal au nom du fichier (`<id>.json`) ; ni `state`, `catalog`, nom de périphérique Windows (`con`, `nul`, `com1`...) ni nom d'un outil intégré |
| `name` | oui | nom affiché (60 caractères), unique parmi les outils |
| `description` | non | 500 caractères |
| `category` | oui | une catégorie de Noctule ou une nouvelle (30 caractères) |
| `version` | oui | texte (30 caractères) |
| `input` | oui | type de saisie : `email`, `pseudo`, `phone`, `host`, `domain`, `name`, `url`... (clés de `INPUTS`) |
| `extra` | non | saisies suivantes (2 au plus), pour `{target2}`, `{target3}` |
| `folder` | non | dossier dans `Tools/`, relatif, sans `..` ni chemin absolu ; dossier de travail du plugin |
| `cmd` | oui | liste de textes. `cmd[0]` : `python`, un nom d'exécutable simple, ou un chemin relatif au dossier du plugin (interpréteurs et hôtes de script refusés : `cmd`, `powershell`, `node`, `wscript`... ; scripts `.bat`, `.cmd`, `.ps1`, `.vbs`... refusés, y compris un nom simple résolu en `.cmd` au lancement). Marqueurs : `{target}` `{target2}` `{target3}` `{outdir}` seulement |
| `timeout` | non | secondes (1 à 86400) ; `null` = jamais d'arrêt ; absent = 30 min |
| `outputs` | non | parmi `text`, `pdf`, `csv`, `json`, `html` |
| `dependencies` | non | `{"python": ["module"], "binaries": ["programme"]}` (modules de premier niveau) |
| `install` | non | un seul de `{"pip": "paquet==version"}`, `{"requirements": "requirements.txt"}`, `{"git": "https://..."}` |
| `terms` | non | conditions d'utilisation (4000 caractères), montrées à l'approbation |
| `source`, `license` | non | URL https du projet, licence |

Les clés inconnues sont refusées. `git` n'accepte que `github.com`, `gitlab.com` et `codeberg.org` en https.
`git` et `requirements` demandent `folder`.

```json
{
  "id": "socialscan",
  "name": "Socialscan",
  "description": "Vérifie si un email est utilisé sur des services en ligne.",
  "category": "Email",
  "version": "1.4.2",
  "input": "email",
  "folder": "socialscan",
  "cmd": ["python", "-m", "socialscan", "{target}"],
  "timeout": 300,
  "outputs": ["text"],
  "dependencies": {"python": ["socialscan"], "binaries": []},
  "install": {"pip": "socialscan==1.4.2"},
  "terms": "N'utiliser que dans un cadre légal.",
  "source": "https://github.com/iojw/socialscan",
  "license": "MIT"
}
```

Un manifeste invalide (JSON cassé, fichier de plus de 64 Ko, champ refusé) apparaît dans la page Outils avec l'état
« invalide » ; « Dernière exécution » liste les erreurs. Il n'est jamais chargé.

## Approbation et état

Un plugin devient un outil de la page Recherche seulement s'il est **valide, approuvé et activé**.

- **Approuver** montre le manifeste complet, la commande et les conditions d'utilisation. L'approbation enregistre le
  sha256 du fichier. Si le fichier change, l'approbation tombe : le plugin est de nouveau « non approuvé ».
- L'état est dans `noctule/plugins/state.json` (ignoré par git) : pour chaque outil (nom pour un outil intégré, `id` pour
  un plugin) `enabled`, `approved_sha256`, `last_run` (date, code retour, rapport), `last_error` (dernières lignes de
  la sortie si le code retour n'est pas 0, secrets masqués). Écriture atomique.
- **Désactiver** un outil intégré le masque de la page Recherche (le code ne change pas).
- Installation et mise à jour demandent un plugin approuvé, affichent la **commande exacte** et attendent une
  confirmation. Elles tournent dans un fil, sans shell, la sortie va dans la zone de texte de la page, « Annuler »
  arrête le processus. `git clone` ne s'exécute jamais si le dossier existe déjà ; la mise à jour est `git pull --ff-only` depuis l'adresse du manifeste (pas depuis l'origin locale)
  ou `pip install -U`.

## Sécurité

- Aucun code de plugin n'est lancé sans clic : ni au chargement, ni à la vérification des dépendances
  (modules cherchés sans être importés, programmes cherchés dans le PATH).
- Un plugin approuvé exécute du code sur ta machine avec tes droits : lis la commande et la source avant d'approuver.
- Aucune requête réseau sans clic et confirmation. Seule exception de principe : le téléchargement du catalogue.
- Les plugins ne sont pas inclus dans « ★ Tous les outils ».

## Ajouter un plugin

- **Ajouter un plugin…** : choisis un fichier `.json`. Il est validé puis copié dans `plugins/<id>.json`, non approuvé.
  Si l'`id` existe déjà, Noctule demande confirmation avant de remplacer (nouvelle approbation nécessaire).
- **Catalogue…** : liste `plugins/catalog.json` (livré : osgint, gitcolombo, Masto, Prot1ntelligence, Instaloader, Osintgram, gallery-dl,
  dnstwist, et Socialscan marqué « exemple » ; versions pip fixées, essayées le 2026-12-09 ;
  osgint, Prot1ntelligence et Osintgram viennent de Git, sans version fixée ; Osintgram pas encore essayé). « Ajouter » écrit le manifeste,
  non approuvé, sans rien télécharger ni lancer.
- Catalogue distant : renseigne `catalog_url` dans la section `[plugins]` de `config.ini` (Paramètres), puis
  « Télécharger le catalogue distant… » (confirmation avec l'adresse). Seules les adresses https sur
  `raw.githubusercontent.com` et `github.com` sont acceptées (redirections comprises), 1 Mo au plus ; les entrées
  invalides sont ignorées. Vide = catalogue local seulement.

Format du catalogue : `{"catalog": 1, "plugins": [{"example": true, "manifest": { ... }}]}`.
