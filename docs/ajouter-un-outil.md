# Ajouter un outil soi-même

Noctule peut lancer un outil OSINT qui n'est pas dans sa liste. Il suffit de lui décrire l'outil : où le trouver, dans quelle section le ranger, quoi lui donner en entrée et comment le lancer. Cette description s'appelle un **plugin**.

Vous n'avez pas besoin de modifier le code de Noctule.

## Méthode simple : depuis GitHub

1. Ouvrez la page **Outils** (menu Analyse).
2. Cliquez sur **Ajouter depuis GitHub…**.
3. Remplissez le formulaire :
   - **Adresse du dépôt** : par exemple `https://github.com/propriétaire/projet`. GitLab et Codeberg marchent aussi.
   - **Nom affiché** : le nom dans les listes. Vide = le nom du dépôt.
   - **Section** : où l'outil apparaît (Email, Pseudo, Téléphone...). Vous pouvez taper un nouveau nom pour créer une section.
   - **Type de saisie** : ce que l'outil attend (un e-mail, un pseudo, un domaine...). Noctule vérifie la saisie avant de lancer.
   - **Commande** : la commande indiquée dans le README de l'outil, avec `{target}` à la place de la cible.
   - **Description** : facultative, une phrase qui dit ce que fait l'outil.
4. Cliquez sur **Ajouter**. L'outil apparaît dans la liste avec l'état « non approuvé ». Rien n'est encore téléchargé.
5. Sélectionnez-le, puis cliquez sur **Approuver**. Noctule montre la commande exacte : lisez-la.
6. Cliquez sur **Installer**. Noctule copie le dépôt dans `Tools/<nom du dépôt>` (commande `git clone`, Git doit être installé).
7. Si l'outil a besoin de bibliothèques Python (fichier `requirements.txt` dans le dépôt), installez-les une fois : **Ouvrir le dossier**, puis dans un terminal ouvert dans ce dossier : `python -m pip install -r requirements.txt`.
8. Cliquez sur **Vérifier**, puis sur **Utiliser** : l'outil s'ouvre dans la page Recherche, prêt à être lancé.

## Écrire la commande

Prenez la commande du README de l'outil et remplacez la cible par `{target}`.

- README : `python main.py jdoe@mail.com` → commande : `python main.py {target}`
- README : `python -m monoutil --user jdoe` → commande : `python -m monoutil --user {target}`
- README : `python scan.py -t jdoe -o rapport.json` → commande : `python scan.py -t {target} -o {outdir}/rapport.json`

Les marqueurs possibles :

- `{target}` : la cible saisie. **Obligatoire.**
- `{outdir}` : le dossier des rapports, si l'outil écrit un fichier.

Règles :

- La commande se lance dans le dossier de l'outil (`Tools/<nom du dépôt>`).
- Le premier mot doit être `python`, un programme installé (par exemple `nmap`) ou un chemin dans le dossier de l'outil.
- Séparez les dossiers avec `/`, pas `\`. Mettez entre guillemets un argument qui contient des espaces.
- Pour votre sécurité, Noctule refuse les scripts `.bat`, `.cmd`, `.ps1`, et les interpréteurs comme `cmd` ou `powershell`.

## Exemple complet

Pour l'outil Socialscan, qui vérifie si un e-mail est utilisé sur des services en ligne :

- Adresse du dépôt : `https://github.com/iojw/socialscan`
- Nom affiché : `Socialscan`
- Section : `Email`
- Type de saisie : `Email`
- Commande : `python -m socialscan {target}`

Puis Approuver, Installer, et dans le dossier de l'outil : `python -m pip install .`

## Modifier ou supprimer un outil ajouté

Le plugin est un fichier texte : `plugins/<id>.json`. **Ouvrir le dossier** dans la page Outils y mène.

- Pour le modifier, éditez le fichier. L'approbation tombe : approuvez-le de nouveau.
- Pour le supprimer, supprimez le fichier, puis le dossier `Tools/<nom du dépôt>` si vous n'en voulez plus.

## Méthode avancée : écrire le fichier vous-même

Pour un outil installé avec `pip`, un délai maximal, plusieurs saisies ou des conditions d'utilisation à afficher, écrivez le fichier JSON vous-même. Ensuite, utilisez **Ajouter un plugin…**. Tous les champs sont décrits dans [plugins.md](plugins.md).

```json
{
  "id": "socialscan",
  "name": "Socialscan",
  "category": "Email",
  "version": "1.4.2",
  "input": "email",
  "cmd": ["python", "-m", "socialscan", "{target}"],
  "install": {"pip": "socialscan==1.4.2"},
  "source": "https://github.com/iojw/socialscan"
}
```

## Si ça ne marche pas

- **« non approuvé »** : sélectionnez l'outil, puis cliquez sur **Approuver**.
- **« non trouvé »** après Installer : le dossier `Tools/<nom du dépôt>` existe-t-il ? Git est-il installé ?
- **L'outil plante au lancement** : **Dernière exécution** montre les dernières lignes d'erreur. Le plus souvent, une bibliothèque manque (voir l'étape 7) ou la commande ne correspond pas au README.
- **L'outil n'apparaît pas dans « ★ Tous les outils »** : c'est normal, les plugins se lancent un par un.

## Rappel

Un plugin approuvé exécute du code sur votre ordinateur, avec vos droits. N'ajoutez que des outils dont vous connaissez la source. Respectez la licence de l'outil et les conditions des sites qu'il interroge (voir [LEGAL.md](LEGAL.md)).
