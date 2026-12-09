"""Tests des plugins : aucun réseau, tout dans un dossier temporaire (ni plugins/ ni Tools/ réels)."""
import copy
import json
import os
import tempfile

import osint_launcher as ol
import plugins as pl

INPUTS = ol.INPUTS
GOOD = {
    'id': 'monoutil', 'name': 'Mon outil', 'description': 'Test', 'category': 'Email', 'version': '1.0',
    'input': 'email', 'extra': ['pseudo'], 'folder': 'monoutil', 'cmd': ['python', 'run.py', '{target}', '{target2}', '{outdir}'],
    'timeout': 60, 'outputs': ['text', 'pdf'], 'dependencies': {'python': ['json'], 'binaries': ['introuvable_xyz']},
    'install': {'git': 'https://github.com/exemple/monoutil'}, 'terms': 'Usage légal seulement.',
    'source': 'https://github.com/exemple/monoutil', 'license': 'MIT'}


def errs(**changes):
    m = copy.deepcopy(GOOD)
    for k, v in changes.items():
        if v is KeyError:
            m.pop(k)
        else:
            m[k] = v
    return pl.validate(m, INPUTS)


def write(d, m, name=None):
    path = os.path.join(d, (name or m['id']) + '.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(m, f)
    return path


# validation : bon manifeste, puis chaque règle
assert pl.validate(GOOD, INPUTS) == []
assert errs(timeout=None) == [] and errs(timeout=KeyError, install=KeyError) == [] and errs(extra=KeyError, cmd=['python', 'x.py', '{target}']) == []
assert errs(extra=KeyError)  # {target2} sans « extra »
for bad in (dict(id='A b'), dict(id='x' * 41), dict(inconnu=1), dict(input='nimporte'), dict(extra=['a']),
            dict(folder='../x'), dict(folder='/abs'), dict(folder='C:/x'), dict(folder='a/../b'), dict(folder='a\\b'),
            dict(cmd=[]), dict(cmd=['python', '{inconnu}']), dict(cmd=['python', '{target3}']),
            dict(cmd=['/usr/bin/python']), dict(cmd=['../x.py']), dict(cmd=['bash', '-c', 'x']), dict(cmd=['sh.exe']),
            dict(cmd=['python', 5]), dict(timeout=0), dict(timeout=90000), dict(timeout='5'), dict(timeout=True),
            dict(outputs=['exe']), dict(outputs=[]), dict(dependencies={'python': ['a.b']}),
            dict(dependencies={'x': []}), dict(name='x' * 61), dict(version=KeyError), dict(terms='x' * 4001),
            dict(source='http://exemple.com'), dict(source='https://u:p@exemple.com/'),
            dict(install={'git': 'https://evil.example/x'}), dict(install={'git': 'http://github.com/a/b'}),
            dict(install={'git': 'https://github.com@evil.example/a/b'}), dict(install={'git': 'file:///etc'}),
            dict(install={'pip': 'paquet'}), dict(install={'pip': '-e x==1'}), dict(install={'requirements': '../r.txt'}),
            dict(install={'pip': 'a==1', 'git': 'https://github.com/a/b'}), dict(install={})):
    assert errs(**bad), bad
assert pl.validate([], INPUTS) and pl.validate({}, INPUTS)
assert not errs(install={'pip': 'socialscan==1.4.2'}) and not errs(install={'requirements': 'requirements.txt'})
for host in ('gitlab.com', 'codeberg.org'):
    assert not errs(install={'git': f'https://{host}/a/b.git'})

with tempfile.TemporaryDirectory() as tmp:
    pdir, tools = os.path.join(tmp, 'plugins'), os.path.join(tmp, 'Tools')
    os.makedirs(pdir)
    os.makedirs(tools)

    # load_all : valide, invalide, JSON cassé, trop gros, id différent du fichier, state/catalog ignorés
    write(pdir, GOOD)
    write(pdir, dict(GOOD, id='casse', cmd=['python', '{x}']))
    with open(os.path.join(pdir, 'json.json'), 'w') as f:
        f.write('{pas du json')
    with open(os.path.join(pdir, 'gros.json'), 'w') as f:
        f.write(' ' * (pl.MAX_MANIFEST + 1))
    write(pdir, dict(GOOD, id='autre'), 'mauvaisnom')
    write(pdir, {}, 'state')
    recs = {r['id']: r for r in pl.load_all(INPUTS, pdir)}
    assert set(recs) == {'monoutil', 'casse', 'json', 'gros', 'mauvaisnom'}, set(recs)
    assert recs['monoutil']['manifest'] and not recs['monoutil']['errors'] and len(recs['monoutil']['sha256']) == 64
    assert all(recs[i]['manifest'] is None and recs[i]['errors'] for i in ('casse', 'json', 'gros', 'mauvaisnom'))
    assert pl.load_all(INPUTS, os.path.join(tmp, 'absent')) == []

    # approbation : liée au hash ; manifeste modifié = à réapprouver
    assert pl.load_state(pdir) == {}
    rec = recs['monoutil']
    assert not pl.is_approved({}, rec) and pl.plugin_tools(INPUTS, (), pdir) == []
    pl.approve(rec, pdir)
    st = pl.load_state(pdir)
    assert pl.is_approved(st, rec) and st['monoutil']['enabled'] is True
    assert [t['name'] for t in pl.plugin_tools(INPUTS, (), pdir)] == ['Mon outil']
    assert pl.plugin_tools(INPUTS, {'Mon outil'}, pdir) == []  # nom déjà pris par un autre outil
    write(pdir, dict(GOOD, version='2.0'))
    rec2 = pl.load_file(os.path.join(pdir, 'monoutil.json'), INPUTS)
    assert rec2['sha256'] != rec['sha256'] and not pl.is_approved(pl.load_state(pdir), rec2)
    assert pl.plugin_tools(INPUTS, (), pdir) == []
    pl.approve(rec2, pdir)
    pl.update_state('monoutil', pdir, enabled=False)
    assert pl.plugin_tools(INPUTS, (), pdir) == [] and not pl.is_enabled(pl.load_state(pdir), 'monoutil')
    pl.update_state('monoutil', pdir, enabled=True)

    # état : atomique (pas de .tmp restant), robuste au fichier cassé, last_run / last_error
    assert not [n for n in os.listdir(pdir) if n.endswith('.tmp')]
    pl.record_run('Holehe', 1, '', ['a', 'b'], pdir)
    e = pl.load_state(pdir)['Holehe']
    assert e['last_run']['rc'] == 1 and e['last_error'] == 'a\nb' and pl.is_enabled(pl.load_state(pdir), 'Holehe')
    pl.record_run('Holehe', 0, 'r.pdf', ['x'], pdir)
    e = pl.load_state(pdir)['Holehe']
    assert e['last_error'] == '' and e['last_run']['report'] == 'r.pdf'
    with open(os.path.join(pdir, 'state.json'), 'w') as f:
        f.write('pas du json')
    assert pl.load_state(pdir) == {}

    # to_tool : format de TOOLS
    t = pl.to_tool(GOOD)
    assert t == {'name': 'Mon outil', 'cat': 'Email', 'input': 'email', 'desc': 'Test', 'cmd': GOOD['cmd'],
                 'plugin': 'monoutil', 'extra': ['pseudo'], 'folder': 'monoutil', 'timeout': 60}, t
    assert 'timeout' not in pl.to_tool(dict(GOOD, timeout=KeyError) if False else {k: v for k, v in GOOD.items() if k != 'timeout'})
    assert pl.to_tool(dict(GOOD, timeout=None))['timeout'] is None
    ol.tool_folder(t)

    # intégration à TOOLS (dossiers temporaires) : plugin approuvé ajouté, 'all' et outils intégrés intacts
    builtin = [x['name'] for x in ol.TOOLS]
    pl.save_state({'monoutil': {'approved_sha256': pl.sha256_file(os.path.join(pdir, 'monoutil.json')), 'enabled': True}}, pdir)
    added = pl.plugin_tools(INPUTS, {x['name'] for x in ol.TOOLS}, pdir)
    assert [x['plugin'] for x in added] == ['monoutil'] and [x['name'] for x in ol.TOOLS] == builtin
    assert not any(x.get('plugin') for x in ol.TOOLS)
    saved_pdir = pl.PLUGINS_DIR
    pl.PLUGINS_DIR = pdir  # load_plugin_tools lit le dossier par défaut du module
    try:
        n = len(ol.TOOLS)
        ol.reload_plugin_tools()
        assert len(ol.TOOLS) == n + 1 and ol.TOOLS[-1]['plugin'] == 'monoutil'
        assert ol.state_key('Mon outil') == 'monoutil' and ol.state_key('Holehe') == 'Holehe'
        assert not any(a for t_ in ol.TOOLS if t_.get('all') for a in t_['all'] if a == 'Mon outil')
        ol.reload_plugin_tools()
        assert len(ol.TOOLS) == n + 1  # pas de doublon au rechargement
        pl.update_state('monoutil', pdir, enabled=False)
        ol.reload_plugin_tools()
        assert len(ol.TOOLS) == n
    finally:
        pl.PLUGINS_DIR = saved_pdir
        ol.reload_plugin_tools()
    assert len(ol.TOOLS) == n - 0 and not any(x.get('plugin') for x in ol.TOOLS)

    # vérification : dossier absent, module présent, binaire absent
    c = pl.check(GOOD, tools)
    assert c == {'installed': False, 'missing_python': [], 'missing_binaries': ['introuvable_xyz']}, c
    os.makedirs(os.path.join(tools, 'monoutil'))
    assert pl.check(GOOD, tools)['installed']
    assert pl.check(dict(GOOD, dependencies={'python': ['module_inexistant_xyz']}), tools)['missing_python'] == ['module_inexistant_xyz']

    # plans : git clone seulement si le dossier n'existe pas ; jamais de shell
    m = dict(GOOD, folder='nouveau')
    args, cwd = pl.install_plan(m, tools, 'py')
    assert args == ['git', 'clone', '--depth', '1', '--', GOOD['install']['git'], os.path.join(tools, 'nouveau')] and cwd == tools
    try:
        pl.install_plan(GOOD, tools, 'py')  # dossier déjà présent
        raise AssertionError('clone sur dossier existant')
    except ValueError:
        pass
    try:
        pl.update_plan(GOOD, tools, 'py')  # pas de .git
        raise AssertionError('mise à jour sans dépôt')
    except ValueError:
        pass
    os.makedirs(os.path.join(tools, 'monoutil', '.git'))
    args, cwd = pl.update_plan(GOOD, tools, 'py')
    assert args == ['git', '-C', os.path.join(tools, 'monoutil'), 'pull', '--ff-only', '--', GOOD['install']['git']] and cwd == os.path.join(tools, 'monoutil')
    mp = dict(GOOD, install={'pip': 'socialscan==1.4.2'})
    assert pl.install_plan(mp, tools, 'py')[0] == ['py', '-m', 'pip', 'install', 'socialscan==1.4.2']
    assert pl.update_plan(mp, tools, 'py')[0] == ['py', '-m', 'pip', 'install', '-U', 'socialscan']
    mr = dict(GOOD, install={'requirements': 'requirements.txt'})
    assert pl.install_plan(mr, tools, 'py') == (['py', '-m', 'pip', 'install', '-r', 'requirements.txt'],
                                                os.path.join(tools, 'monoutil'))
    assert pl.update_plan(mr, tools, 'py')[0][-3:] == ['-U', '-r', 'requirements.txt']
    for fn in (pl.install_plan, pl.update_plan):
        try:
            fn({k: v for k, v in GOOD.items() if k != 'install'}, tools, 'py')
            raise AssertionError('plan sans install')
        except ValueError:
            pass

    # ajout depuis un fichier : copie non approuvée, refus si l'id existe, remplacement explicite
    dest = os.path.join(tmp, 'p2')
    src = write(tmp, dict(GOOD, id='nouveau1'), 'nimportequoi')
    rec = pl.add_from_file(src, INPUTS, dest)
    assert rec['id'] == 'nouveau1' and os.path.isfile(os.path.join(dest, 'nouveau1.json')) and rec['manifest']
    assert pl.load_state(dest) == {} and not pl.is_approved(pl.load_state(dest), rec)
    try:
        pl.add_from_file(src, INPUTS, dest)
        raise AssertionError('id existant accepté')
    except ValueError as exc:
        assert 'existe déjà' in str(exc)
    pl.add_from_file(src, INPUTS, dest, overwrite=True)
    try:
        pl.add_from_file(write(tmp, dict(GOOD, cmd=[]), 'mauvais'), INPUTS, dest)
        raise AssertionError('manifeste invalide accepté')
    except ValueError:
        pass
    assert sorted(os.listdir(dest)) == ['nouveau1.json']

    # catalogue : local livré valide (exemple marqué), entrées invalides ignorées, écriture non approuvée
    shipped = pl.local_catalog(INPUTS)
    assert shipped and all(not pl.validate(e['manifest'], INPUTS) for e in shipped)
    assert [e['manifest']['id'] for e in shipped if e['example']] == ['socialscan']
    assert all(e['manifest'].get('install', {}).get('pip', '==').count('==') == 1 for e in shipped)  # versions figées
    # cible toujours passée en argument séparé, jamais collée dans du code « python -c »
    for e in shipped:
        cmd = e['manifest']['cmd']
        if '-c' in cmd:
            assert '{target}' not in cmd[cmd.index('-c') + 1] and cmd[-1] == '{target}', e['manifest']['id']
    cat = pl.parse_catalog({'plugins': [{'manifest': GOOD}, {'manifest': dict(GOOD, cmd=[])}, 5, {}]}, INPUTS)
    assert len(cat) == 1 and cat[0]['example'] is False
    assert pl.parse_catalog([], INPUTS) == [] and pl.parse_catalog({'plugins': 3}, INPUTS) == []
    pl.write_manifest(cat[0]['manifest'], os.path.join(tmp, 'p3'))
    assert pl.load_state(os.path.join(tmp, 'p3')) == {}
    try:
        pl.write_manifest(cat[0]['manifest'], os.path.join(tmp, 'p3'))
        raise AssertionError('écrasement silencieux')
    except ValueError:
        pass

# fetch_catalog refuse sans réseau : http, hôtes inconnus, identifiants, redirection
for url in ('http://raw.githubusercontent.com/a/b/c.json', 'https://evil.example/c.json', 'ftp://github.com/x',
            'https://user@github.com/x.json', 'https://github.com.evil.example/x.json', 'file:///etc/passwd',
            'https://github.com:8443/x.json', ''):
    try:
        pl.fetch_catalog(url, INPUTS)
        raise AssertionError(f'URL acceptée : {url!r}')
    except ValueError:
        pass
h = pl._SameHosts()
try:
    h.redirect_request(None, None, 302, 'x', {}, 'https://evil.example/x')
    raise AssertionError('redirection acceptée')
except Exception as exc:
    assert 'Redirection refusée' in str(exc), exc

# revue sécurité : types hostiles, scripts .bat/.cmd, ids réservés, caractères invisibles, JSON trop imbriqué
for bad in (dict(input=[]), dict(input={}), dict(extra=[[]]), dict(extra=[{}]),  # TypeError (non hachable) avant
            dict(cmd=['run.bat', '{target}']), dict(cmd=['tool.CMD']), dict(cmd=['x/run.bat']), dict(cmd=['wscript']),
            dict(cmd=['node', 'x.js']), dict(cmd=['sub/cmd.exe']), dict(id='state'), dict(id='catalog'), dict(id='nul'),
            dict(id='com1'), dict(name='Holehe\u200b'), dict(name='\u202eeheloH')):
    assert errs(**bad), bad
assert pl.parse_catalog({'plugins': [{'manifest': dict(GOOD, input=[])}]}, INPUTS) == []
with tempfile.TemporaryDirectory() as tmp:
    for name, body in (('deep', '[' * 100000), ('state', '[' * 100000)):
        with open(os.path.join(tmp, name + '.json'), 'w') as f:
            f.write(body)
    assert pl.load_all(INPUTS, tmp)[0]['errors'] and pl.load_state(tmp) == {}
    with open(os.path.join(tmp, 'catalog.json'), 'w') as f:
        f.write('[' * 100000)
    assert pl.local_catalog(INPUTS, tmp) == []
    # id = nom d'un outil intégré (clé d'état et ligne de la page Outils) : refusé
    write(tmp, dict(GOOD, id='ngrok', name='Autre'))
    pl.approve(pl.load_file(os.path.join(tmp, 'ngrok.json'), INPUTS), tmp)
    assert pl.load_file(os.path.join(tmp, 'ngrok.json'), INPUTS, reserved={'ngrok'})['errors']
    assert pl.plugin_tools(INPUTS, {x['name'] for x in ol.TOOLS}, tmp) == []
    # nom identique à un outil intégré à la casse / aux espaces près : non chargé
    os.remove(os.path.join(tmp, 'ngrok.json'))
    write(tmp, dict(GOOD, id='faux', name='holehe '))
    pl.approve(pl.load_file(os.path.join(tmp, 'faux.json'), INPUTS), tmp)
    assert pl.plugin_tools(INPUTS, {'Holehe'}, tmp) == [] and pl.plugin_tools(INPUTS, (), tmp)
# un nom simple résolu en .cmd (PATHEXT) n'est jamais lancé pour un plugin
saved_resolve = ol.resolve_exe
ol.resolve_exe = lambda exe, cwd: r'C:\x\npx.cmd'
try:
    ol.build_command(dict(pl.to_tool(dict(GOOD, cmd=['npx', '{target}'], extra=[])), extra=[]), 'a@b.fr')
    raise AssertionError('.cmd accepté')
except ValueError as exc:
    assert 'npx.cmd' in str(exc)
finally:
    ol.resolve_exe = saved_resolve
# outils Instagram : désactivés tant que l'utilisateur ne les active pas
assert not pl.is_enabled({}, 'Toutatis') and pl.is_enabled({'Toutatis': {'enabled': True}}, 'Toutatis')
assert pl.is_enabled({}, 'twint') and pl.is_enabled({}, 'Holehe')
assert [t['name'] for t in ol.TOOLS if t.get('active')] == ['Photon', 'Nmap']  # confirmation avant chaque scan actif
active = {t['name'] for t in ol.TOOLS if t.get('active')}
assert not any(active & set(t['all']) for t in ol.TOOLS if t.get('all'))  # jamais lancés en série sans confirmation
# « Ajouter depuis GitHub » : manifeste git construit depuis le formulaire, validé
m = pl.manifest_from_repo('https://github.com/Exemple/Mon.Outil.git/', '', 'Email', 'email',
                          'python main.py --mail "{target}" -o {outdir}', INPUTS, 'Desc')
assert m['id'] == 'mon-outil' and m['folder'] == 'Mon.Outil' and m['name'] == 'Mon.Outil', m
assert m['cmd'] == ['python', 'main.py', '--mail', '{target}', '-o', '{outdir}'] and m['description'] == 'Desc'
assert m['install'] == {'git': 'https://github.com/Exemple/Mon.Outil'} and not pl.validate(m, INPUTS)
for bad in (('http://github.com/a/b', 'python x.py {target}'), ('https://evil.com/a/b', 'python x.py {target}'),
            ('https://github.com/a/b', 'python x.py'), ('https://github.com/a/b', 'python "x.py {target}'),
            ('https://github.com/a/..', 'python x.py {target}'), ('https://github.com/a/b', 'cmd /c {target}')):
    try:
        pl.manifest_from_repo(bad[0], 'X', 'Email', 'email', bad[1], INPUTS)
        raise AssertionError(f'accepté : {bad}')
    except ValueError:
        pass
print('test_plugins OK')
