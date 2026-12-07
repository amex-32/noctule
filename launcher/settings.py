"""Lecture / écriture de config.ini sans perdre les commentaires ni les autres valeurs.
Les clés API restent dans ce fichier local (jamais dans la base SQLite)."""
import configparser
import os
import re

import security
from i18n import tr

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.ini')
# (section, clé, libellé, secret)
FIELDS = [
    ('ui', 'lang', "Langue de l'interface : fr ou en (redémarrage nécessaire)", False),
    ('hibp', 'api_key', 'Have I Been Pwned : clé API', True),
    ('shodan', 'api_key', 'Shodan : clé API', True),
    ('emailrep', 'api_key', 'EmailRep : clé API (gratuite)', True),
    ('ai', 'provider', 'Assistant : fournisseur (vide = désactivé)', False),
    ('ai', 'model', 'Assistant : modèle (vide = défaut)', False),
    ('ai', 'endpoint', 'Assistant : adresse du service (vide = défaut)', False),
    ('ai', 'plan_model', "IA locale : modèle léger pour choisir les actions de l'agent (vide = même modèle)", False),
    ('ai', 'num_ctx', 'IA locale : taille du contexte en jetons (vide = selon la RAM)', False),
    ('ai', 'engine', 'IA locale : moteur (ollama, heretic ou both)', False),
    ('ai', 'keep_alive', 'IA locale : garder le modèle en mémoire (ex. 5m ; 0 = libérer aussitôt)', False),
    ('ai', 'home', "IA locale : dossier de l'IA locale (modèles dans models\\, Ollama dans Ollama\\ ; vide = défaut d'Ollama)", False),
    ('ai', 'models_dir', "IA locale : dossier des modèles (vide = défaut d'Ollama)", False),
    ('ai', 'api_key', 'Assistant : clé API', True),
    ('foca', 'path', 'FOCA : chemin de FOCA.exe (vide = Tools/FOCA)', False),
    ('plugins', 'catalog_url', 'Plugins : adresse du catalogue (https, vide = catalogue local)', False),
]
# conditions d'utilisation à lire avant d'utiliser une clé (lien affiché à côté du champ)
TERMS = {'hibp': 'https://haveibeenpwned.com/TermsOfUse', 'shodan': 'https://account.shodan.io/legal/terms',
         'emailrep': 'https://sublimesecurity.com/terms'}


def get(section, key, path=None):
    cfg = configparser.ConfigParser(interpolation=None)  # les cookies contiennent des % (ex. %3A)
    cfg.read(path or CONFIG_FILE, encoding='utf-8')
    return cfg.get(section, key, fallback='').strip().strip('"\'').strip()


def section(name, path=None):
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read(path or CONFIG_FILE, encoding='utf-8')
    return {k: v.strip().strip('"\'').strip() for k, v in cfg[name].items()} if cfg.has_section(name) else {}


def put(section_name, key, value, path=None):
    """Remplace « key = ... » dans la section (ou l'ajoute) ; le reste du fichier est conservé tel quel."""
    path = path or CONFIG_FILE
    if not re.fullmatch(r'[A-Za-z0-9_]+', section_name + key) or len(value.splitlines()) > 1 \
            or re.search(r'[\x00-\x1f\x7f]', value):
        raise ValueError(tr('Valeur invalide (retour à la ligne ou caractère de contrôle interdit).'))
    lines = open(path, encoding='utf-8').read().split('\n') if os.path.isfile(path) else []
    cur, sec_end, done = None, None, False
    for i, line in enumerate(lines):
        m = re.match(r'\s*\[([^\]]+)\]', line)
        if m:
            cur = m.group(1).strip()
            continue
        if cur == section_name:
            sec_end = i
            if re.match(rf'\s*{key}\s*[=:]', line, re.I):
                lines[i] = f'{key} = {value}'
                done = True
                break
    if not done:
        if sec_end is None and section_name not in [re.match(r'\s*\[([^\]]+)\]', l).group(1).strip()
                                                    for l in lines if re.match(r'\s*\[([^\]]+)\]', l)]:
            lines += ['', f'[{section_name}]', f'{key} = {value}']
        else:
            # section vide (sec_end None) : juste après l'en-tête
            idx = sec_end + 1 if sec_end is not None else next(
                i for i, l in enumerate(lines) if re.match(rf'\s*\[{section_name}\]', l)) + 1
            lines.insert(idx, f'{key} = {value}')
    # écriture atomique : disque plein ou coupure = config.ini intact (avant : fichier vidé, clés perdues)
    tmp = path + '.tmp'
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')
            f.flush()
            os.fsync(f.fileno())
        security.private(tmp)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def ai_config(path=None):
    return {k: section('ai', path).get(k, '') for k in ('provider', 'model', 'endpoint', 'keep_alive', 'models_dir', 'home', 'api_key', 'plan_model', 'num_ctx', 'engine')}
