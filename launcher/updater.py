"""Mise à jour de Noctule depuis les releases GitHub officielles (amex-32/noctule).
Vérifier = un GET sur api.github.com (aucune donnée d'enquête envoyée). Installer = seulement sur clic confirmé :
- copie git : `git pull --ff-only` (refusé si des fichiers suivis sont modifiés) ;
- copie issue d'une archive : télécharge l'archive du système, l'extrait à côté puis copie par-dessus.
Jamais touchés : config.ini, Data/, Reports/, Tools/, tor-data, plugins/state.json. Les fichiers remplacés
sont d'abord copiés dans Data/updates/backup-<version>/. À appeler dans un fil (réseau)."""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile

from i18n import tr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = 'amex-32/noctule'
API = f'https://api.github.com/repos/{REPO}/releases/latest'
HOSTS = ('api.github.com', 'github.com', 'objects.githubusercontent.com', 'release-assets.githubusercontent.com')
PROTECTED = ('launcher/config.ini', 'launcher/tor-data/', 'Data/', 'Reports/', 'Tools/', 'plugins/state.json', '.env', '.git/')
MAX_ZIP = 60 * 1024 * 1024


def current(root=ROOT):
    with open(os.path.join(root, 'VERSION'), encoding='utf-8') as f:
        return f.read().strip()


def parse(v):
    """'v3.1.0' -> (3, 1, 0, 1) ; '3.1.0-dev' -> (3, 1, 0, 0) : une version -dev est avant la version finale."""
    m = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)(-[\w.]+)?', (v or '').strip())
    if not m:
        raise ValueError(tr('Version illisible : {v}', v=str(v)[:40]))
    return int(m[1]), int(m[2]), int(m[3]), 0 if m[4] else 1


def is_newer(remote, local):
    return parse(remote) > parse(local)


def os_name():
    return 'windows' if sys.platform.startswith('win') else 'mac' if sys.platform == 'darwin' else 'linux'


def _ok_url(url):
    p = urllib.parse.urlsplit(url or '')
    return p.scheme == 'https' and p.hostname in HOSTS and len(url) < 2000


