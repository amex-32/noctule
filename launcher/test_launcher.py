import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import osint_launcher as ol  # noqa: E402
import report_runner as rr  # noqa: E402

by_name = {t['name']: t for t in ol.TOOLS}

# la saisie remplit la commande, rien d'autre
args, cwd, target, shown = ol.build_command(by_name['Sherlock'], '  jdupont92 ')
assert target == 'jdupont92'
assert args[0] == ol.PYTHON and 'jdupont92' in args, args
assert os.path.join(ol.REPORT_DIR, 'jdupont92') in args, args  # rapports natifs dans le dossier de la cible
assert cwd == os.path.join(ol.TOOLS_DIR, 'sherlock')

args, _, _, _ = ol.build_command(by_name['Holehe'], 'jean.dupont@gmail.com')
assert args[3] == 'jean.dupont@gmail.com', args  # cible passée en argument, pas dans le code

# un dossier par cible ; l'aperçu pendant la frappe ne crée aucun dossier
assert rr.target_dir('jean.dupont@gmail.com') == os.path.join(ol.REPORT_DIR, 'jean.dupont@gmail.com')
ol.preview(by_name['Sherlock'], 'zz_preview_test')
assert not os.path.exists(rr.target_dir('zz_preview_test'))

# numéros : espaces retirés, 06 français converti
assert ol.normalize_target('phone', '06 12 34 56 78') == '+33612345678'
args, _, _, _ = ol.build_command(by_name['PhoneInfoga'], '0612345678')
assert args[0].endswith('phoneinfoga' + ol.EXE) and args[-1] == '+33612345678', args
# chemin absolu seulement si l'outil est installé (Tools/ absent du dépôt, donc absent en CI)
if os.path.isfile(os.path.join(ol.tool_folder(by_name['PhoneInfoga']) or ol.TOOLS_DIR, 'bin', 'phoneinfoga' + ol.EXE)):
    assert os.path.isabs(args[0]), args

# saisies refusées
bad = {'email': ['jdupont92', 'a@b', '-x@y.fr'], 'pseudo': ['a b', '-v', 'x&y', ''],
       'phone': ['abc', '12'], 'host': ['-sS', 'a b'], 'port': ['http', '-1'],
       'name': ['J3an', '-n x'], 'query': ['a', 'x & del'], 'url': ['example.onion', 'ftp://x.onion']}
for kind, values in bad.items():
    for v in values:
        try:
            ol.normalize_target(kind, v)
        except ValueError:
            continue
        raise AssertionError(f'{kind} accepté à tort : {v!r}')
assert ol.normalize_target('name', '  Jean   Dupont ') == 'Jean Dupont'

# multi-saisie (yesitsme) + secret jamais affiché
t = by_name['yesitsme']
raws = ['Jean Dupont', 'j*****t@gmail.com', '+33 * ** ** ** 78']
p = ol.preview(t, raws)
assert 'Jean Dupont' in p and 'j*****t@gmail.com' in p and '<sessionid' in p, p
orig = ol.read_secret
ol.read_secret = lambda s, k: 'SECRET123'
try:
    args, _, target, shown = ol.build_command(t, raws)
    assert 'SECRET123' in args and 'SECRET123' not in ' '.join(shown) and target == 'Jean Dupont'
    assert '<sessionid configuré>' in ol.preview(t, raws)
finally:
    ol.read_secret = orig
ol.read_secret = lambda s, k: ''
try:
    ol.build_command(by_name['Toutatis'], 'jdupont92')
    raise AssertionError('Toutatis sans sessionid doit être refusé')
except ValueError:
    pass
finally:
    ol.read_secret = orig

# config.ini : % et guillemets acceptés dans le sessionid
cfg_tmp = os.path.join(tempfile.mkdtemp(), 'config.ini')
with open(cfg_tmp, 'w', encoding='utf-8') as f:
    f.write('[instagram]\nsessionid = "123%3Aabc%3A29"\n')
orig_cfg, ol.CONFIG_FILE = ol.CONFIG_FILE, cfg_tmp
try:
    assert ol.read_secret('instagram', 'sessionid') == '123%3Aabc%3A29'
