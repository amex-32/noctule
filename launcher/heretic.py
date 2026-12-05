"""Heretic (https://heretic-project.org/) : moteur optionnel de PRÉPARATION de modèles, à côté d'Ollama.

Heretic n'est pas un moteur de dialogue : il retire les refus d'un modèle Hugging Face (« abliteration ») et
enregistre un dossier de modèle (format transformers). Noctule sert ensuite ce dossier avec Ollama
(« ollama create ») ou un serveur local compatible OpenAI. Ce module ne fait que détecter et construire les
commandes : rien n'est installé, téléchargé ni modifié sans clic de l'utilisateur (commandes lancées dans
une console visible, Heretic étant interactif).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile

PAGE = 'https://heretic-project.org/'
PACKAGE = 'heretic-llm'
MIN_PY = (3, 10)
ENGINES = ('ollama', 'heretic', 'both')
HF_ID = re.compile(r'[A-Za-z0-9][\w.-]{0,95}/[\w.-]{1,96}')
OLLAMA_NAME = re.compile(r'[a-z0-9][a-z0-9._-]{0,63}(:[a-z0-9._-]{1,64})?')
# architectures qu'« ollama create » sait importer depuis des safetensors (doc Ollama « Importing a model »)
IMPORTABLE = ('Llama', 'Mistral', 'Mixtral', 'Gemma', 'Gemma2', 'Gemma3', 'Phi3', 'Qwen2', 'Qwen3')
_TORCH = 'import torch;print(torch.__version__, torch.cuda.is_available(), getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available())'


def engine(cfg):
    v = str((cfg or {}).get('engine') or '').strip().lower()
    return v if v in ENGINES else 'ollama'


def find():
    """heretic dans le PATH, sinon dans les dossiers de scripts de ce Python (pip ne les met pas toujours au PATH)."""
    dirs = [None]
    for scheme in (None, f'{os.name}_user', 'osx_framework_user'):
        try:
            dirs.append(sysconfig.get_path('scripts', scheme) if scheme else sysconfig.get_path('scripts'))
        except KeyError:
            pass
    return next((p for p in (shutil.which('heretic', path=d) for d in dirs) if p), None)


def detect(run=subprocess.run, python=sys.executable):
    """État de Heretic et de ses prérequis. Lent (import de PyTorch) : à appeler hors du fil Tk."""
    info = {'bin': find(), 'python': sys.version_info[:2] >= MIN_PY, 'torch': None, 'gpu': None, 'problems': []}
    if not info['python']:
        info['problems'].append('python')
    try:
        out = run([python, '-c', _TORCH], capture_output=True, text=True, timeout=60).stdout.split()
        if len(out) == 3:
            info['torch'], info['gpu'] = out[0], 'cuda' if out[1] == 'True' else 'mps' if out[2] == 'True' else ''
    except (OSError, subprocess.SubprocessError):
        pass
    if not info['torch']:
        info['problems'].append('torch')
    elif not info['gpu']:
        info['problems'].append('gpu')  # possible sur CPU mais très lent (heures pour un petit modèle)
    return info


def install_args(python=sys.executable):
    return [python, '-m', 'pip', 'install', '-U', PACKAGE]


def prepare_args(model_id, binary=None):
    """Commande Heretic pour un modèle Hugging Face (ex. Qwen/Qwen3-4B-Instruct-2507)."""
    model_id = (model_id or '').strip()
    if not HF_ID.fullmatch(model_id):
        raise ValueError('model_id')
    return [binary or find() or 'heretic', model_id]


def check_folder(folder):
    """Dossier produit par Heretic : (architecture, erreur). Erreur vide si l'import Ollama est possible."""
    try:
        with open(os.path.join(folder, 'config.json'), encoding='utf-8') as f:
            arch = (json.load(f).get('architectures') or [''])[0]
    except (OSError, ValueError, AttributeError):
        return '', 'config'
    if not any(n.endswith('.safetensors') for n in os.listdir(folder)):
        return arch, 'weights'
    if not arch.startswith(IMPORTABLE):
        return arch, 'arch'
    return arch, ''


def import_args(folder, name, ollama, quant='q4_K_M', tmp=None):
    """« ollama create » depuis le dossier : (commande, chemin du Modelfile écrit dans un dossier temporaire)."""
    if not OLLAMA_NAME.fullmatch(name or ''):
        raise ValueError('name')
    path = os.path.join(tmp or tempfile.mkdtemp(prefix='noctule-heretic-'), 'Modelfile')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(f'FROM {os.path.abspath(folder)}\n')
    return [ollama, 'create', name, '-q', quant, '-f', path], path
