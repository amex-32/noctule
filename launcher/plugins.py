"""Plugins : un manifeste JSON par outil dans noctule/plugins/<id>.json.
Un plugin n'est lançable que s'il est valide, approuvé (sha256 du manifeste) et activé.
Aucun code de plugin n'est exécuté ici : installation et mise à jour renvoient seulement une commande,
que l'interface montre et fait confirmer. Aucun réseau hors fetch_catalog (appelé sur clic)."""
import datetime
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import re
import shlex
import shutil
import threading
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGINS_DIR = os.path.abspath(os.path.join(HERE, '..', 'plugins'))
TOOLS_DIR = os.path.abspath(os.path.join(HERE, '..', 'Tools'))
STATE_NAME, CATALOG_NAME = 'state.json', 'catalog.json'
MAX_MANIFEST = 64 * 1024
MAX_CATALOG = 1024 * 1024
GIT_HOSTS = ('github.com', 'gitlab.com', 'codeberg.org')
CATALOG_HOSTS = ('raw.githubusercontent.com', 'github.com')
PLACEHOLDERS = ('{target}', '{target2}', '{target3}', '{outdir}')
OUTPUTS = ('text', 'pdf', 'csv', 'json', 'html')
SHELLS = ('cmd', 'powershell', 'pwsh', 'sh', 'bash', 'zsh', 'wsl', 'wscript', 'cscript', 'mshta', 'rundll32',
          'regsvr32', 'msiexec', 'node', 'perl', 'ruby', 'php', 'py', 'pythonw')  # pas d'interpréteur en cmd[0]
# scripts lancés via cmd.exe (.bat/.cmd : la cible y serait réinterprétée, ex. « & ») ou via un hôte de script
SCRIPT_EXT = ('.bat', '.cmd', '.com', '.ps1', '.vbs', '.vbe', '.js', '.jse', '.wsf', '.hta', '.lnk', '.scr', '.msi')
# noms réservés : fichiers de Noctule dans plugins/ et périphériques Windows
RESERVED_IDS = {'state', 'catalog', 'con', 'prn', 'aux', 'nul'} | {f'{d}{i}' for d in ('com', 'lpt') for i in range(10)}
KEYS = {'id', 'name', 'description', 'category', 'version', 'input', 'extra', 'folder', 'cmd', 'timeout',
        'outputs', 'dependencies', 'install', 'terms', 'source', 'license'}
REQUIRED = ('id', 'name', 'category', 'version', 'input', 'cmd')
SIMPLE = r'[A-Za-z0-9._\-]+'
REL_PATH = rf'{SIMPLE}(?:/{SIMPLE})*'
_lock = threading.Lock()


# --- validation
def _text(m, key, errors, maxlen, required=False):
    v = m.get(key)
    if v is None:
        if required:
            errors.append(f"« {key} » manquant.")
        return
    if not isinstance(v, str) or not v.strip() or len(v) > maxlen:
        errors.append(f"« {key} » doit être un texte de 1 à {maxlen} caractères.")
    elif re.search(r'[\x00-\x08\x0b-\x1f\x7f]', v) or any(unicodedata.category(c) == 'Cf' for c in v):
        errors.append(f"« {key} » contient un caractère de contrôle ou invisible.")


def _rel(path):
    """Chemin relatif sans « .. » ni lecteur, séparateur « / »."""
    return isinstance(path, str) and re.fullmatch(REL_PATH, path) is not None and \
        all(p not in ('.', '..') for p in path.split('/'))


def _https(url, hosts, maxlen=300):
    if not isinstance(url, str) or len(url) > maxlen or re.search(r'[\s\x00-\x1f]', url):
        return False
    try:
        u = urllib.parse.urlsplit(url)
        port = u.port
    except ValueError:
        return False
    return u.scheme == 'https' and bool(u.hostname) and (hosts is None or u.hostname in hosts)         and not u.username and not u.query and not u.fragment and port is None