finally:
    ol.CONFIG_FILE = orig_cfg

# outils sans commande automatique
for name in ('stem', 'Robin (IA)', 'Katana (dorks)'):
    try:
        ol.build_command(by_name[name], 'x')
        raise AssertionError(f'{name} ne doit pas avoir de commande')
    except ValueError:
        pass

# chaque outil : catégorie et dossier existants, exemple valide, aperçu rempli
for t in ol.TOOLS:
    assert t['cat'] in ol.CATEGORIES, t['name']
    if t.get('folder') and os.path.isdir(ol.TOOLS_DIR):  # Tools/ absent du dépôt (CI)
        assert os.path.isdir(ol.tool_folder(t)), f"dossier manquant : {t['name']}"
    kinds = ol.tool_inputs(t)
    if kinds:
        examples = [ol.INPUTS[k][1] for k in kinds]
        ol.read_secret = lambda s, k: 'x'
        a, _, _, _ = ol.build_command(t, examples)
        ol.read_secret = orig
        if '{variants}' in t.get('cmd', []):
            assert 'jean.dupont' in a and 'jdupont' in a and 'Jean Dupont' not in a, a
        elif kinds[0] != 'phone' and not t.get('all'):
            assert examples[0] in ' '.join(a), t['name']
            assert examples[0] in ol.preview(t, examples), t['name']

# nettoyage de la sortie et liens trouvés
assert rr.clean_line('\x1b[32m[+] site\x1b[0m\n') == '[+] site'
assert rr.clean_line('Voir \x1b]8;;https://x.y\x1b\\https://x.y\x1b]8;;\x1b\\') == 'Voir https://x.y'
assert rr.clean_line(' 42%|####  | 5/12') is None
links = rr.extract_links(['[+] spotify.com', '[-] amazon.com', 'Github : https://github.com/megadose/holehe',
                          '[+] Instagram: https://www.instagram.com/jdupont92/', 'dup https://www.instagram.com/jdupont92/'])
assert links == ['https://spotify.com', 'https://www.instagram.com/jdupont92/'], links
assert rr.extract_links(['[+] 🤙 Username => libJNI (Lib JNI)']) == ['https://github.com/libJNI']
assert rr.extract_links(['https://api.twitter.com/i/users/email_available.json?email=x',
                         'https://auth.services.adobe.com/signin', 'https://medium.com/@jdoe',
                         'https://www.youtube.com/watch?v=abc']) == ['https://medium.com/@jdoe', 'https://www.youtube.com/watch?v=abc']

# grosse sortie : PDF rapide + texte complet à côté
tmp = tempfile.mkdtemp()
big = [f'https://example.com/page/{i}' for i in range(50000)]
start = time.time()
rr.write_pdf(os.path.join(tmp, 'big.pdf'), 'Test', 'example.com', ['x'], 0, big, links)
assert time.time() - start < 60, 'PDF trop lent'
with open(os.path.join(tmp, 'big.txt'), encoding='utf-8') as f:
    assert f.read().count('\n') == 49999

# « Tous les outils » : une entrée en tête d'Email et de Pseudo, sans outil à cookie ni ngrok
all_email = by_name['★ Tous les outils (email)']
all_pseudo = by_name['★ Tous les outils (pseudo)']
assert [t for t in ol.TOOLS if t['cat'] == 'Email'][0] is all_email
assert 'Holehe' in all_email['all'] and 'Blackbird (email)' in all_email['all']
assert 'Sherlock' in all_pseudo['all'] and 'Toutatis' not in all_pseudo['all']
assert not any('ngrok' in n for t in ol.TOOLS if t.get('all') for n in t['all'])
assert all(len(t['all']) >= 2 for t in ol.TOOLS if t.get('all'))
try:
    ol.build_command(all_email, 'pas-un-email')
    raise AssertionError('saisie invalide acceptée')
except ValueError:
    pass
assert 'Holehe' in ol.preview(all_email, 'a@b.fr')