class _KnownHosts(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _ok_url(newurl):
            raise urllib.error.URLError(tr('Redirection refusée : {v}', v=newurl[:120]))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _get(url, limit, timeout):
    if not _ok_url(url):
        raise ValueError(tr('Adresse refusée : {v}', v=url[:120]))
    opener = urllib.request.build_opener(_KnownHosts)
    req = urllib.request.Request(url, headers={'User-Agent': 'Noctule-updater', 'Accept': 'application/octet-stream, application/json'})
    try:
        with opener.open(req, timeout=timeout) as r:
            raw = r.read(limit + 1)
    except (urllib.error.URLError, OSError) as exc:
        raise ValueError(tr('GitHub injoignable : {v}', v=exc)) from exc
    if len(raw) > limit:
        raise ValueError(tr('Réponse trop grosse.'))
    return raw


def latest(get=None, timeout=15):
    """{'version', 'page', 'notes', 'asset'} de la dernière release ; asset = URL de l'archive de ce système (ou '')."""
    data = json.loads((get or _get)(API, 2_000_000, timeout).decode('utf-8'))
    ver = str(data.get('tag_name', ''))
    parse(ver)
    # shortcut: archives toujours nommées sonar-* (nom d'avant Noctule) pour que les anciennes versions se mettent à jour ; à renommer quand plus personne n'est sous 3.4.x
    want = f'sonar-{ver.lstrip("v")}-{os_name()}.zip'
    asset = next((a.get('browser_download_url', '') for a in data.get('assets') or [] if a.get('name') == want), '')
    page = str(data.get('html_url', ''))
    return {'version': ver.lstrip('v'), 'page': page if _ok_url(page) else f'https://github.com/{REPO}/releases',
            'notes': str(data.get('body') or '')[:3000], 'asset': asset if _ok_url(asset) else ''}


def mode(root=ROOT):
    return 'git' if os.path.isdir(os.path.join(root, '.git')) else 'zip'


def apply_git(root=ROOT, run=subprocess.run):
    if not shutil.which('git') and run is subprocess.run:
        raise ValueError(tr('git introuvable : installez git ou utilisez une archive.'))
    st = run(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=root, capture_output=True, text=True)
    if st.returncode:
        raise ValueError(tr('git status a échoué : {v}', v=(st.stderr or '').strip()[:200]))
    if st.stdout.strip():
        raise ValueError(tr('Des fichiers de Noctule ont été modifiés : mise à jour annulée pour ne rien perdre. '
                            'Enregistrez-les ailleurs, ou utilisez « git stash », puis réessayez.'))
    p = run(['git', 'pull', '--ff-only'], cwd=root, capture_output=True, text=True)
    if p.returncode:
        raise ValueError(tr('git pull a échoué : {v}', v=(p.stderr or p.stdout or '').strip()[:300]))
    return (p.stdout or '').strip()


def _members(z, version):
    """(nom dans l'archive, chemin relatif) sûrs : sous sonar-<version>/, sans .., hors fichiers protégés."""
    prefix = f'sonar-{version}/'
    out = []
    for info in z.infolist():
        name = info.filename
        if info.is_dir():
            continue
        if not name.startswith(prefix) or '\\' in name or name.startswith('/'):
            raise ValueError(tr('Archive refusée : chemin inattendu {v}', v=name[:120]))
        rel = name[len(prefix):]
        parts = rel.split('/')
        if not rel or any(p in ('', '.', '..') for p in parts) or ':' in rel:
            raise ValueError(tr('Archive refusée : chemin inattendu {v}', v=name[:120]))
        if rel.startswith(PROTECTED):
            continue
        out.append((info, rel))
    if not any(rel == 'VERSION' for _i, rel in out):
        raise ValueError(tr('Archive refusée : fichier VERSION absent.'))
    return out


def apply_zip(raw, version, root=ROOT):
    """Copie l'archive (octets) par-dessus root ; sauvegarde d'abord les fichiers remplacés. Renvoie le nombre de fichiers."""
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members = _members(z, version)
        if z.read(members[[r for _i, r in members].index('VERSION')][0]).decode('utf-8').strip() != version:
            raise ValueError(tr('Archive refusée : la version ne correspond pas.'))
        backup = os.path.join(root, 'Data', 'updates', f'backup-{current(root)}')
        with tempfile.TemporaryDirectory(dir=root) as stage:  # tout extraire avant de toucher à quoi que ce soit
            for info, rel in members:
                dst = os.path.join(stage, *rel.split('/'))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with z.open(info) as src, open(dst, 'wb') as out:
                    shutil.copyfileobj(src, out)
                if (info.external_attr >> 16) & 0o111:
                    os.chmod(dst, 0o755)
            for _info, rel in members:
                target = os.path.join(root, *rel.split('/'))
                if os.path.isfile(target):
                    keep = os.path.join(backup, *rel.split('/'))
                    os.makedirs(os.path.dirname(keep), exist_ok=True)
                    shutil.copy2(target, keep)
            # VERSION en dernier : une mise à jour interrompue ne se croit jamais installée
            members.sort(key=lambda m: m[1] == 'VERSION')
            done = []  # (cible, existait avant)
            try:
                for _info, rel in members:
                    target = os.path.join(root, *rel.split('/'))
                    existed = os.path.isfile(target)
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    # copie à côté puis os.replace : un disque plein laisse l'ancien fichier, jamais un fichier tronqué
                    shutil.copy2(os.path.join(stage, *rel.split('/')), target + '.tmp')
                    try:
                        os.replace(target + '.tmp', target)
                    finally:
                        if os.path.exists(target + '.tmp'):
                            os.remove(target + '.tmp')
                    done.append((rel, target, existed))
            except OSError as e:  # fichier verrouillé (antivirus, fichier ouvert) : retour à l'état d'avant
                for rel, target, existed in reversed(done):
                    try:
                        if existed:
                            shutil.copy2(os.path.join(backup, *rel.split('/')), target)
                        else:
                            os.remove(target)
                    except OSError:
                        pass
                raise ValueError(tr('Mise à jour annulée, ancienne version remise : {e}', e=e)) from e
    return len(members)


def install(info, root=ROOT, get=None, run=subprocess.run):
    """Installe la release `info` (voir latest). Renvoie un message ; signale si requirements.txt a changé."""
    req = os.path.join(root, 'requirements.txt')
    before = open(req, 'rb').read() if os.path.isfile(req) else b''
    if mode(root) == 'git':
        apply_git(root, run)
    else:
        if not info.get('asset'):
            raise ValueError(tr("Pas d'archive pour ce système dans la release : téléchargez-la depuis {v}", v=info['page']))
        apply_zip((get or _get)(info['asset'], MAX_ZIP, 120), info['version'], root)
    after = open(req, 'rb').read() if os.path.isfile(req) else b''
    msg = tr('Noctule {v} installé. Redémarrez Noctule pour l\'utiliser.', v=info['version'])
    if before != after:
        msg += ' ' + tr('Les dépendances ont changé : relancez l\'installateur.')
    return msg
