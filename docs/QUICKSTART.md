# Démarrage rapide

Objectif : réaliser une première investigation en quelques minutes. Noctule doit déjà être installé ([Windows](installation/windows.md), [Linux](installation/linux.md), [macOS](installation/macos.md)).

Les captures d'écran de ce guide sont réelles mais utilisent des données fictives (`example.com`, `example.org`, `203.0.113.x`, `demo_user`).

**Règle d'or : n'utilisez que des cibles qui vous appartiennent ou pour lesquelles vous avez une autorisation explicite.** Noctule vous le demande à la création de chaque investigation et enregistre votre réponse.

## 1. Ouvrir Noctule

Raccourci « Noctule » du Bureau, `launcher\Noctule.bat` (Windows), `launcher/Noctule.command` (macOS) ou « Noctule » dans le menu des applications (Linux). Au premier lancement, un guide en 3 étapes (saisir une cible dans la barre de recherche, lire les comptes trouvés, Graphe puis Rapport) s'affiche ; il se rouvre avec le bouton « Guide de démarrage » du tableau de bord.

![Tableau de bord de Noctule](images/dashboard.png)

Le menu de gauche donne accès à toutes les pages : Tableau de bord, Investigations, Graphe d'entités, Recherche, accès directs (Email, Téléphone, Domaine / Web, IP / Réseau, Dark web), Enrichissement, Outils, Rapports, IA locale, Assistant IA, Paramètres.

## 2. Créer une investigation

Une investigation regroupe tout ce qui concerne une cible : chronologie, résultats, entités, rapports. Deux façons de la créer :

- page **Investigations** > **Nouvelle** ;
- ou en lançant simplement un outil sur une cible : Noctule crée l'investigation et demande de **confirmer le cadre légal**. Votre réponse est enregistrée dans la chronologie.

![Page Investigations](images/investigations.png)

## 3. Choisir une cible autorisée

Une cible peut être un domaine (`example.com`), un pseudo (`demo_user`), un email, un numéro de téléphone, une adresse IP. Pour un premier essai, prenez votre propre domaine ou pseudo. Noctule valide le format saisi selon le type d'outil.

## 4. Sélectionner une catégorie

Page **Recherche** (ou un accès direct du menu : Email, Téléphone, Domaine / Web, IP / Réseau, Dark web). La colonne « Usage » liste les catégories : Email, Pseudo, Nom / Prénom, Réseaux sociaux, Téléphone, Domaine / Web, Réseau, Dark web, Bibliothèques.

## 5. Lancer un outil

Choisir un outil dans la colonne « Outil », saisir la cible, vérifier l'aperçu de la commande (les secrets sont masqués), cliquer sur **Lancer**. La sortie s'affiche en direct ; **Arrêter** coupe l'outil et tous ses sous-processus. L'entrée « ★ Tous les outils » lance tous les outils de la section à la suite.

Un outil absent apparaît comme non installé : page **Outils**, ou bouton « Installer les dépendances ».

## 6. Consulter les résultats

- Zone « Comptes / profils trouvés » : double-clic pour ouvrir dans le navigateur.
- Fiche de l'investigation : onglets Chronologie, Résultats (dédupliqués, avec les outils qui les ont trouvés), Rapports.
- Un PDF par lancement est rangé dans `Reports/<cible>/` ; **Dossier Reports** l'ouvre.

## 7. Enrichir les informations

Page **Enrichissement** : saisir la cible, **Analyser**, cocher les sources voulues, **Lancer**. Seules des sources publiques sont interrogées (DNS, RDAP, certificats, archives...), sans scan, après votre confirmation. Les résultats alimentent le graphe. Cette étape demande Internet.

## 8. Examiner le graphe d'entités

Page **Graphe d'entités** : cliquer sur **Ajouter les profils trouvés** pour importer les profils des outils, puis explorer. Trois niveaux de confiance restent toujours distincts : vert = fait vérifié, orange = correspondance possible, violet = hypothèse à vérifier. Chaque relation garde son origine, sa source, sa date, sa confiance et sa justification.

![Graphe d'entités](images/graph.png)

## 9. Utiliser l'assistant IA (facultatif)

L'IA est désactivée par défaut. Pour l'activer sans rien envoyer à l'extérieur : page **IA locale** (voir [IA locale](installation/local-ai.md)). Ensuite, page **Assistant IA** : discussion, suggestions (à valider avant d'entrer dans le graphe), analyse par lots. Les corrélations automatiques fonctionnent sans IA. Avec une IA externe, Noctule montre ce qui sera envoyé et demande confirmation à chaque fois.

## 10. Générer un rapport

Page **Rapports** : choisir le format (PDF, HTML, JSON, CSV) et le modèle (Complet, Synthèse, Technique), cliquer sur **Générer**. Les secrets de `config.ini` sont masqués et les hypothèses restent séparées des faits.

![Page Rapports](images/reports.png)

## Et ensuite

- Sauvegarder une investigation : bouton « Exporter (JSON) » ([FAQ](FAQ.md#comment-sauvegarder-une-investigation)).
- Un problème : [FAQ et dépannage](FAQ.md).
- Étendre Noctule avec un outil : [plugins](plugins.md).