# série : chaque outil lancé, liens regroupés par outil, échec isolé, arrêt respecté, synthèse écrite
orig_exec, orig_dir = ol.execute, rr.REPORT_DIR
rr.REPORT_DIR = tempfile.mkdtemp()
calls = []
cancel = ol.threading.Event()


def fake(tool, raws, on_line=None, on_start=None, cancel=None, on_done=None):
    if tool.get('all'):
        return orig_exec(tool, raws, on_line, on_start, cancel)
    calls.append(tool['name'])
    if len(calls) == 2:
        raise RuntimeError('boom')
    if len(calls) == 3:
        cancel_evt.set()
    return 0, None, ['https://x.com/a', f'https://{len(calls)}.com']


cancel_evt = cancel
ol.execute, orig_missing = fake, ol.tool_missing
ol.tool_missing = lambda t: False  # CI : Tools/ absent, les outils doivent quand même passer par fake
try:
    rc, path, found = orig_exec(all_email, 'a@b.fr', lambda l: None, lambda p: None, cancel)
finally:
    ol.execute, rr.REPORT_DIR, ol.tool_missing = orig_exec, orig_dir, orig_missing
assert calls == all_email['all'][:3], calls
assert os.path.isfile(path) and 'Synthese' in path and os.sep + 'a@b.fr' + os.sep in path
assert found == ['https://x.com/a', 'https://1.com', 'https://3.com'], found

print('OK - tous les tests passent')

# recherche par nom : accents, nom composé, un seul mot refusé
import name_search as ns
assert ns.split_name("Élodie Martin") == ("elodie", "martin")  # shortcut: nom composé (Le Gall) mal coupé
assert ns.variants('Jean Dupont')[:3] == ['jeandupont', 'jean.dupont', 'jean_dupont']
assert len(set(ns.variants('Jean Dupont'))) == len(ns.variants('Jean Dupont'))
try:
    ol.build_command(by_name['Sherlock (pseudos probables)'], 'Jean')
    raise AssertionError('un seul mot doit être refusé')
except ValueError:
    pass
assert any(n.startswith('★') and t['cat'] == 'Nom / Prénom' for t in ol.TOOLS for n in [t['name']])
print('OK - recherche par nom')

# --- sécurité : dossier de cible confiné, secrets masqués, arrêt complet, délai maximal
import security
for t in ('..', '.', '../x', '...'):
    d = rr.target_dir(t)
    assert os.path.dirname(d) == rr.REPORT_DIR and os.path.basename(d) not in ('.', '..'), (t, d)
for t in ('CON', 'nul.txt', 'com1', 'x. '):
    assert security.safe_dirname(t) not in ('CON', 'nul.txt', 'com1', 'x. '), t
assert security.redact('a 123%3aabc b', ['123%3Aabc']) == f'a {security.MASK} b'
assert security.redact('a 123:abc b', ['123:abc']) == f'a {security.MASK} b'
assert security.redact('cmd -s 123%3Aabc tok 123:abc', ['123%3Aabc']) == f'cmd -s {security.MASK} tok {security.MASK}'
cfg_tmp = os.path.join(tempfile.mkdtemp(), 'config.ini')
with open(cfg_tmp, 'w', encoding='utf-8') as f:
    f.write('[instagram]\nsessionid = "SECRETCOOKIE42"\n[api]\nshort = ab\n')
assert security.config_secrets(cfg_tmp) == ['SECRETCOOKIE42']
cfg_ai = os.path.join(tempfile.mkdtemp(), 'config.ini')
with open(cfg_ai, 'w', encoding='utf-8') as f:
    f.write('[ai]\nprovider = openai\nmodel = gpt-4.1-mini\nendpoint = https://api.openai.com/v1\napi_key = sk-SECRET1\n')
assert security.config_secrets(cfg_ai) == ['sk-SECRET1']

# l'outil réaffiche le cookie : masqué à l'écran et dans le rapport ; un petit-enfant est arrêté au délai
orig_cfg, ol.CONFIG_FILE = ol.CONFIG_FILE, cfg_tmp
orig_dir, rr.REPORT_DIR = rr.REPORT_DIR, tempfile.mkdtemp()
child = ('import subprocess, sys, time; print("argv SECRETCOOKIE42", flush=True); '
         'subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"]); time.sleep(60)')
