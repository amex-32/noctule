"""Sécurité : masquage des secrets, noms de dossiers sûrs, arrêt complet des processus, journal."""
import configparser
import logging
import logging.handlers
import os
import re
import signal
import subprocess
import time
import urllib.parse

WIN = os.name == 'nt'
MASK = '<secret masqué>'
RESERVED = {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(10)), *(f'LPT{i}' for i in range(10))}


def config_text(path):
    """Texte de config.ini : BOM (Bloc-notes, PowerShell 5) retiré, fichier ANSI (cp1252) toléré, absent = ''."""
    try:
        with open(path, 'rb') as f:
            raw = f.read()
    except OSError:
        return ''
    try:
        return raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        return raw.decode('cp1252', errors='replace')


def read_config(path):
    """ConfigParser tolérant : clé ou section en double (la dernière gagne), BOM, fichier sans en-tête.
    Un fichier illisible donne une configuration vide plutôt qu'une page qui plante."""
    cfg = configparser.ConfigParser(interpolation=None, strict=False)  # % des cookies (ex. %3A) gardés tels quels
    try:
        cfg.read_string(config_text(path))
    except configparser.Error:
        logging.getLogger('noctule').warning('config.ini illisible : %s', path)
        return configparser.ConfigParser(interpolation=None, strict=False)
    return cfg


def unquote(value):
    """Valeur sans espaces autour, ni guillemets s'ils l'entourent des deux côtés (ab" reste ab")."""
    v = value.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in '"\'':
        v = v[1:-1].strip()
    return v


def config_secrets(config_file):
    """Toutes les valeurs de config.ini (sessionid, futures clés API) : à masquer partout."""
    cfg = read_config(config_file)
    values = (unquote(cfg.get(s, k)) for s in cfg.sections() for k in cfg[s]
              if not (s == 'ai' and k in ('provider', 'model', 'endpoint', 'keep_alive', 'models_dir', 'home'))
              and not (s == 'plugins' and k == 'catalog_url'))  # réglages non secrets
    return [v for v in values if len(v) >= 6]  # valeurs trop courtes : risque de masquer du texte normal


def redact(text, secrets):
    """Remplace chaque secret et ses formes encodées / décodées (URL, minuscules) par un masque."""
    for s in secrets:
        raw = urllib.parse.unquote(s)
        quoted = urllib.parse.quote(raw, safe='')
        forms = {s, raw, quoted, re.sub(r'%[0-9A-F]{2}', lambda m: m.group().lower(), quoted)}
        for form in sorted(forms, key=len, reverse=True):  # le plus long d'abord
            text = text.replace(form, MASK)
    return text


