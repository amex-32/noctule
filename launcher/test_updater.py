"""updater : versions, lecture de la release, archive sûre (chemins, fichiers protégés, sauvegarde), mode git. Sans réseau."""
import io
import json
import os
import tempfile
import types
import zipfile

import updater as u

# versions
assert u.parse('v3.1.0') == (3, 1, 0, 1) and u.parse('3.0.0-dev') < u.parse('3.0.0')
assert u.is_newer('3.0.1', '3.0.0') and u.is_newer('3.0.0', '3.0.0-dev')
assert not u.is_newer('3.0.0', '3.0.0') and not u.is_newer('2.9.9', '3.0.0') and u.is_newer('3.10.0', '3.9.0')
for bad in ('', 'latest', '3.0', '../3.0.0'):
    try:
        u.parse(bad)
        raise AssertionError(bad)
    except ValueError:
        pass

# adresses
assert u._ok_url('https://github.com/amex-32/noctule/releases/download/v3.0.0/x.zip')
assert not u._ok_url('http://github.com/x') and not u._ok_url('https://evil.example/x')
assert not u._ok_url('https://github.com.evil.example/x')
try:
    u._get('https://evil.example/x', 10, 1)
    raise AssertionError('hôte inconnu accepté')
except ValueError:
    pass

# release
name = f'sonar-3.1.0-{u.os_name()}.zip'
rel = {'tag_name': 'v3.1.0', 'html_url': 'https://github.com/amex-32/noctule/releases/tag/v3.1.0', 'body': 'notes',
       'assets': [{'name': name, 'browser_download_url': 'https://github.com/amex-32/noctule/releases/download/v3.1.0/' + name},
                  {'name': 'sonar-3.1.0-autre.zip', 'browser_download_url': 'https://github.com/x'}]}
info = u.latest(get=lambda url, limit, t: json.dumps(rel).encode())
assert info['version'] == '3.1.0' and info['asset'].endswith(name) and info['notes'] == 'notes', info
rel2 = dict(rel, assets=[{'name': name, 'browser_download_url': 'https://evil.example/' + name}], html_url='javascript:x')
info2 = u.latest(get=lambda url, limit, t: json.dumps(rel2).encode())
assert info2['asset'] == '' and info2['page'].startswith('https://github.com/'), info2
try:
    u.latest(get=lambda url, limit, t: json.dumps({'tag_name': 'bad'}).encode())
    raise AssertionError('tag invalide accepté')
except ValueError:
    pass


def make_zip(files, ver='3.1.0'):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        for n, data in files.items():
            z.writestr(n if n.startswith(('sonar-', '/', '..')) else f'sonar-{ver}/{n}', data)
    return b.getvalue()


with tempfile.TemporaryDirectory() as root:
    def write(rel, text):
        p = os.path.join(root, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(text)

    def read(rel):
        with open(os.path.join(root, *rel.split('/')), encoding='utf-8') as f:
            return f.read()

    write('VERSION', '3.0.0\n')
    write('launcher/app.py', 'old')
    write('launcher/config.ini', 'secret')
    write('Data/noctule.db', 'db')
    write('requirements.txt', 'reportlab\n')
    assert u.mode(root) == 'zip'
    raw = make_zip({'VERSION': '3.1.0\n', 'launcher/app.py': 'new', 'launcher/new.py': 'n',
                    'launcher/config.ini': 'PIEGE', 'Data/noctule.db': 'PIEGE', 'requirements.txt': 'reportlab\nrequests\n'})
    msg = u.install({'version': '3.1.0', 'asset': 'https://github.com/a.zip', 'page': ''}, root,
                    get=lambda url, limit, t: raw)
    assert 'installateur' in msg, msg
    assert read('VERSION').strip() == '3.1.0' and read('launcher/app.py') == 'new' and read('launcher/new.py') == 'n'
    assert read('launcher/config.ini') == 'secret' and read('Data/noctule.db') == 'db'  # jamais écrasés
    assert read('Data/updates/backup-3.0.0/launcher/app.py') == 'old'  # sauvegarde avant remplacement
    assert not [d for d in os.listdir(root) if d.startswith('tmp')]  # dossier d'extraction supprimé

    # archives refusées, rien n'est modifié
    for bad in ({'VERSION': '3.2.0', '../evil.py': 'x'}, {'VERSION': '3.2.0', 'sonar-9.9.9/x.py': 'x'},
                {'launcher/x.py': 'x'}, {'VERSION': '9.9.9'}):
        try:
            u.apply_zip(make_zip(bad, '3.2.0'), '3.2.0', root)
            raise AssertionError(bad)
        except ValueError:
            pass
    assert read('VERSION').strip() == '3.1.0'
    # fichier verrouillé au milieu : tout est remis comme avant, VERSION intact, aucun .tmp
    real_replace, calls = os.replace, []

    def locked(a, b):
        calls.append(b)
        if len(calls) == 2:
            raise PermissionError('fichier verrouillé')
        real_replace(a, b)
    u.os.replace = locked
    try:
        u.apply_zip(make_zip({'VERSION': '3.2.0', 'launcher/app.py': 'v32', 'launcher/b.py': 'b32',
                              'launcher/neuf.py': 'n'}, '3.2.0'), '3.2.0', root)
        raise AssertionError('échec non signalé')
    except ValueError as e:
        assert 'annulée' in str(e), e
    finally:
        u.os.replace = real_replace
    assert read('VERSION').strip() == '3.1.0' and u.current(root) == '3.1.0'
    assert not os.path.exists(os.path.join(root, 'launcher', 'neuf.py'))
    assert not [f for d, _, fs in os.walk(root) for f in fs if f.endswith('.tmp')]
    try:
        u.install({'version': '3.2.0', 'asset': '', 'page': 'https://github.com/amex-32/noctule/releases'}, root)
        raise AssertionError('sans archive accepté')
    except ValueError:
        pass

# mode git : refus si fichiers modifiés, sinon pull --ff-only
with tempfile.TemporaryDirectory() as root:
    os.makedirs(os.path.join(root, '.git'))
    assert u.mode(root) == 'git'
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        out = (' M launcher/x.py\n' if dirty else '') if cmd[1] == 'status' else 'Fast-forward'
        return types.SimpleNamespace(returncode=0, stdout=out, stderr='')

    dirty = True
    try:
        u.apply_git(root, run)
        raise AssertionError('copie modifiée acceptée')
    except ValueError as exc:
        assert 'modifi' in str(exc)
    assert ['git', 'pull', '--ff-only'] not in calls
    dirty = False
    u.install({'version': '3.1.0', 'asset': '', 'page': ''}, root, run=run)
    assert calls[-1] == ['git', 'pull', '--ff-only'], calls
print('OK')