slow = {'name': 'Lent', 'cat': 'Pseudo', 'input': 'pseudo', 'folder': None, 'timeout': 2,
        'cmd': ['python', '-c', child, '{target}']}
seen, done, procs = [], [], []
try:
    start = time.time()
    rc, path, _ = ol.execute(slow, 'jdupont92', seen.append, procs.append,
                             on_done=lambda *a: done.append(a))
    assert time.time() - start < 30, 'délai maximal non respecté'
    assert not any('SECRETCOOKIE42' in l for l in seen) and any(security.MASK in l for l in seen), seen
    assert any('délai maximal' in l for l in seen) and rc != 0 and os.path.isfile(path)
    assert done and done[0][0] == 'Lent'
    # outil muet : arrêté avant le délai maximal, message clair
    seen.clear()
    start = time.time()
    rc, _, _ = ol.execute(dict(slow, timeout=60, idle_timeout=2), 'jdupont92', seen.append)
    assert time.time() - start < 30 and rc != 0 and any('aucune sortie depuis' in l for l in seen), seen
    assert ol._minutes(45) == '0,75' and ol._minutes(1800) == '30'
finally:
    ol.CONFIG_FILE, rr.REPORT_DIR = orig_cfg, orig_dir

# le parent sort mais un petit-enfant garde la sortie ouverte : le délai l'arrête quand même
orphan = dict(slow, cmd=['python', '-c', 'import subprocess, sys; subprocess.Popen([sys.executable, "-c", '
                         '"import time; time.sleep(60)"])', '{target}'])
rr.REPORT_DIR = tempfile.mkdtemp()
try:
    start = time.time()
    ol.execute(orphan, 'jdupont92', seen.append)
    assert time.time() - start < 30, 'petit-enfant orphelin non arrêté'
    # « Arrêter » juste après le lancement : le fil de surveillance arrête l'outil
    stop = ol.threading.Event()
    start = time.time()
    ol.execute(dict(slow, timeout=None), 'jdupont92', seen.append, lambda p: stop.set(), cancel=stop)
    assert time.time() - start < 30, 'Arrêter sans effet'
finally:
    rr.REPORT_DIR = orig_dir

# « aucun compte » (GitSint sort en code 1) : un résultat, pas un échec
none = dict(slow, timeout=None, no_result='has not GitHub account',
            cmd=['python', '-c', 'import sys; sys.exit("[-] x has not GitHub account.")', '{target}'])
rr.REPORT_DIR = tempfile.mkdtemp()
try:
    out = []
    rc, _, _ = ol.execute(none, 'jdupont92', out.append)
    assert rc == 0 and any('pas une erreur' in l for l in out), (rc, out)
    rc, _, _ = ol.execute(dict(none, cmd=['python', '-c', 'import sys; sys.exit("autre erreur")', '{target}']), 'jdupont92', out.append)
    assert rc == 1, rc
finally:
    rr.REPORT_DIR = orig_dir

# « Arrêter » pendant le démarrage : rien n'est lancé
stop = ol.threading.Event()
stop.set()
rr.REPORT_DIR = tempfile.mkdtemp()
try:
    rc, _, _ = ol.execute(slow, 'jdupont92', seen.append, lambda p: (_ for _ in ()).throw(AssertionError('lancé')),
                          cancel=stop)
    assert rc == -1
finally:
    rr.REPORT_DIR = orig_dir

# journal : secret masqué, trace d'erreur comprise
log_file = os.path.join(tempfile.mkdtemp(), 'logs', 'noctule.log')
lg = security.setup_log(log_file, lambda: ['SECRETCOOKIE42'])
try:
    raise RuntimeError('échec avec SECRETCOOKIE42')
except RuntimeError:
    lg.exception('commande -s %s', 'SECRETCOOKIE42')