def redact_all(obj, secrets):
    """Masque les secrets dans toutes les chaînes d'une structure."""
    if isinstance(obj, str):
        return redact(obj, secrets)
    if isinstance(obj, dict):
        return {k: redact_all(v, secrets) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [redact_all(v, secrets) for v in obj]
    return obj


_API_HOSTS = ('api', 'auth', 'pps', 'spclient', 'graph', 'accounts', 'login')
_API_PATH = re.compile(r'/(api|v\d+(\.\d+)?|graphql|signup|signin|login|auth|lookup|oauth)(/|\.|$)'
                       r'|email_available|\.json$', re.I)


# liens d'auto-promotion des outils (bannières, dons), pas des résultats
NOISE = ('github.com/megadose', 'github.com/soxoj', 'github.com/p1ngul1n0', 'github.com/kaifcodec',
         'github.com/N0rz3', 'github.com/khast3x', 'khast3x.club', 'osintsearch.org', 'nmap.org',
         'user-scanner.app', 'rapidproxy.io', 'github.com/sherlock-project', 'joshschiavone.com',
         'github.com/josh0xA', 'github.com/sundowndev', 'buymeacoffee.com/megadose', 'npcap.org',
         'dashboard.ngrok.com', 'github.com/0x0be', 'github.com/MikeMeliz', 'github.com/k4m4', 'proxy-seller.com',
         'patreon.com/soxoj')
_ASSET = re.compile(r'\.(png|jpe?g|gif|svg|webp|ico|bmp|css|js|woff2?|ttf|mp4|mp3)$', re.I)


def url_key(url):
    """Clé de dédoublonnage d'un lien : schéma, casse de l'hôte, « www. », slash final et ancre ignorés.
    Le chemin garde sa casse (certains sites y sont sensibles)."""
    try:
        p = urllib.parse.urlsplit(url.strip())
    except ValueError:
        return url.strip()
    if not p.netloc:
        return url.strip()
    host = p.netloc.lower().removeprefix('www.')
    path = p.path.rstrip('/')
    return host + path + ('?' + p.query if p.query else '')


def endpoint_url(url):
    """Vrai pour un lien qui n'est pas un profil trouvé : requête d'API ou de formulaire d'un outil (Blackbird...),
    fichier statique (image, script), lien d'auto-promotion d'un outil."""
    if any(n.lower() in url.lower() for n in NOISE):
        return True
    try:
        p = urllib.parse.urlsplit(url)
    except ValueError:
        return False
    host = (p.hostname or '').lower()
    query = urllib.parse.unquote(p.query).lower()
    return bool(host.split('.')[0] in _API_HOSTS or _API_PATH.search(p.path) or _ASSET.search(p.path)
                or '@' in query or 'email=' in query)


def safe_dirname(text, limit=80):
    """Nom de dossier sans séparateur ni « . » / « .. » : une cible ne sort jamais de Reports."""
    name = re.sub(r'[^A-Za-z0-9._@+-]+', '_', text)[:limit].strip('. ')
    if name.split('.')[0].upper() in RESERVED:  # CON, NUL, COM1... : périphériques sous Windows
        name = '_' + name
    return name or '_'


def popen_group_kwargs():
    """Lance l'outil dans son propre groupe de processus, pour pouvoir arrêter aussi ses enfants."""
    if WIN:
        return {'creationflags': 0x08000000 | 0x00000200}  # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    return {'start_new_session': True}


def track(proc):
    """Windows : place l'outil dans un « job » ; tuer le job tue aussi les enfants, même si le parent
    est déjà sorti (taskkill /T ne les retrouve plus). Le job meurt aussi si Noctule se ferme."""
    if not WIN:
        return
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL('kernel32', use_last_error=True)

    class Basic(ctypes.Structure):
        _fields_ = [('a', ctypes.c_int64), ('b', ctypes.c_int64), ('LimitFlags', wintypes.DWORD),
                    ('c', ctypes.c_size_t), ('d', ctypes.c_size_t), ('e', wintypes.DWORD),
                    ('f', ctypes.c_size_t), ('g', wintypes.DWORD), ('h', wintypes.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [('Basic', Basic), ('Io', ctypes.c_uint64 * 6), ('i', ctypes.c_size_t * 4)]

    k32.CreateJobObjectW.restype = wintypes.HANDLE
    job = k32.CreateJobObjectW(None, None)
    info = Extended()
    info.Basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if job and k32.SetInformationJobObject(wintypes.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info)) \
            and k32.AssignProcessToJobObject(wintypes.HANDLE(job), wintypes.HANDLE(int(proc._handle))):
        # shortcut: un enfant créé avant l'assignation (quelques ms) échappe au job ; taskkill /T le couvre
        proc.noctule_job = (k32, job)


def kill_tree(proc, grace=5):
    """Arrête le processus et tous ses enfants (terminate seul laisse tourner les sous-processus)."""
    if WIN:
        if proc.poll() is None:
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
        job = getattr(proc, 'noctule_job', None)
        if job:
            from ctypes import wintypes
            job[0].TerminateJobObject(wintypes.HANDLE(job[1]), 1)
        return
    try:  # le groupe peut survivre au parent : on le vise même si le parent est sorti
        os.killpg(proc.pid, signal.SIGTERM)
        deadline = time.time() + grace
        while proc.poll() is None and time.time() < deadline:
            time.sleep(0.1)
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


class RedactFilter(logging.Filter):
    def __init__(self, secrets_fn):
        super().__init__()
        self.secrets_fn = secrets_fn

    def filter(self, record):
        msg = record.getMessage()
        if record.exc_info:  # la trace d'erreur peut contenir la commande : masquée aussi
            msg += '\n' + logging.Formatter().formatException(record.exc_info)
            record.exc_info = record.exc_text = None
        record.msg = redact(msg, self.secrets_fn())
        record.args = ()
        return True


def setup_log(path, secrets_fn):
    """Journal de l'application (tournant, 1 Mo x 3), secrets masqués."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3, encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
    handler.addFilter(RedactFilter(secrets_fn))
    log = logging.getLogger('noctule')
    log.setLevel(logging.INFO)
    log.addHandler(handler)
    private(os.path.dirname(path))
    private(path)
    return log


def private(path):
    """Droits 700/600 sur Linux/macOS (données d'enquête). Sans effet sous Windows."""
    if not WIN and os.path.exists(path):
        os.chmod(path, 0o700 if os.path.isdir(path) else 0o600)


def write_atomic(path, text, secret=False):
    """Écrit text d'un seul coup : fichier .tmp, fsync, puis os.replace.
    Disque plein ou coupure : path reste intact (avant, config.ini se retrouvait vide). secret : droits 600 avant le remplacement."""
    tmp = path + '.tmp'
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if secret:
            private(tmp)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
