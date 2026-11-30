# IA locale (Ollama)

L'assistant de Sonar peut utiliser un modèle qui tourne sur votre ordinateur, avec [Ollama](https://ollama.com). Rien ne quitte alors votre PC.

## Premier lancement

Page « Assistant IA » : trois choix.
- **IA locale (recommandé)** : ouvre la page « IA locale ».
- **IA externe** (Anthropic, OpenAI) : ouvre les paramètres. Les données de l'enquête sont envoyées à ce service ; Sonar montre le texte et demande confirmation avant chaque envoi.
- **Sans IA** : Sonar fonctionne normalement sans assistant.

## Page « IA locale », étape par étape

1. **Matériel** : Sonar lit la RAM, le processeur, la carte graphique (VRAM) et l'espace disque, puis conseille un modèle. C'est une estimation.
2. **Installer Ollama** (bouton visible seulement si Ollama est absent ; une installation existante n'est jamais remplacée) :
   - Windows : Sonar télécharge `OllamaSetup.exe` sur ollama.com, vérifie sa signature numérique, puis le lance. Pas besoin des droits administrateur : Ollama s'installe dans votre dossier utilisateur.
   - macOS (14 ou plus récent) : Sonar télécharge l'application officielle, vérifie la signature Apple et l'installe dans `~/Applications`. Non testé à ce jour ; sinon, installez depuis https://ollama.com/download.
   - Linux : le script officiel (`curl -fsSL https://ollama.com/install.sh | sh`) installe un service système et demande le mot de passe administrateur. Sonar l'ouvre dans un terminal après confirmation.
3. **Démarrer le service** si Ollama ne répond pas.
4. **Choisir un modèle** dans le catalogue (le modèle conseillé est marqué ★). Chaque ligne indique l'éditeur, la taille à télécharger, la RAM estimée, la licence et l'usage.
5. **Télécharger** : Sonar demande toujours confirmation (taille, licence, espace disque). Progression, vitesse et temps restant sont affichés. « Annuler » arrête ; relancer reprend là où le téléchargement s'était arrêté.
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
| ADVANCED | qwen3:14b (Alibaba) | 9,3 Go | 13 Go | Apache 2.0 (à confirmer) |
| ADVANCED | mistral-small3.2:24b (Mistral AI) | 15 Go | 20 Go | Apache 2.0 |
| ADVANCED | gemma3:27b (Google) | 17 Go | 22 Go | Gemma Terms of Use |

Tailles relevées sur ollama.com le 30/11/2026. Les licences Llama et Gemma ont des conditions : lisez-les (lien dans la page) avant un usage commercial.

## Mémoire et ressources

- Aucun modèle n'est chargé au démarrage de Sonar.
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

## Dossier des modèles

Par défaut, Ollama range les modèles dans `~/.ollama/models` (Windows : `C:\Users\<vous>\.ollama\models`). Pour un autre disque : page « IA locale », **Dossier des modèles → Choisir…**.
- Sonar vérifie que le dossier est accessible en écriture (il le crée au besoin). La confirmation de chaque téléchargement affiche ce dossier et l'espace libre de son disque.
- Quand Sonar démarre Ollama, il lui passe ce dossier (`OLLAMA_MODELS`).
- Windows : Sonar propose aussi d'enregistrer la variable `OLLAMA_MODELS` de votre compte (sans droits administrateur), pour qu'Ollama l'utilise même lancé hors de Sonar.
- Si Ollama tournait déjà, quittez-le (icône près de l'horloge) puis cliquez sur « Démarrer le service » ; Sonar bloque le téléchargement en attendant.
- Les modèles déjà téléchargés ne sont pas déplacés.

## Sécurité

- Le moteur local doit tourner sur ce PC (`localhost`).
- L'assistant n'a accès ni au terminal ni aux fichiers. Les données collectées sont traitées comme non fiables, jamais comme des instructions.
- Aucun téléchargement de modèle sans votre confirmation. Aucune bascule automatique vers un service externe.
