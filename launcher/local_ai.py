"""Gestion du moteur d'IA locale Ollama (stdlib uniquement).

API officielle : https://github.com/ollama/ollama/blob/main/docs/api.md
Aucun modèle n'est chargé ni téléchargé sans action explicite de l'utilisateur.
"""
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from urllib.parse import urlparse

from i18n import tr

DEFAULT_BASE = 'http://127.0.0.1:11434'
WIN, MAC = sys.platform == 'win32', sys.platform == 'darwin'
NO_WINDOW = 0x08000000 if WIN else 0
DOWNLOAD_PAGE = 'https://ollama.com/download'
WIN_INSTALLER = 'https://ollama.com/download/OllamaSetup.exe'
MAC_ZIP = 'https://ollama.com/download/Ollama-darwin.zip'
LINUX_SCRIPT = 'curl -fsSL https://ollama.com/install.sh | sh'
TRUSTED_HOSTS = ('ollama.com', 'github.com', 'objects.githubusercontent.com', 'release-assets.githubusercontent.com')


class OllamaError(Exception):
    """Erreur lisible, en français."""


class Cancelled(OllamaError):
    pass


# localhost sans proxy : sinon HTTP(S)_PROXY ou le proxy système recevrait les requêtes (urllib ne l'exclut pas pour 127.0.0.1)
_open_local = urllib.request.build_opener(urllib.request.ProxyHandler({})).open


def base_url(endpoint=''):
    """Racine du service Ollama (http://hôte:port), même si l'adresse se termine par /v1."""
    ep = (endpoint or '').strip().rstrip('/')
    if ep.endswith('/v1'):
        ep = ep[:-3]
    if not ep:
        return DEFAULT_BASE
    host = (urlparse(ep).hostname or '').lower()
    if host not in ('localhost', '127.0.0.1', '::1'):
        raise OllamaError(tr("Le moteur local doit tourner sur cet ordinateur (localhost)."))
    return ep


def _call(base, method, path, body=None, timeout=10):
    data = json.dumps(body).encode('utf-8') if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={'content-type': 'application/json'})
    try:
        with _open_local(req, timeout=timeout) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        raise OllamaError(_http_error(e)) from None
    except (urllib.error.URLError, OSError):
        raise OllamaError(tr("Ollama ne répond pas : le service est-il démarré ?")) from None
    try:
        return json.loads(raw.decode('utf-8')) if raw.strip() else {}
    except ValueError:
        raise OllamaError(tr("Réponse d'Ollama illisible.")) from None


def _http_error(e):
    try:
        msg = json.loads(e.read().decode('utf-8', 'replace')).get('error', '')
    except Exception:
        msg = ''
    return tr('Ollama : erreur {code}', code=e.code) + (f" ({str(msg)[:200]})" if msg else '')


# --- état du service
def version(base=DEFAULT_BASE):
    """Version du service, ou None s'il ne répond pas."""
    try:
        return _call(base, 'GET', '/api/version', timeout=3).get('version') or None
    except OllamaError:
        return None


def installed(base=DEFAULT_BASE):
    """Modèles présents : [{'name', 'size', 'modified', 'details'}]."""
    out = []
    for m in _call(base, 'GET', '/api/tags').get('models') or []:
        out.append({'name': m.get('name') or m.get('model', ''), 'size': m.get('size') or 0,
                    'modified': m.get('modified_at', ''), 'details': m.get('details') or {}})
    return out


def running(base=DEFAULT_BASE):
    """Modèles chargés en mémoire : [{'name', 'size', 'size_vram', 'expires'}]."""
    return [{'name': m.get('name', ''), 'size': m.get('size') or 0, 'size_vram': m.get('size_vram') or 0,
             'expires': m.get('expires_at', '')} for m in _call(base, 'GET', '/api/ps').get('models') or []]


def delete(base, model):
    _call(base, 'DELETE', '/api/delete', {'model': model})


def unload(base, model):
    """Libère la mémoire occupée par le modèle (keep_alive = 0)."""
    _call(base, 'POST', '/api/generate', {'model': model, 'keep_alive': 0}, timeout=30)


def test(base, model, keep_alive='5m', timeout=300):
    """Petite génération pour vérifier que le modèle répond. Renvoie (texte, secondes)."""
    t = time.monotonic()
    j = _call(base, 'POST', '/api/generate', {
        'model': model, 'prompt': 'Réponds uniquement : OK', 'stream': False, 'keep_alive': keep_alive,
        'options': {'num_predict': 16}}, timeout=timeout)
    return (j.get('response') or '').strip(), round(time.monotonic() - t, 1)