def validate(m, inputs):
    """Liste d'erreurs lisibles (vide = manifeste valide). inputs : clés autorisées (INPUTS)."""
    if not isinstance(m, dict):
        return ['Le manifeste doit être un objet JSON.']
    errors = [f"Clé inconnue : « {k} »." for k in m if k not in KEYS]
    errors += [f"« {k} » manquant." for k in REQUIRED if k not in m]
    if not isinstance(m.get('id'), str) or not re.fullmatch(r'[a-z0-9_-]{1,40}', m['id']) or m['id'] in RESERVED_IDS:
        errors.append("« id » invalide (a-z, 0-9, _ et -, 40 caractères au plus, nom non réservé).")
    _text(m, 'name', errors, 60)
    _text(m, 'description', errors, 500)
    _text(m, 'category', errors, 30)
    _text(m, 'version', errors, 30)
    _text(m, 'terms', errors, 4000)
    _text(m, 'license', errors, 60)
    if 'source' in m and not _https(m['source'], None):
        errors.append("« source » doit être une URL https sans identifiants ni paramètres.")
    if 'input' in m and not (isinstance(m['input'], str) and m['input'] in inputs):
        errors.append(f"« input » inconnu : {m['input']!r}.")
    extra = m.get('extra', [])
    if not isinstance(extra, list) or len(extra) > 2 or any(not isinstance(e, str) or e not in inputs for e in extra):
        errors.append("« extra » doit être une liste (2 au plus) de types de saisie connus.")
        extra = []
    if 'folder' in m and not _rel(m['folder']):
        errors.append("« folder » doit être un chemin relatif à Tools, sans « .. » ni chemin absolu.")
    cmd = m.get('cmd')
    if not isinstance(cmd, list) or not 1 <= len(cmd) <= 30 or \
            not all(isinstance(p, str) and 0 < len(p) <= 300 and '\x00' not in p for p in cmd):
        errors.append("« cmd » doit être une liste de 1 à 30 textes non vides.")
    else:
        head = cmd[0]
        if head != 'python' and not (re.fullmatch(SIMPLE, head) or (_rel(head) and 'folder' in m)):
            errors.append("« cmd[0] » : « python », un nom d'exécutable simple ou un chemin relatif au dossier du plugin.")
        base_name = head.rsplit('/', 1)[-1].lower()
        if base_name.removesuffix('.exe') in SHELLS or base_name.endswith(SCRIPT_EXT):
            errors.append("« cmd[0] » : interpréteur ou script (.bat, .cmd...) refusé.")
        for p in cmd:
            for ph in re.findall(r'\{[^{}]*\}', p):
                if ph not in PLACEHOLDERS:
                    errors.append(f"Marqueur inconnu dans cmd : {ph}.")
                elif ph in ('{target2}', '{target3}') and len(extra) < int(ph[7]) - 1:
                    errors.append(f"{ph} demande plus de saisies dans « extra ».")
    t = m.get('timeout')
    if 'timeout' in m and t is not None and (isinstance(t, bool) or not isinstance(t, int) or not 1 <= t <= 86400):
        errors.append("« timeout » : entier de 1 à 86400 secondes, ou null.")
    out = m.get('outputs', ['text'])
    if not isinstance(out, list) or not out or any(o not in OUTPUTS for o in out):
        errors.append(f"« outputs » : liste parmi {', '.join(OUTPUTS)}.")
    errors += _check_dependencies(m.get('dependencies', {}))
    errors += _check_install(m)
    return errors


def _check_dependencies(d):
    if not isinstance(d, dict) or set(d) - {'python', 'binaries'}:
        return ["« dependencies » : objet avec « python » et/ou « binaries »."]
    errors = []
    for key, pattern in (('python', r'[A-Za-z_][A-Za-z0-9_]{0,60}'), ('binaries', SIMPLE)):
        v = d.get(key, [])
        if not isinstance(v, list) or len(v) > 20 or not all(isinstance(x, str) and re.fullmatch(pattern, x)
                                                            for x in v):
            errors.append(f"« dependencies.{key} » : liste de noms simples (modules sans « . » pour python).")
    return errors


