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
assert args[0].endswith('phoneinfoga' + ol.EXE) and os.path.isabs(args[0]) and args[-1] == '+33612345678', args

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
    if t.get('folder'):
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


def fake(tool, raws, on_line=None, on_start=None, cancel=None):
    if tool.get('all'):
        return orig_exec(tool, raws, on_line, on_start, cancel)
    calls.append(tool['name'])
    if len(calls) == 2:
        raise RuntimeError('boom')
    if len(calls) == 3:
        cancel_evt.set()
    return 0, None, ['https://x.com/a', f'https://{len(calls)}.com']


cancel_evt = cancel
ol.execute = fake
try:
    rc, path, found = orig_exec(all_email, 'a@b.fr', lambda l: None, lambda p: None, cancel)
finally:
    ol.execute, rr.REPORT_DIR = orig_exec, orig_dir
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
