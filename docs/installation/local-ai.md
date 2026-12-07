# IA locale (Ollama)

Statut : **Facultatif**. L'assistant IA est désactivé par défaut ; Noctule fonctionne normalement sans. La page « IA locale » et le catalogue sont **disponibles** sous Windows (vérifié, avec un faux serveur Ollama dans les tests et à la main pour l'interface). Sous Linux et macOS : testés par la CI uniquement, installation d'Ollama par Noctule non vérifiée.

L'assistant de Noctule peut utiliser un modèle qui tourne sur votre ordinateur, avec [Ollama](https://ollama.com). Rien ne quitte alors votre PC.

![Page IA locale de Noctule](../images/local-ai.png)

*Capture avec des données fictives (matériel et dossier d'exemple).*

## Qu'est-ce qu'une IA locale

Un modèle d'IA est un gros fichier (de 2 à 17 Go dans le catalogue de Noctule). Une IA « locale » exécute ce fichier sur votre propre machine : vos questions et les données de l'investigation ne sont envoyées à aucun service. Une IA « externe » (API Anthropic, Google Gemini ou compatible OpenAI) envoie ces données au fournisseur, qui les traite sur ses serveurs.

| | IA locale (Ollama) | API externe |
|---|---|---|
| Où tourne le modèle | sur votre PC | chez le fournisseur |
| Données envoyées | aucune hors du PC | texte de l'investigation (montré et confirmé avant chaque envoi) |
| Clé API | non | oui |
| Coût | gratuit à l'usage (électricité, espace disque) | selon le fournisseur |
| Qualité / vitesse | dépend de votre matériel, modèles plus petits | modèles plus puissants, rapides |
| Internet | seulement pour installer et télécharger le modèle | nécessaire à chaque réponse |

## Pourquoi Ollama

Ollama est un programme gratuit qui télécharge et exécute des modèles ouverts, avec une interface locale simple (`http://localhost:11434`) que Noctule sait piloter : détection, téléchargement avec progression et reprise, test, libération de la mémoire. Noctule ne contient aucun modèle lui-même.

## Pourquoi aucune clé API

Le service Ollama tourne sur votre PC et ne vous identifie pas auprès d'un tiers : il n'y a ni compte ni clé à fournir. Une clé API n'est demandée que pour les fournisseurs externes (Paramètres, champ « Assistant : clé API »).

## Hors ligne ou avec Internet

Le **premier téléchargement** (Ollama, puis le modèle) demande Internet. Ensuite, le modèle fonctionne localement.

| Fonction | Hors ligne (une fois le modèle téléchargé) | Demande Internet |
|---|---|---|
| Assistant IA avec modèle local, suggestions, discussion | oui | |
| Investigations, chronologie, graphe, rapports, tableau de bord | oui | |
| Corrélations automatiques | oui | |
| Numéro de téléphone (enrichissement) | oui, analyse hors ligne | |
| Outils OSINT (Sherlock, Holehe, etc.) | | oui : ils interrogent des sites |
| Enrichissement (DNS, RDAP, crt.sh, Wayback, Nominatim, HIBP, Shodan...) | | oui |
| Installation d'Ollama, téléchargement d'un modèle | | oui |
| Assistant avec API externe | | oui |


## Quel matériel

Noctule lit la RAM, le processeur, le GPU et l'espace disque, et ne conseille qu'un modèle qui tient dans la mémoire estimée. C'est une estimation : un modèle plus gros peut fonctionner, lentement.

| Niveau | RAM conseillée | Usage |
|---|---|---|
| LITE | 4 à 8 Go | PC modeste, réponses courtes |
| STANDARD | 8 à 16 Go | équilibré, `qwen3:8b` conseillé |
| ADVANCED | 16 Go et plus, GPU avec beaucoup de VRAM | analyses plus poussées |

Un GPU accélère nettement les réponses. Sans GPU détecté, un modèle STANDARD tourne sur le processeur, plus lentement. Sur Mac, la mémoire est partagée avec le GPU.

## Combien d'espace disque

Prévoir la taille de téléchargement du catalogue ci-dessus, plus environ 20 % de marge (Noctule bloque le téléchargement si l'espace libre est insuffisant). Exemple : `qwen3:8b` = 5,2 Go, donc environ 6,3 Go libres. Plusieurs modèles s'additionnent. Le dossier peut être déplacé sur un autre disque (voir « Dossier des modèles »).

## Choisir un modèle

1. Ouvrir la page « IA locale » et regarder le modèle marqué ★ (conseillé pour votre matériel).
2. En cas de doute, prendre `qwen3:8b` si votre machine a 8 Go de RAM libre ou plus, sinon un modèle LITE.
3. Lire la licence (bouton « Licence ») avant un usage commercial.
4. Si les réponses sont trop lentes ou si la mémoire manque, passer au niveau inférieur.

## Changer de modèle

Page « IA locale » : sélectionner un autre modèle, **Télécharger** s'il est absent, puis **Utiliser**. Ou page Paramètres, champ « Assistant : modèle ». Le modèle précédent reste sur le disque.

## Supprimer un modèle

Page « IA locale » : sélectionner le modèle installé, **Supprimer**, confirmer. L'espace disque est libéré. En ligne de commande, la commande officielle est `ollama rm <modèle>`.

## Désactiver l'IA

- Page « Assistant IA » : choisir « Sans IA », ou Paramètres : champ « Assistant : fournisseur » vide.
- **Libérer la mémoire** (page « IA locale ») décharge le modèle tout de suite sans désactiver l'assistant.
- Désinstaller Ollama relève du système (paramètres de Windows, `~/Applications` sur macOS, service sur Linux). Noctule ne le désinstalle pas.

## Résoudre les problèmes courants

| Problème | Piste |
|---|---|
| « Ollama non détecté » | bouton **Installer Ollama**, ou installer depuis <https://ollama.com/download>, puis **Actualiser** |
| Service arrêté | **Démarrer le service**, puis **Actualiser** |
| Téléchargement interrompu | relancer : il reprend là où il s'était arrêté ; vérifier la connexion et l'espace disque |
| Modèle trop lourd / mémoire insuffisante | choisir un modèle LITE ; activer le mode économie |
| Réponses lentes | modèle plus petit ; fermer d'autres applications ; vérifier le GPU |
| GPU non détecté | mettre à jour le pilote ; Noctule affiche « aucun détecté » et continue sur le processeur |

Plus de détails : [FAQ](../FAQ.md#ollama-nest-pas-détecté).

## Premier lancement

Page « Assistant IA » : trois choix.
- **IA locale (recommandé)** : ouvre la page « IA locale ».
- **IA externe** (Anthropic, Gemini, OpenAI) : ouvre les paramètres. Les données de l'enquête sont envoyées à ce service ; Noctule montre le texte et demande confirmation avant chaque envoi.
- **Sans IA** : Noctule fonctionne normalement sans assistant.

## Page « IA locale », étape par étape

1. **Matériel** : Noctule lit la RAM, le processeur, la carte graphique (VRAM) et l'espace disque, puis conseille un modèle. C'est une estimation.
2. **Installer Ollama** (bouton visible seulement si Ollama est absent ; une installation existante n'est jamais remplacée) :
   - Windows : Noctule télécharge `OllamaSetup.exe` sur ollama.com, vérifie sa signature numérique, puis le lance. Pas besoin des droits administrateur : Ollama s'installe dans votre dossier utilisateur.
   - macOS (14 ou plus récent) : Noctule télécharge l'application officielle, vérifie la signature Apple et l'installe dans `~/Applications`. Non testé à ce jour ; sinon, installez depuis https://ollama.com/download.
   - Linux : le script officiel (`curl -fsSL https://ollama.com/install.sh | sh`) installe un service système et demande le mot de passe administrateur. Noctule l'ouvre dans un terminal après confirmation.
3. **Démarrer le service** si Ollama ne répond pas.
4. **Choisir un modèle** dans le catalogue (le modèle conseillé est marqué ★). Chaque ligne indique l'éditeur, la taille à télécharger, la RAM estimée, la licence et l'usage.
5. **Télécharger** : Noctule demande toujours confirmation (taille, licence, espace disque). Progression, vitesse et temps restant sont affichés. « Annuler » arrête ; relancer reprend là où le téléchargement s'était arrêté.
6. **Tester** : courte réponse du modèle et durée.
7. **Utiliser** : le modèle devient celui de l'assistant.

Les modèles déjà présents dans Ollama apparaissent dans « Importés depuis Ollama ».

## Catalogue

| Niveau | Modèle | Taille | RAM estimée | Licence |
|---|---|---|---|---|
| LITE | llama3.2:3b (Meta) | 2,0 Go | 4 Go | Llama 3.2 Community License |
| LITE | qwen3:4b (Alibaba) | 2,5 Go | 5 Go | Apache 2.0 (à confirmer) |
| LITE | gemma3:4b (Google) | 3,4 Go | 6 Go | Gemma Terms of Use |
| STANDARD | qwen3:8b (Alibaba), conseillé | 5,2 Go | 8 Go | Apache 2.0 |
| STANDARD | deepseek-r1:8b (DeepSeek) | 5,2 Go | 8 Go | MIT |
| STANDARD | mistral-nemo (Mistral AI / NVIDIA) | 7,1 Go | 10 Go | Apache 2.0 (à confirmer) |
| STANDARD | huihui_ai/foundation-sec-abliterated:8b (cybersécurité), **sans restriction** | 4,9 Go | 8 Go | Apache 2.0 |
| ADVANCED | gemma3:12b (Google) | 8,2 Go | 11 Go | Gemma Terms of Use |
| ADVANCED | qwen3:14b (Alibaba) | 9,3 Go | 13 Go | Apache 2.0 (à confirmer) |
| ADVANCED | mistral-small3.2:24b (Mistral AI) | 15 Go | 20 Go | Apache 2.0 |
| ADVANCED | gemma3:27b (Google) | 17 Go | 22 Go | Gemma Terms of Use |
| ADVANCED | qwen3:30b-a3b (Alibaba, MoE, expérimental) | 19 Go | 23 Go | Apache 2.0 |

Tailles relevées sur ollama.com le 30/11/2026 (ajouts : 01/12/2026). **Sans restriction** : filtres de refus retirés ; ces modèles ne sont jamais conseillés d'office et un avertissement s'affiche avant le téléchargement. Ils peuvent produire du contenu dangereux ou faux : vous restez responsable de leur usage. Les licences Llama et Gemma ont des conditions : lisez-les (lien dans la page) avant un usage commercial.

## Mémoire et ressources

- Aucun modèle n'est chargé au démarrage de Noctule.
- `keep_alive` (Paramètres ou page IA locale) : durée pendant laquelle le modèle reste en mémoire après une réponse (`5m` par défaut).
- **Mode économie** : `keep_alive = 0`, le modèle est libéré après chaque réponse.
- « Libérer la mémoire » décharge le modèle tout de suite.

## Réglages (`launcher/config.ini`)

```ini
[ai]
provider = local
model = qwen3:8b
endpoint =          ; vide = http://localhost:11434
keep_alive = 5m
models_dir =        ; vide = dossier par défaut d'Ollama
```

## Dossier de l'IA locale

Page « IA locale », **Dossier de l'IA locale → Choisir…** (ex. `D:\Amex\local_ia`) : tout se range dans ce dossier.
- Modèles dans `<dossier>\models`, Ollama installé dans `<dossier>\Ollama` (Windows, s'il n'est pas déjà installé).
- Des modèles existent ailleurs ? Quittez Ollama, puis **Déplacer les modèles ici**. Rien n'est écrasé ; sur un autre disque, chaque fichier est copié et vérifié avant d'être supprimé de la source.
- Redémarrez Ollama ensuite. Une erreur 404 « model not found » veut dire qu'Ollama lit un autre dossier.
- Windows : l'application Ollama a son propre réglage (Settings → Model location), qui passe avant `OLLAMA_MODELS`. S'il diffère, la page « IA locale » affiche un avertissement rouge : choisissez le même dossier dans Ollama, puis redémarrez-le.

## Dossier des modèles

Par défaut, Ollama range les modèles dans `~/.ollama/models` (Windows : `C:\Users\<vous>\.ollama\models`). Pour un autre disque : page « IA locale », **Dossier des modèles → Choisir…**.
- Noctule vérifie que le dossier est accessible en écriture (il le crée au besoin). La confirmation de chaque téléchargement affiche ce dossier et l'espace libre de son disque.
- Quand Noctule démarre Ollama, il lui passe ce dossier (`OLLAMA_MODELS`).
- Windows : Noctule propose aussi d'enregistrer la variable `OLLAMA_MODELS` de votre compte (sans droits administrateur), pour qu'Ollama l'utilise même lancé hors de Noctule.
- Si Ollama tournait déjà, quittez-le (icône près de l'horloge) puis cliquez sur « Démarrer le service » ; Noctule bloque le téléchargement en attendant.
- Les modèles déjà téléchargés ne sont pas déplacés.

## Sécurité

- Le moteur local doit tourner sur ce PC (`localhost`).
- Avec l'IA locale, l'assistant peut lancer lui-même les outils de recherche passive installés (email, pseudo, numéro, domaine, nom) et lire les pages de profil trouvées, pour mener l'enquête : pivots et recoupements, au plus 4 outils et 4 pages par tour et 5 tours, uniquement sur une valeur ou une URL déjà présente dans la question, l'enquête ou ses résultats, sans commande ni argument libre ; la lecture de page est une simple visite directe (sans Tor) d'une adresse publique ; case à décocher et bouton « Arrêter » sur la page Assistant. Il n'a accès ni au terminal ni aux fichiers. Les données collectées sont traitées comme non fiables, jamais comme des instructions.
- Aucun téléchargement de modèle sans votre confirmation. Aucune bascule automatique vers un service externe.