def _check_install(m):
    inst = m.get('install')
    if inst is None:
        return []
    if not isinstance(inst, dict) or len(inst) != 1 or next(iter(inst)) not in ('pip', 'requirements', 'git'):
        return ["« install » : un seul de pip, requirements, git."]
    kind, v = next(iter(inst.items()))
    if kind == 'pip' and not (isinstance(v, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._\-]{0,60}==[A-Za-z0-9.+!\-]{1,30}', v)):
        return ["« install.pip » : « paquet==version » (version fixée)."]
    if kind == 'requirements' and not (_rel(v) and 'folder' in m):
        return ["« install.requirements » : chemin relatif dans le dossier du plugin (« folder » requis)."]
    if kind == 'git':
        if not _https(v, GIT_HOSTS):
            return [f"« install.git » : URL https sur {', '.join(GIT_HOSTS)}."]
        if 'folder' not in m:
            return ["« install.git » demande « folder »."]
    return []


# --- lecture des manifestes
def sha256_file(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def load_file(path, inputs, check_stem=True, reserved=()):
    """Un manifeste -> {'id', 'path', 'manifest', 'sha256', 'errors'} ; jamais d'exception.
    reserved : noms des outils intégrés (un plugin ne prend jamais leur clé d'état)."""
    stem = os.path.splitext(os.path.basename(path))[0]
    rec = {'id': stem, 'path': path, 'manifest': None, 'sha256': '', 'errors': []}
    try:
        if os.path.getsize(path) > MAX_MANIFEST:
            rec['errors'].append('Fichier trop gros (64 Ko au plus).')
            return rec
        with open(path, 'rb') as f:
            raw = f.read()
        rec['sha256'] = hashlib.sha256(raw).hexdigest()
        m = json.loads(raw.decode('utf-8'))
    except (OSError, ValueError, RecursionError) as exc:  # JSON trop imbriqué : RecursionError
        rec['errors'].append(f'Lecture impossible : {exc}')
        return rec
    rec['errors'] = validate(m, inputs)
    if check_stem and not rec['errors'] and m['id'] != stem:
        rec['errors'].append("« id » doit être égal au nom du fichier.")
    if not rec['errors'] and m['id'] in reserved:
        rec['errors'].append("« id » déjà pris par un outil intégré.")
    if not rec['errors']:
        rec['manifest'] = m
    return rec


def load_all(inputs, base=None, reserved=()):
    base = base or PLUGINS_DIR
    try:
        names = sorted(n for n in os.listdir(base) if n.lower().endswith('.json') and n not in (STATE_NAME, CATALOG_NAME))
    except OSError:
        return []
    return [load_file(os.path.join(base, n), inputs, reserved=reserved) for n in names]


# --- état (noctule/plugins/state.json)
def load_state(base=None):
    try:
        with open(os.path.join(base or PLUGINS_DIR, STATE_NAME), encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError, RecursionError):
        return {}
    return {k: v for k, v in data.items() if isinstance(v, dict)} if isinstance(data, dict) else {}


def save_state(state, base=None):
    """Écriture atomique : fichier temporaire puis os.replace."""
    base = base or PLUGINS_DIR
    os.makedirs(base, exist_ok=True)
    path = os.path.join(base, STATE_NAME)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def update_state(key, base=None, **fields):
    """Fusionne des champs dans l'entrée de l'outil (verrou : le lanceur écrit depuis un fil)."""
    with _lock:
        state = load_state(base)
        state.setdefault(key, {}).update(fields)
        save_state(state, base)
        return state[key]


# désactivés tant que l'utilisateur ne les active pas : API Instagram refusée, collecte contraire aux CGU de Meta
OFF_BY_DEFAULT = frozenset({'Toutatis', 'yesitsme', 'instagrapi'})


def is_enabled(state, key):
    return state.get(key, {}).get('enabled', key not in OFF_BY_DEFAULT) is not False


def is_approved(state, rec):
    return bool(rec['sha256']) and state.get(rec['id'], {}).get('approved_sha256') == rec['sha256']


def approve(rec, base=None):
    return update_state(rec['id'], base, approved_sha256=rec['sha256'], enabled=True)


def record_run(key, rc, report, error_lines=(), base=None):
    """Dernière exécution ; last_error = fin de la sortie si le code retour n'est pas 0 (déjà masquée)."""
    last = {'date': datetime.datetime.now().isoformat(timespec='seconds'), 'rc': rc, 'report': report or ''}
    err = '\n'.join(list(error_lines)[-15:])[-2000:] if rc != 0 else ''
    update_state(key, base, last_run=last, last_error=err)


# --- outils
def to_tool(m):
    """Manifeste valide -> dict au format de TOOLS."""
    t = {'name': m['name'], 'cat': m['category'], 'input': m['input'], 'desc': m.get('description', ''),
         'cmd': list(m['cmd']), 'plugin': m['id']}
    if m.get('extra'):
        t['extra'] = list(m['extra'])
    if 'folder' in m:
        t['folder'] = m['folder']
    if 'timeout' in m:
        t['timeout'] = m['timeout']  # null = jamais d'arrêt, comme dans TOOLS
    return t


def plugin_tools(inputs, taken_names=(), base=None):
    """Outils lançables : valides, approuvés, activés, nom libre (casse et espaces ignorés)."""
    state, tools = load_state(base), []
    taken = {n.strip().casefold() for n in taken_names}
    for rec in load_all(inputs, base, reserved=set(taken_names)):
        m = rec['manifest']
        key = m['name'].strip().casefold() if m else ''
        if m and is_approved(state, rec) and is_enabled(state, m['id']) and key not in taken:
            tools.append(to_tool(m))
            taken.add(key)
    return tools


def tool_dir(m, tools_dir=None):
    return os.path.join(tools_dir or TOOLS_DIR, *m['folder'].split('/')) if m.get('folder') else None


def check(m, tools_dir=None):
    """État d'un plugin : installé ? dépendances manquantes ? (ne lance et n'importe rien)."""
    pip = (m.get('install') or {}).get('pip')
    folder = tool_dir(m, tools_dir)
    if pip:
        try:
            importlib.metadata.version(pip.split('==')[0])
            installed = True
        except importlib.metadata.PackageNotFoundError:
            installed = False
    else:
        installed = bool(folder) and os.path.isdir(folder)
    deps = m.get('dependencies', {})
    return {'installed': installed,
            'missing_python': [x for x in deps.get('python', []) if importlib.util.find_spec(x) is None],
            'missing_binaries': [x for x in deps.get('binaries', []) if not shutil.which(x)]}


def install_plan(m, tools_dir=None, python=None):
    """(commande, dossier de travail) ; ValueError si impossible. Jamais de clone sur un dossier existant."""
    inst, folder, root = m.get('install'), tool_dir(m, tools_dir), tools_dir or TOOLS_DIR
    python = python or shutil.which('python') or 'python'
    if not inst:
        raise ValueError("Ce plugin n'a pas d'installation automatique.")
    if 'git' in inst:
        if os.path.exists(folder):
            raise ValueError(f"Le dossier existe déjà : {folder}")
        return ['git', 'clone', '--depth', '1', '--', inst['git'], folder], root
    if 'pip' in inst:
        return [python, '-m', 'pip', 'install', inst['pip']], root
    if not os.path.isdir(folder):
        raise ValueError(f"Dossier du plugin absent : {folder}")
    return [python, '-m', 'pip', 'install', '-r', inst['requirements']], folder


def update_plan(m, tools_dir=None, python=None):
    inst, folder, root = m.get('install'), tool_dir(m, tools_dir), tools_dir or TOOLS_DIR
    python = python or shutil.which('python') or 'python'
    if not inst:
        raise ValueError("Ce plugin n'a pas de mise à jour automatique.")
    if 'git' in inst:
        if not os.path.isdir(os.path.join(folder, '.git')):
            raise ValueError("Pas un dépôt git : rien à mettre à jour.")
        # tire depuis l'URL validée du manifeste, pas depuis l'origin du dépôt local (modifiable)
        return ['git', '-C', folder, 'pull', '--ff-only', '--', inst['git']], folder
    if 'pip' in inst:
        return [python, '-m', 'pip', 'install', '-U', inst['pip'].split('==')[0]], root
    if not os.path.isdir(folder):
        raise ValueError(f"Dossier du plugin absent : {folder}")
    return [python, '-m', 'pip', 'install', '-U', '-r', inst['requirements']], folder


# --- ajout et catalogue
def write_manifest(m, base=None, overwrite=False):
    """Écrit le manifeste dans plugins/ (non approuvé : aucune entrée d'état). ValueError si l'id existe."""
    base = base or PLUGINS_DIR
    os.makedirs(base, exist_ok=True)
    path = os.path.join(base, m['id'] + '.json')
    if os.path.exists(path) and not overwrite:
        raise ValueError(f"Le plugin « {m['id']} » existe déjà.")
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(m, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    return path


def add_from_file(path, inputs, base=None, overwrite=False):
    """Valide puis copie dans plugins/. Retourne l'enregistrement ; ValueError avec les erreurs sinon."""
    rec = load_file(path, inputs, check_stem=False)
    if rec['manifest'] is None:
        raise ValueError('\n'.join(rec['errors']))
    rec['id'] = rec['manifest']['id']  # la copie prend le nom <id>.json
    dest = os.path.join(base or PLUGINS_DIR, rec['id'] + '.json')
    if os.path.exists(dest) and not overwrite:
        raise ValueError(f"Le plugin « {rec['id']} » existe déjà.")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copyfile(path, dest + '.tmp')
    os.replace(dest + '.tmp', dest)
    return load_file(dest, inputs)


def manifest_from_repo(url, name, category, input_kind, cmd, inputs, description=''):
    """Manifeste « git » du formulaire « Ajouter depuis GitHub » (rien n'est téléchargé ici).
    ValueError avec les erreurs lisibles si le formulaire est incomplet ou le manifeste invalide."""
    url = (url or '').strip().rstrip('/').removesuffix('.git')
    found = re.fullmatch(r'https://(?:github\.com|gitlab\.com|codeberg\.org)/[A-Za-z0-9._-]+/([A-Za-z0-9._-]+)', url)
    if not found:
        raise ValueError("Adresse du dépôt : https://github.com/propriétaire/projet (ou gitlab.com, codeberg.org).")
    repo = found.group(1)
    try:
        parts = shlex.split(cmd or '')
    except ValueError:
        raise ValueError("Commande : un guillemet n'est pas fermé.") from None
    if not any('{target}' in p for p in parts):
        raise ValueError("La commande doit contenir {target} : c'est là que Noctule met la cible saisie.")
    m = {'id': re.sub(r'[^a-z0-9_-]+', '-', repo.lower()).strip('-')[:40] or 'outil',
         'name': (name or '').strip() or repo, 'category': (category or '').strip(), 'version': 'git',
         'input': input_kind, 'folder': repo, 'cmd': parts, 'install': {'git': url}, 'source': url}
    if (description or '').strip():
        m['description'] = description.strip()
    errors = validate(m, inputs)
    if errors:
        raise ValueError('\n'.join(errors))
    return m


def parse_catalog(data, inputs):
    """[{'manifest', 'example'}] : entrées valides seulement (les autres sont ignorées)."""
    items = data.get('plugins') if isinstance(data, dict) else None
    out = []
    for e in items if isinstance(items, list) else []:
        m = e.get('manifest') if isinstance(e, dict) else None
        if not validate(m, inputs):
            out.append({'manifest': m, 'example': e.get('example') is True})
    return out


def local_catalog(inputs, base=None):
    try:
        with open(os.path.join(base or PLUGINS_DIR, CATALOG_NAME), encoding='utf-8') as f:
            return parse_catalog(json.load(f), inputs)
    except (OSError, ValueError, RecursionError):
        return []


class _SameHosts(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _https(newurl, CATALOG_HOSTS, 2000):
            raise urllib.error.URLError(f'Redirection refusée : {newurl}')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_catalog(url, inputs, timeout=15):
    """Télécharge un catalogue (https, hôtes connus, 1 Mo au plus). À appeler sur clic confirmé, dans un fil."""
    if not _https(url, CATALOG_HOSTS, 2000):
        raise ValueError(f"URL refusée : https sur {', '.join(CATALOG_HOSTS)} seulement.")
    opener = urllib.request.build_opener(_SameHosts)
    try:
        with opener.open(urllib.request.Request(url, headers={'User-Agent': 'Noctule'}), timeout=timeout) as r:
            raw = r.read(MAX_CATALOG + 1)
    except (urllib.error.URLError, OSError) as exc:
        raise ValueError(f'Téléchargement impossible : {exc}') from exc
    if len(raw) > MAX_CATALOG:
        raise ValueError('Catalogue trop gros (1 Mo au plus).')
    try:
        return parse_catalog(json.loads(raw.decode('utf-8')), inputs)
    except (ValueError, RecursionError) as exc:
        raise ValueError(f'Catalogue illisible : {exc}') from exc