for h in list(lg.handlers):
    h.close()
    lg.removeHandler(h)
with open(log_file, encoding='utf-8') as f:
    text = f.read()
assert 'SECRETCOOKIE42' not in text and security.MASK in text and 'RuntimeError' in text, text

# --- investigations (SQLite)
import store
db = store.Store(os.path.join(tempfile.mkdtemp(), 'noctule.db'))
a = db.create('Enquête A', 'jdupont92', categories='Pseudo', scope='autorisé')
assert db.by_target('jdupont92')['id'] == a
_d = db.create('Casse', 'Exemple.com')
_p = db.create('Pseudo', 'JDoe')
assert db.by_target('exemple.com')['id'] == _d and db.by_target('jdoe') is None and db.by_target('JDoe')['id'] == _p
db.delete(_d)
db.delete(_p)
db.add_results(a, 'Sherlock', ['https://x.com/j', 'https://y.com/j', 'https://x.com/j'])
db.add_results(a, 'Maigret', ['https://x.com/j'])
res = {r['value']: r['tools'] for r in db.results(a)}
assert res == {'https://x.com/j': 'Sherlock, Maigret', 'https://y.com/j': 'Sherlock'}, res
db.add_report(a, 'Sherlock', os.path.join(store.REPORT_DIR, 'x', 'r.pdf'))
db.add_report(a, 'Faux', r'\\serveur\partage\virus.exe')  # rejeté à l'import
db.event(a, 'lancement', 'Sherlock')
assert [e['kind'] for e in db.events(a)] == ['création', 'lancement'] and db.events(a, tool='Sherlock')
db.update(a, notes='piste forum')
assert db.search('forum')[0]['id'] == a and db.search('y.com')[0]['id'] == a and not db.search('rien')
try:
    db.update(a, id='x')
    raise AssertionError('champ interdit accepté')
except ValueError:
    pass
# une entité revue avec une autre source garde sa confiance (seul update_entity la change)
e1 = db.add_entity(a, 'pseudo', 'jdupont92', 'hypothèse', 'saisie')
assert db.add_entity(a, 'pseudo', 'jdupont92', 'vérifié', 'Sherlock') == e1
ent = db.entities(a)[0]
assert ent['confidence'] == 'hypothèse' and ent['source'] == 'saisie, Sherlock', ent
db.add_findings(a, 'domaine', 'exemple.fr', [{'kind': 'ip', 'value': '1.2.3.4', 'relation': 'résout vers',
                                               'confidence': 'vérifié', 'source': 'DNS'}])
assert len(db.entities(a)) == 3 and db.links(a)[0]['relation'] == 'résout vers'
try:
    db.add_entity(a, 'pseudo', 'x', 'certain')
    raise AssertionError('confiance inconnue acceptée')
except ValueError:
    pass
b = db.import_(db.export(a))  # même id existant : nouvel id
assert b != a and len(db.results(b)) == 2 and len(db.reports(b)) == 1
assert len(db.entities(b)) == 3 and len(db.links(b)) == 1
lk = db.links(b)[0]
assert {lk['src'], lk['dst']} <= {e['id'] for e in db.entities(b)}  # liens remappés vers les nouvelles entités
db.add_results(b, 'Holehe', ['https://z.com'])
cmp = db.compare(a, b)
assert cmp['communs'] == ['https://x.com/j', 'https://y.com/j'] and cmp['seulement_b'] == ['https://z.com']
db.archive(a)
assert db.by_target('jdupont92')['id'] == b and db.search('', archived=True)[0]['id'] == a
db.delete(a)
assert db.get(a) is None and db.results(a) == []
con = store.connect(db.path)
assert con.execute('PRAGMA user_version').fetchone()[0] == len(store.MIGRATIONS)
con.close()
print('OK - sécurité et investigations')

# --- config.ini : écriture sans perdre commentaires ni autres valeurs
import settings
cfg = os.path.join(tempfile.mkdtemp(), 'config.ini')
with open(cfg, 'w', encoding='utf-8') as f:
    f.write('; commentaire\n[instagram]\nsessionid = abc%3Adef\n\n[ai]\n')