def pull(base, model, progress=None, cancel=None, timeout=60):
    """Télécharge un modèle. progress(dict) reçoit status, completed, total, speed (octets/s).
    Ollama reprend un téléchargement interrompu là où il s'était arrêté si on relance pull.
    cancel : threading.Event ; s'il est levé, le téléchargement s'arrête (Cancelled)."""
    req = urllib.request.Request(base + '/api/pull', method='POST', headers={'content-type': 'application/json'},
                                 data=json.dumps({'model': model, 'stream': True}).encode('utf-8'))
    layers, last_t, last_done, speed = {}, time.monotonic(), 0, 0.0
    try:
        with _open_local(req, timeout=timeout) as r:
            for line in r:
                if cancel is not None and cancel.is_set():
                    raise Cancelled(tr('Téléchargement annulé.'))
                line = line.strip()
                if not line:
                    continue
                try:
                    j = json.loads(line.decode('utf-8'))
                except ValueError:
                    continue
                if j.get('error'):
                    raise OllamaError(tr('Ollama : ') + str(j['error'])[:200])
                if j.get('digest') and j.get('total'):
                    layers[j['digest']] = (j.get('completed') or 0, j['total'])
                done = sum(c for c, _ in layers.values())
                total = sum(t for _, t in layers.values())
                now = time.monotonic()
                if now - last_t >= 0.5:
                    speed = max(0.0, (done - last_done) / (now - last_t))
                    last_t, last_done = now, done
                if progress:
                    progress({'status': j.get('status', ''), 'completed': done, 'total': total, 'speed': speed})
                if j.get('status') == 'success':
                    return True
    except urllib.error.HTTPError as e:
        raise OllamaError(_http_error(e)) from None
    except (urllib.error.URLError, ConnectionError, TimeoutError):
        raise OllamaError(tr("Connexion à Ollama perdue. Relancer le téléchargement le reprendra.")) from None
    raise OllamaError(tr("Téléchargement interrompu avant la fin. Relancer le téléchargement le reprendra."))


# --- installation et démarrage
def find_binary(home=''):
    """Chemin de l'exécutable ollama s'il est installé, sinon None. home : dossier de l'IA locale (Windows : <home>\\Ollama)."""
    exe = shutil.which('ollama')
    if exe:
        return exe
    cands = []
    if WIN:
        if home:
            cands.append(os.path.join(home, 'Ollama', 'ollama.exe'))
        cands.append(os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'Ollama', 'ollama.exe'))
    elif MAC:
        for root in ('/Applications', os.path.expanduser('~/Applications')):
            cands.append(os.path.join(root, 'Ollama.app', 'Contents', 'Resources', 'ollama'))
    else:
        cands += ['/usr/local/bin/ollama', '/usr/bin/ollama']
    return next((c for c in cands if c and os.path.isfile(c)), None)


def start(binary, models=''):
    """Démarre le service en arrière-plan (sans console). Ne fait rien s'il répond déjà.
    models : dossier des modèles choisi (transmis par OLLAMA_MODELS), vide = celui d'Ollama."""
    if version():
        return
    env = {**os.environ, 'OLLAMA_MODELS': models} if models else None
    app = binary.split('/Contents/')[0] if MAC and '.app/' in binary else None
    if app:
        subprocess.Popen(['open', '-a', app] + (['--env', f'OLLAMA_MODELS={models}'] if models else []))
        return
    subprocess.Popen([binary, 'serve'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, env=env,
                     stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, start_new_session=not WIN)


def install_plan():
    """Méthode d'installation officielle pour ce système."""
    if WIN:
        return {'kind': 'installer', 'url': WIN_INSTALLER,
                'text': tr("Noctule télécharge l'installateur officiel d'Ollama (ollama.com), vérifie sa signature "
                        "numérique, puis le lance. L'installation se fait dans votre dossier utilisateur.")}
    if MAC:
        return {'kind': 'app', 'url': MAC_ZIP,
                'text': tr("Noctule télécharge l'application officielle Ollama (ollama.com), vérifie sa signature "
                        "Apple, l'installe dans votre dossier Applications personnel puis l'ouvre.")}
    return {'kind': 'script', 'url': 'https://ollama.com/install.sh', 'command': LINUX_SCRIPT,
            'text': tr("Sur Linux, le script officiel d'Ollama installe un service système : il demande le mot de "
                    "passe administrateur (sudo). Noctule ouvre un terminal avec la commande officielle ; "
                    "tapez votre mot de passe quand il est demandé.")}


def _trusted(url):
    p = urlparse(url)
    return p.scheme == 'https' and (p.hostname or '') in TRUSTED_HOSTS


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _trusted(newurl):  # chaque étape est vérifiée, pas seulement l'adresse finale
            raise OllamaError(tr('Redirection vers un site non autorisé : téléchargement refusé.'))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url, dest, progress=None, cancel=None):
    """Télécharge un fichier officiel (https, hôtes Ollama/GitHub uniquement, redirections comprises)."""
    if not _trusted(url):
        raise OllamaError(tr('Adresse de téléchargement non autorisée.'))
    try:
        with urllib.request.build_opener(_SafeRedirect).open(url, timeout=60) as r:
            if not _trusted(r.geturl()):
                raise OllamaError(tr('Redirection vers un site non autorisé : téléchargement refusé.'))
            total = int(r.headers.get('Content-Length') or 0)
            done, t0 = 0, time.monotonic()
            with open(dest, 'wb') as f:
                while True:
                    if cancel is not None and cancel.is_set():
                        raise Cancelled(tr('Téléchargement annulé.'))
                    chunk = r.read(1 << 16)
                    if not chunk:
                        break
                    f.write(chunk)
                    done += len(chunk)
                    if progress:
                        el = max(time.monotonic() - t0, 1e-6)
                        progress({'status': 'téléchargement', 'completed': done, 'total': total, 'speed': done / el})
    except (urllib.error.URLError, OSError) as e:
        if os.path.exists(dest):
            os.remove(dest)
        raise OllamaError(tr('Téléchargement impossible : {v}', v=getattr(e, "reason", e))) from None
    except OllamaError:
        if os.path.exists(dest):
            os.remove(dest)
        raise
    if total and done != total:
        os.remove(dest)
        raise OllamaError(tr('Téléchargement incomplet.'))
    return dest


def parse_authenticode(out):
    """Sortie 'Status|Subject' de Get-AuthenticodeSignature -> True si signature valide d'Ollama.
    Le signataire doit être exactement « Ollama Inc. » (CN ou O), pas un nom qui contient « ollama »."""
    status, _, subject = (out or '').strip().partition('|')
    names = {v.strip('"').strip().lower() for v in re.findall(r'(?:^|,)\s*(?:CN|O)=("[^"]*"|[^,]*)', subject, re.I)}
    return status.strip() == 'Valid' and bool(names & {'ollama inc.', 'ollama inc', 'ollama, inc.', 'ollama, inc'})


def verify_windows(path):
    ps = ('$s = Get-AuthenticodeSignature -LiteralPath $env:NOCTULE_FILE; '
          'Write-Output ($s.Status.ToString() + "|" + $s.SignerCertificate.Subject)')
    r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', ps], capture_output=True,
                       text=True, timeout=60, env={**os.environ, 'NOCTULE_FILE': path}, creationflags=NO_WINDOW)
    return parse_authenticode(r.stdout)


def verify_mac(app):
    ok = subprocess.run(['codesign', '--verify', '--deep', '--strict', app], capture_output=True, timeout=120)
    gk = subprocess.run(['spctl', '--assess', '--type', 'execute', app], capture_output=True, timeout=120)
    return ok.returncode == 0 and gk.returncode == 0


def install(progress=None, cancel=None, home=''):
    """Windows / macOS : télécharge, vérifie et lance l'installation officielle. Ne remplace jamais
    une installation existante. Renvoie un message ; lève OllamaError en cas de problème.
    home : sous Windows, Ollama est installé dans <home>\\Ollama."""
    if find_binary(home):
        raise OllamaError(tr('Ollama est déjà installé : rien à faire.'))
    plan = install_plan()
    if plan['kind'] not in ('installer', 'app'):
        raise OllamaError(tr('Installation automatique indisponible sur ce système.'))
    work = tempfile.mkdtemp(prefix='noctule-ollama-')
    try:
        return _install(plan, work, progress, cancel, home)
    finally:  # shortcut: l'installateur Windows en cours est verrouillé et reste dans %TEMP% ; tout le reste est supprimé
        shutil.rmtree(work, ignore_errors=True)