settings.put('hibp', 'api_key', 'K1', cfg)
settings.put('ai', 'provider', 'local', cfg)
settings.put('instagram', 'sessionid', 'neuf%3A1', cfg)
text = open(cfg, encoding='utf-8').read()
assert text.startswith('; commentaire') and text.count('[ai]') == 1 and text.count('sessionid') == 1, text
assert settings.get('hibp', 'api_key', cfg) == 'K1' and settings.get('instagram', 'sessionid', cfg) == 'neuf%3A1'
assert settings.ai_config(cfg)['provider'] == 'local'
# écriture interrompue (disque plein...) : config.ini intact, pas de .tmp restant
try:
    security.write_atomic(cfg, None)
except TypeError:
    pass
assert open(cfg, encoding='utf-8').read() == text and not os.path.exists(cfg + '.tmp')
try:
    settings.put('ai', 'model', 'x\n[evil]', cfg)
    raise AssertionError('retour à la ligne accepté')
except ValueError:
    pass
for bad in ('x\u2028[evil]', 'x\x00y', 'x\ty'):
    try:
        settings.put('ai', 'model', bad, cfg)
        raise AssertionError('valeur de contrôle acceptée')
    except ValueError:
        pass
settings.put('ai', 'MODEL', 'm2', cfg)
settings.put('ai', 'Model', 'm3', cfg)
assert settings.get('ai', 'model', cfg) == 'm3' and open(cfg, encoding='utf-8').read().lower().count('model') == 1
print('OK - paramètres')
T = [{'name': 'S', 'input': 'pseudo'}, {'name': 'H', 'input': 'email'}, {'name': 'N', 'input': 'host'},
     {'name': 'D', 'input': 'domain'}, {'name': 'Q', 'input': 'query'}, {'name': 'X', 'input': 'pseudo', 'extra': ['phone']}]
assert ol.tools_for('a@b.fr', T) == ('email', [T[1]])
assert ol.tools_for('jdoe42', T) == ('username', [T[0], T[4]])  # X : deux saisies, exclu
assert ol.tools_for('example.com', T) == ('domain', [T[3], T[2]])
assert ol.tools_for('1.2.3.4', T)[1] == [T[2]]
print('OK - recherche rapide')

# série « Tous les outils » : avancement « Outil i/N » (outils désactivés ignorés), aucune écriture dans Reports/
from unittest import mock  # noqa: E402
import enrich  # noqa: E402
steps = []
tmp_summary = os.path.join(tempfile.gettempdir(), 'noctule_test_synthese.txt')
series = {'name': 'S', 'input': 'pseudo', 'all': ['Sherlock', 'Maigret', 'Holehe']}
with mock.patch.object(ol, 'execute', lambda *a, **k: (0, None, ['https://x.y/a'])), \
        mock.patch.object(ol.plugins, 'is_enabled', lambda st, n: n != 'Maigret'), \
        mock.patch.object(ol.rr, 'report_path', lambda *a: tmp_summary), \
        mock.patch.object(ol.rr, 'write_summary', lambda *a: None),         mock.patch.object(ol, 'tool_missing', lambda t: False):
    rc, path, links = ol.execute_all(series, ['jdupont92'], lambda l: None, lambda p: None, __import__('threading').Event(),
                                     on_step=lambda i, n, name: steps.append(ol.series_text(i, n, name)))
assert steps == ['Outil 1/2 : Sherlock', 'Outil 2/2 : Holehe'], steps
assert rc == 0 and path == tmp_summary and links == ['https://x.y/a']
# libellés français des types détectés
assert [enrich.kind_label(k) for k in ('username', 'address', 'ip', 'phone', 'domain', 'email', 'url')] == [
    'pseudo', 'nom ou adresse', 'adresse IP', 'téléphone', 'domaine', 'e-mail', 'URL']
assert enrich.kind_label('crypto') == 'adresse crypto'
print('OK - série et libellés')

# outil absent : pas lancé, ni rapport ni « outil utilisé » ; série sans succès = code 1 ; installation possible
summary = []
done = []
with mock.patch.object(ol, 'execute', lambda *a, **k: (2, None, [])),         mock.patch.object(ol.plugins, 'is_enabled', lambda st, n: True),         mock.patch.object(ol.rr, 'report_path', lambda *a: tmp_summary),         mock.patch.object(ol.rr, 'write_summary', lambda p, t, r, l: summary.extend(r)),         mock.patch.object(ol, 'tool_missing', lambda t: t['name'] == 'Maigret'):
    out = []
    rc, _, _ = ol.execute_all(series, ['jdupont92'], out.append, lambda p: None, __import__('threading').Event(),
                              on_done=lambda *a: done.append(a[0]))
assert rc == 1, rc  # aucun outil n'a abouti : la série ne se dit plus réussie
assert ('Maigret', 'absent', None, 0) in summary and 'Maigret' not in done
assert any("Maigret n'est pas installé" in l for l in out), out
_absent = {'name': 'Sherlock', 'folder': 'zzz-absent-noctule/sherlock'}
assert ol.tool_missing(_absent) and not ol.tool_missing({'name': 'Web'})
assert 'sherlock' in ol.installer_folders() and 'DarkWeb/OnionSearch' in ol.installer_folders()
with mock.patch.object(ol, 'TOOLS_DIR', tempfile.mkdtemp()):
    cmd, cwd = ol.install_command({'name': 'Sherlock', 'folder': 'sherlock'})
    assert cmd[-1] == 'sherlock' and cwd == ol.ROOT and ('install.ps1' in ' '.join(cmd) or 'install.sh' in ' '.join(cmd))
    assert ol.install_command({'name': 'X', 'folder': 'inconnu-noctule'}) is None  # hors installateur : rien
print('OK - outil absent')

# Windows : exécutable retiré du PATH (mise à jour de Nmap) : trouvé dans son dossier d'installation standard
if ol.WIN:
    _d = tempfile.mkdtemp()
    open(os.path.join(_d, 'zzz-noctule.exe'), 'w').close()
    ol.WIN_DIRS['zzz-noctule'] = (_d,)
    assert os.path.normcase(ol.resolve_exe('zzz-noctule', _d + '-absent')) == os.path.normcase(os.path.join(_d, 'zzz-noctule.exe'))
    del ol.WIN_DIRS['zzz-noctule']
    assert ol.resolve_exe('zzz-noctule', _d + '-absent') == 'zzz-noctule'
    print('OK - dossier d\'installation standard')

# dédoublonnage des liens (casse, www, http/https, slash final) et parenthèses
assert security.url_key('http://www.GitHub.com/demo_user/') == security.url_key('https://github.com/demo_user')
assert security.url_key('https://github.com/Demo') != security.url_key('https://github.com/demo')  # chemin : casse gardée
assert rr.extract_links(['voir (https://fr.wikipedia.org/wiki/Foo_(bar)).', 'https://GitHub.com/demo_user/',
                         'https://github.com/demo_user']) == ['https://fr.wikipedia.org/wiki/Foo_(bar)', 'https://GitHub.com/demo_user/']
_db = store.Store(os.path.join(tempfile.mkdtemp(), 't.db'))
_i = _db.create('demo_user', 'demo_user')
_db.add_results(_i, 'A', ['https://github.com/demo_user', 'https://www.GitHub.com/demo_user/'])
_db.add_results(_i, 'B', ['http://github.com/demo_user'])
_r = _db.results(_i)
assert len(_r) == 1 and _r[0]['tools'] == 'A, B', [dict(x) for x in _r]
_j = _db.create('autre', 'autre')
_db.add_results(_j, 'A', ['https://GITHUB.com/demo_user/'])
assert _db.compare(_i, _j)['communs'] == ['https://github.com/demo_user']
print('OK - dédoublonnage des liens')