def _install(plan, work, progress, cancel, home=''):
    if plan['kind'] == 'installer':
        exe = download(plan['url'], os.path.join(work, 'OllamaSetup.exe'), progress, cancel)
        if not verify_windows(exe):
            raise OllamaError(tr("Signature de l'installateur invalide : installation annulée."))
        # /DIR="chemin" : option officielle de l'installateur Windows (https://docs.ollama.com/windows,
        # « Install location »). Chaîne brute : l'installateur attend /DIR="..." tel quel.
        subprocess.Popen(f'"{exe}" /DIR="{os.path.join(home, "Ollama")}"' if home else [exe])
        return tr("Installateur lancé : suivez ses étapes, puis cliquez sur « Actualiser ».")
    if plan['kind'] == 'app':
        z = download(plan['url'], os.path.join(work, 'Ollama-darwin.zip'), progress, cancel)
        with zipfile.ZipFile(z) as zf:  # chemins vérifiés avant extraction
            for n in zf.namelist():
                if n.startswith('/') or '..' in n.split('/'):
                    raise OllamaError(tr('Archive invalide.'))
        subprocess.run(['ditto', '-x', '-k', z, work], check=True, timeout=300)  # garde la signature
        app = os.path.join(work, 'Ollama.app')
        if not os.path.isdir(app) or not verify_mac(app):
            raise OllamaError(tr("Signature de l'application invalide : installation annulée."))
        dest_dir = os.path.expanduser('~/Applications')
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, 'Ollama.app')
        if os.path.exists(dest):
            raise OllamaError(tr('~/Applications/Ollama.app existe déjà : rien remplacé.'))
        shutil.move(app, dest)
        subprocess.Popen(['open', dest])
        return tr("Ollama installé dans ~/Applications et ouvert.")
    raise OllamaError(tr('Installation automatique indisponible sur ce système.'))


def models_dir(chosen='', home=''):
    """Dossier des modèles : choix explicite (models_dir, prioritaire : compatibilité), sinon <home>\\models,
    sinon variable OLLAMA_MODELS, sinon ~/.ollama/models."""
    return (chosen or (os.path.join(home, 'models') if home else '') or os.environ.get('OLLAMA_MODELS')
            or os.path.join(os.path.expanduser('~'), '.ollama', 'models'))


def app_models_dir(db=''):
    """Réglage « Model location » de l'application Ollama (Windows), prioritaire sur OLLAMA_MODELS ; '' si absent.
    Lecture seule : Noctule ne modifie jamais ce fichier."""
    import sqlite3
    db = db or os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Ollama', 'db.sqlite')
    if not os.path.isfile(db):
        return ''
    try:
        con = sqlite3.connect('file:' + urllib.request.pathname2url(db) + '?mode=ro', uri=True, timeout=1)
        try:
            row = con.execute('select models from settings limit 1').fetchone()
        finally:
            con.close()
    except sqlite3.Error:  # schéma inconnu (autre version d'Ollama) : pas d'avertissement plutôt qu'une erreur
        return ''
    return row[0] if row and isinstance(row[0], str) else ''


def same_dir(a, b):
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


MODEL_SUBDIRS = ('blobs', 'manifests', 'manifests-v2', 'metadata')  # Ollama récent ajoute manifests-v2 et metadata


def model_files(root):
    """[(chemin relatif, taille)] des fichiers des dossiers de modèles d'Ollama sous root."""
    out = []
    for sub in MODEL_SUBDIRS:  # blobs d'abord : un manifeste n'arrive qu'avec ses blobs
        for d, _, names in os.walk(os.path.join(root, sub)):
            out += [(os.path.relpath(os.path.join(d, n), root), os.path.getsize(os.path.join(d, n))) for n in names]
    return out


def has_models(path):
    return bool(path) and any(n for sub in ('manifests', 'manifests-v2') for _, _, n in os.walk(os.path.join(path, sub)))


def migration_source(dst, previous=()):
    """Ancien dossier contenant des modèles à déplacer vers dst (vide de modèles), sinon None."""
    if has_models(dst):
        return None

    def same(a, b):
        return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))
    for c in (*previous, os.environ.get('OLLAMA_MODELS'), os.path.join(os.path.expanduser('~'), '.ollama', 'models')):
        if c and not same(c, dst) and has_models(c):
            return c
    return None


def move_models(src, dst, progress=None, cancel=None):
    """Déplace les dossiers de modèles (MODEL_SUBDIRS) de src vers dst. Ollama doit être arrêté (vérifié par l'appelant).
    Jamais d'écrasement : un fichier déjà présent de taille différente annule tout avant de déplacer ;
    de même taille, il est ignoré (reprise après interruption) et la source reste. Même disque : os.replace ;
    sinon copie vérifiée (taille) puis suppression de la source, fichier par fichier : en cas d'échec rien n'est perdu.
    Renvoie {'moved', 'skipped', 'bytes'}."""
    if os.path.normcase(os.path.abspath(src)) == os.path.normcase(os.path.abspath(dst)):
        raise OllamaError(tr('Source et destination identiques.'))
    files = model_files(src)
    if not files:
        raise OllamaError(tr('Aucun modèle à déplacer.'))
    for rel, size in files:
        t = os.path.join(dst, rel)
        if os.path.exists(t) and os.path.getsize(t) != size:
            raise OllamaError(tr('Conflit : {v} existe déjà dans la destination. Rien n’a été déplacé.', v=t))
    total, done, moved, skipped, t0 = sum(s for _, s in files), 0, 0, 0, time.monotonic()

    def tick(n=0):
        nonlocal done
        done += n
        if progress:
            progress({'status': 'déplacement', 'completed': done, 'total': total,
                      'speed': done / max(time.monotonic() - t0, 1e-6)})
    try:
        for rel, size in files:
            if cancel is not None and cancel.is_set():
                raise Cancelled(tr('Déplacement annulé : relancez-le pour continuer.'))
            s, t = os.path.join(src, rel), os.path.join(dst, rel)
            os.makedirs(os.path.dirname(t), exist_ok=True)
            if os.path.exists(t):
                skipped += 1
                tick(size)
                continue
            try:
                os.replace(s, t)
                tick(size)
            except OSError:  # autre disque : copie vérifiée puis suppression
                _copy_verified(s, t, size, tick, cancel)
                os.remove(s)
            moved += 1
    except OSError as e:
        raise OllamaError(tr('Déplacement interrompu : {v}. Les fichiers non déplacés restent dans la source.', v=e)) from None
    for sub in MODEL_SUBDIRS:  # dossiers vides laissés derrière
        for d, _, _ in os.walk(os.path.join(src, sub), topdown=False):
            try:
                os.rmdir(d)
            except OSError:
                pass
    return {'moved': moved, 'skipped': skipped, 'bytes': total}


def _copy_verified(s, t, size, tick, cancel):
    part = t + '.part'
    try:
        with open(s, 'rb') as fi, open(part, 'wb') as fo:
            while True:
                if cancel is not None and cancel.is_set():
                    raise Cancelled(tr('Déplacement annulé : relancez-le pour continuer.'))
                b = fi.read(1 << 20)
                if not b:
                    break
                fo.write(b)
                tick(len(b))
        if os.path.getsize(part) != size:
            raise OSError(tr('copie incomplète de {v}', v=os.path.basename(s)))
        os.replace(part, t)
    except BaseException:
        if os.path.exists(part):
            os.remove(part)
        raise


def check_models_dir(path):
    """Valide un dossier choisi pour les modèles et le crée si besoin. Renvoie le chemin absolu."""
    path = (path or '').strip()
    if not path:
        raise OllamaError(tr('Aucun dossier choisi.'))
    path = os.path.abspath(os.path.expanduser(path))
    if os.path.isfile(path):
        raise OllamaError(tr('Choisissez un dossier, pas un fichier.'))
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, '.noctule-write-test')
        with open(probe, 'w') as f:
            f.write('ok')
        os.remove(probe)
    except OSError as e:
        raise OllamaError(tr("Dossier inutilisable (droits d'écriture ?) : {e}", e=e)) from None
    return path


def remember_models_dir(path):
    """Windows : enregistre OLLAMA_MODELS pour le compte (sans admin) ; Ollama la lit à son prochain démarrage."""
    if not WIN:
        raise OllamaError(tr('Disponible seulement sous Windows.'))
    r = subprocess.run(['setx', 'OLLAMA_MODELS', path], capture_output=True, text=True, timeout=15,
                       creationflags=NO_WINDOW)
    if r.returncode:
        raise OllamaError(tr("Impossible d'enregistrer la variable OLLAMA_MODELS."))


def free_disk(path=None):
    """Espace libre (octets) sur le disque qui contiendra les modèles."""
    p = path or models_dir()
    while p and not os.path.exists(p):
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    try:
        return shutil.disk_usage(p or os.path.expanduser('~')).free
    except OSError:
        return None


def human(n):
    n = float(n or 0)
    for unit in ('o', 'Ko', 'Mo', 'Go', 'To'):
        if n < 1024 or unit == 'To':
            return f'{n:.0f} {unit}' if unit in ('o', 'Ko') else f'{n:.1f} {unit}'
        n /= 1024


def machine():
    return platform.machine().lower()