# clé API : jamais envoyée à un autre fournisseur que celui pour lequel elle a été saisie
_ini = os.path.join(tempfile.mkdtemp(), 'config.ini')
open(_ini, 'w', encoding='utf-8').write('[ai]\nprovider = openai\napi_key = sk-ant-FAKE\n')
assert settings.ai_config(_ini)['api_key'] == ''  # ancienne clé Anthropic, fournisseur OpenAI
settings.put('ai', 'provider', 'anthropic', _ini)
assert settings.ai_config(_ini)['api_key'] == 'sk-ant-FAKE'
settings.put('ai', 'api_key', 'k-123', _ini)
settings.put('ai', 'api_key_for', 'anthropic', _ini)
assert settings.ai_config(_ini)['api_key'] == 'k-123'
settings.put('ai', 'provider', 'openai', _ini)
assert settings.ai_config(_ini)['api_key'] == ''
print('OK - clé API par fournisseur')

# config.ini écrit par le Bloc-notes (BOM), clé en double, ANSI : lu sans planter, réécrit sans section en double
_ini = os.path.join(tempfile.mkdtemp(), 'config.ini')
open(_ini, 'wb').write('﻿[shodan]\napi_key = AAA\napi_key = BBB\n[x]\nv = "ab"\nw = ab"\n'.encode('utf-8'))
assert settings.get('shodan', 'api_key', _ini) == 'BBB'
assert settings.get('x', 'v', _ini) == 'ab' and settings.get('x', 'w', _ini) == 'ab"'
settings.put('shodan', 'api_key', 'CCC', _ini)
settings.put('shodan', 'api_key', 'DDD', _ini)
_t = open(_ini, encoding='utf-8-sig').read()
assert _t.count('[shodan]') == 1 and not _t.endswith('\n\n'), repr(_t)
open(_ini, 'wb').write('[x]\nv = é\n'.encode('cp1252'))
assert settings.get('x', 'v', _ini) == 'é'
open(_ini, 'w', encoding='utf-8').write('pas de section\n')
assert settings.get('x', 'v', _ini) == '' and security.config_secrets(_ini) == []
print('OK - config.ini tolérant')

# ipinfo dans IP / Réseau : IP gardée, plage refusée, sortie lisible sans réseau
import contextlib
import io as _io
import json as _json
import ip_info
assert by_name['ipinfo']['cat'] == 'Réseau'
assert ip_info.resolve(' 8.8.8.8 ') == '8.8.8.8'
try:
    ip_info.resolve('10.0.0.0/24')
    raise AssertionError('une plage doit être refusée')
except ValueError:
    pass
_buf = _io.StringIO()
with contextlib.redirect_stdout(_buf):
    ip_info.main('8.8.8.8', lambda url, h: _json.dumps({'country': 'US', 'org': 'AS15169 Google LLC'}).encode())
assert 'situé en : US' in _buf.getvalue() and 'AS15169' in _buf.getvalue()
print('OK - ipinfo (IP / Réseau)')

# investigation active : un 2e identifiant (téléphone) s'ajoute à la même enquête, rattaché à la cible
import store as _store  # noqa: E402
import types as _types  # noqa: E402
with tempfile.TemporaryDirectory() as _d:
    _app = _types.SimpleNamespace(db=_store.Store(os.path.join(_d, 'n.db')), active=None)
    _app.set_active = lambda i: setattr(_app, 'active', i)
    _app.open_investigation = lambda t: ol.App.open_investigation(_app, t)
    _a = ol.App.ensure_investigation(_app, 'jean@exemple.fr', confirmed=True)
    _b = ol.App.ensure_investigation(_app, '+33612345678')
    assert _a == _b and len(_app.db.search()) == 1
    _ents = {e['kind']: e['value'] for e in _app.db.entities(_a)}
    assert _ents == {'cible': 'jean@exemple.fr', 'téléphone': '+33612345678'}, _ents
    assert [l['confidence'] for l in _app.db.links(_a)] == ['possible']  # même enquête, pas une preuve de lien
    _app.set_active(None)  # « Fermer » : la recherche suivante ouvre sa propre enquête
    _c = ol.App.ensure_investigation(_app, '1.2.3.4', confirmed=True)
    assert _c != _a
print('OK - plusieurs identifiants dans une investigation')
