import os
import tempfile
import time
import tkinter as tk
from tkinter import ttk

import graph
import store
import theme

# --- layout
ids = list(range(10))
edges = [(i, i + 1) for i in range(5)]
a, b = graph.layout(ids, edges, 800, 600), graph.layout(ids, edges, 800, 600)
assert a == b, 'layout non déterministe'
assert all(40 <= x <= 760 and 40 <= y <= 560 for x, y in a.values()), 'hors boîte'
assert graph.layout([], [], 800, 600) == {}
assert list(graph.layout([7], [], 800, 600)) == [7]
t0 = time.time()
big = graph.layout(range(300), [(i, (i * 7) % 300) for i in range(300)], 1000, 800)
assert time.time() - t0 < 2, f'trop lent : {time.time() - t0:.2f}s'
assert all(40 <= x <= 960 and 40 <= y <= 760 for x, y in big.values())


# --- fonctions pures (phase 14)
import json
import re
import sqlite3
import xml.etree.ElementTree as ET

E = [dict(id=1, kind='pseudo', value='alice', confidence='vérifié', source='saisie', note=''),
     dict(id=2, kind='email', value='a@x.fr', confidence='possible', source='Holehe, DNS', note='perso'),
     dict(id=3, kind='nom', value='Alice M', confidence='hypothèse', source='assistant IA', note=''),
     dict(id=4, kind='ip', value='1.2.3.4', confidence='vérifié', source='DNS', note=''),
     dict(id=5, kind='ip', value='5.6.7.8', confidence='vérifié', source='DNS', note='')]
L = [dict(id=1, src=1, dst=2, relation='utilise', confidence='possible', source='Holehe', origin='module',
          reason='', created='t'),
     dict(id=2, src=1, dst=3, relation='nommé', confidence='hypothèse', source='assistant IA', origin='IA',
          reason='', created='t'),
     dict(id=3, src=4, dst=5, relation='même AS', confidence='vérifié', source='DNS', origin='module',
          reason='', created='t')]
ents, lks = graph.filter_graph(E, L)
assert len(ents) == 5 and len(lks) == 3
ents, lks = graph.filter_graph(E, L, kinds=['ip'])
assert [e['id'] for e in ents] == [4, 5] and [ln['id'] for ln in lks] == [3]
ents, lks = graph.filter_graph(E, L, confidences=['vérifié', 'possible'])
assert 3 not in [e['id'] for e in ents] and [ln['id'] for ln in lks] == [1, 3]
ents, lks = graph.filter_graph(E, L, sources=['Holehe'])
assert [e['id'] for e in ents] == [2] and lks == []
assert [e['id'] for e in graph.filter_graph(E, L, text=' PERSO ')[0]] == [2]  # note, casse ignorée
assert [e['id'] for e in graph.filter_graph(E, L, text='alice')[0]] == [1, 3]
assert graph.filter_graph([], [], kinds=['x']) == ([], [])

assert graph.clusters([1, 2, 3, 4, 5], L) == [[1, 2, 3], [4, 5]]
assert graph.clusters([1, 2, 3, 4, 5], []) == [[1], [2], [3], [4], [5]]
assert graph.clusters([], L) == [] and graph.clusters([4, 5, 9], L) == [[4, 5], [9]]  # lien vers id inconnu ignoré

# export : aucune valeur ne sort de son contexte XML / DOT
EVIL = '"/><x onload="1">&amp;<!--\x01\n'
EE = [dict(E[0], value=EVIL), dict(E[1], kind='a"b', value='\\"; evil [shape=box] "')]
LL = [dict(L[0], relation='"] ; x -> y [label="', reason=EVIL, source='<s>')]
g = graph.export_graph(EE, LL, 'graphml')
root_xml = ET.fromstring(g)  # XML bien formé malgré < > & " et caractère de contrôle
ns = '{http://graphml.graphdrawing.org/xmlns}'
nodes = root_xml.findall(f'.//{ns}node')
assert len(nodes) == 2 and len(root_xml.findall(f'.//{ns}edge')) == 1
assert not root_xml.findall(f'.//{ns}x') and '\x01' not in g
vals = [d.text for d in nodes[0].findall(f'{ns}data') if d.get('key') == 'value']
assert vals == [EVIL.replace('\x01', '')], vals
d = graph.export_graph(EE, LL, 'dot')
assert d.startswith('digraph') and d.count('{') == 1 and d.count('}') == 1
for line in d.splitlines()[1:-1]:  # chaque guillemet intérieur est échappé : nb de " non échappés = 4 (label) / 2
    assert len(re.findall(r'(?<!\\)"', line)) == 2, line
assert 'evil [shape=box]' in d and '\\"; evil' in d and '(hypothèse)' not in d
assert '(hypothèse)' in graph.export_graph(E, L, 'dot') and 'dotted' in graph.export_graph(E, L, 'dot')
j = json.loads(graph.export_graph(E, L, 'json'))
assert [e['confidence'] for e in j['entities']][2] == 'hypothèse' and len(j['links']) == 3
assert len(json.loads(graph.export_graph(E[:1], L, 'json'))['links']) == 0  # lien orphelin écarté
try:
    graph.export_graph(E, L, 'svg')
    raise AssertionError('format inconnu accepté')
except ValueError:
    pass

c = graph.compare_graphs(E[:3], [dict(id=9, kind='pseudo', value=' ALICE ', confidence='possible'),
                                 dict(id=8, kind='email', value='autre@x.fr', confidence='possible'),
                                 dict(id=7, kind='nom', value='alice m', confidence='hypothèse')])
assert c == {'communs': [('nom', 'Alice M'), ('pseudo', 'alice')], 'seulement_a': [('email', 'a@x.fr')],
             'seulement_b': [('email', 'autre@x.fr')]}, c
assert graph.compare_graphs([], []) == {'communs': [], 'seulement_a': [], 'seulement_b': []}

# --- store phase 14 : migration depuis une base v2 réelle, historique, import d'un ancien export
with tempfile.TemporaryDirectory() as d0:
    p2 = os.path.join(d0, 'v2.db')
    raw = sqlite3.connect(p2)
    raw.executescript(';'.join(store.MIGRATIONS[:2]))
    raw.execute("INSERT INTO investigations (id, name, target, created, updated) VALUES ('i','n','t','c','c')")
    raw.execute("INSERT INTO entities (id, inv_id, kind, value, created) VALUES (1,'i','pseudo','a','c'),(2,'i','nom','b','c')")
    raw.execute("INSERT INTO links (inv_id, src, dst, relation, confidence, source, created) "
                "VALUES ('i',1,2,'ancienne','hypothèse','Sherlock','c')")
    raw.execute('PRAGMA user_version = 2')
    raw.commit()
    raw.close()
    assert len(store.MIGRATIONS) >= 3
    s2 = store.Store(p2)
    con = store.connect(p2)
    cols = {r[1] for r in con.execute('PRAGMA table_info(links)')}
    assert {'reason', 'origin'} <= cols
    assert con.execute('PRAGMA user_version').fetchone()[0] == len(store.MIGRATIONS)
    assert con.execute('SELECT COUNT(*) FROM link_history').fetchone()[0] == 0
    con.close()
    old = s2.links('i')
    assert len(old) == 1 and old[0]['relation'] == 'ancienne' and old[0]['confidence'] == 'hypothèse'
    assert old[0]['reason'] == '' and old[0]['origin'] == '' and old[0]['source'] == 'Sherlock'
    assert len(s2.entities('i')) == 2

    # appelants existants (sans reason / origin) toujours valables
    lid = s2.link('i', 2, 1, 'inverse', 'possible', 'x')
    assert lid and s2.link('i', 2, 1, 'inverse') is None  # doublon : ignoré, pas d'historique en double
    h = s2.link_history(lid)
    assert [r['action'] for r in h] == ['créé']
    lid2 = s2.link('i', 1, 2, 'nouvelle', 'hypothèse', 'assistant IA', 'parce que', 'IA')
    assert [x for x in s2.links('i') if x['id'] == lid2][0]['reason'] == 'parce que'
    try:
        s2.link('i', 1, 2, 'z', origin='alien')
        raise AssertionError('origine inconnue acceptée')
    except ValueError:
        pass
    s2.update_link(lid2, confidence='possible', reason='validé')
    s2.update_link(lid2, confidence='possible')  # inchangé : rien de journalisé
    h = s2.link_history(lid2)
    assert [r['action'] for r in h] == ['créé', 'confidence', 'reason']
    assert h[1]['detail'] == 'hypothèse -> possible' and 'parce que -> validé' == h[2]['detail']
    for bad in ({'source': 'x'}, {'confidence': 'certain'}):
        try:
            s2.update_link(lid2, **bad)
            raise AssertionError('champ invalide accepté')
        except ValueError:
            pass
    try:
        s2.update_link(99999, reason='x')
        raise AssertionError('lien inconnu accepté')
    except KeyError:
        pass
    # export -> import : nouveaux champs conservés
    back = s2.import_(s2.export('i'))
    nb = {x['relation']: x for x in s2.links(back)}
    assert nb['nouvelle']['origin'] == 'IA' and nb['nouvelle']['reason'] == 'validé'
    assert s2.link_history(nb['nouvelle']['id'])[0]['action'] == 'créé'
    # ancien export (sans reason / origin) : importable, origine 'import'
    data = s2.export('i')
    for x in data['links']:
        x.pop('reason'), x.pop('origin')
    data['version'] = 2
    back2 = s2.import_(data)
    assert {x['origin'] for x in s2.links(back2)} == {'import'} and {x['reason'] for x in s2.links(back2)} == {''}
    # import hostile : types inattendus -> texte borné ; structure cassée -> ValueError, rien d'écrit
    n_inv = len(s2.search(''))
    hostile = {'format': 'noctule-investigation', 'investigation': {'id': ['x'], 'name': 'h', 'target': 't'},
               'entities': [{'id': 1, 'kind': 'pseudo', 'value': 42}, {'id': '2', 'kind': 'nom', 'value': 'b' * 10**6},
                            {'kind': 'nom', 'value': 'sans id'}],
               'links': [{'src': 1, 'dst': '2', 'relation': {'a': 1}, 'reason': ['r'], 'confidence': 'certain',
                          'origin': 'pirate'},
                         {'src': None, 'dst': 1, 'relation': 'vers sans id'},
                         {'src': 1, 'dst': 999, 'relation': 'hors fichier'}]}
    hi = s2.import_(hostile)
    he = {e['kind']: e for e in s2.entities(hi)}
    assert he['pseudo']['value'] == '42' and len(he['nom']['value']) <= 10000
    hl = s2.links(hi)
    assert len(hl) == 1 and hl[0]['relation'] == "{'a': 1}" and hl[0]['confidence'] == 'hypothèse'
    assert hl[0]['origin'] == 'import' and hl[0]['reason'] == "['r']"
    for broken in ([], {'format': 'noctule-investigation', 'investigation': []},
                   {'format': 'noctule-investigation', 'investigation': {}, 'entities': [[1]]},
                   {'format': 'noctule-investigation', 'investigation': {}, 'links': [5]}):
        try:
            s2.import_(broken)
            raise AssertionError(f'import accepté : {broken}')
        except ValueError:
            pass
    # nom / cible vides ou événement sans date : refusés ; cadre absent : « Import du … »
    for bad in ({'investigation': {}}, {'investigation': {'name': ' ', 'target': 't'}},
                {'investigation': {'name': 'n', 'target': 't'}, 'events': [{'kind': 'x'}]}):
        try:
            s2.import_(dict(bad, format='noctule-investigation'))
            raise AssertionError(f'import accepté : {bad}')
        except ValueError:
            pass
    assert len(s2.search('')) == n_inv + 1  # les imports refusés n'ont rien laissé
    ok_inv = s2.get(s2.import_({'format': 'noctule-investigation', 'investigation': {'name': 'n', 'target': 't'}}))
    assert ok_inv['scope'].startswith('Import du ')
    # recherche : % et _ littéraux ; domaines / emails comparés sans tenir compte de la casse
    wc = s2.create('wc-100%', 'Exemple.com')
    s2.create('wc-1000', 'x')
    assert [r['id'] for r in s2.search('wc-100%')] == [wc] and [r['id'] for r in s2.search('wc_100')] == []
    assert s2.by_target('exemple.com')['id'] == wc
    ce = s2.add_entity(wc, 'domaine', 'Exemple.com')
    assert s2.add_entity(wc, 'domaine', 'EXEMPLE.COM') == ce and s2.add_entity(wc, 'nom', 'Jean') != \
        s2.add_entity(wc, 'nom', 'jean')
    # suppression du lien : l'historique part avec (cascade)
    s2.delete_link(lid2)
    assert s2.link_history(lid2) == []
    # findings de module : origine 'module'
    s2.add_findings('i', 'domaine', 'x.fr', [{'kind': 'ip', 'value': '9.9.9.9', 'relation': 'résout vers',
                                              'confidence': 'vérifié', 'source': 'DNS', 'detail': 'A'}])
    fl = [x for x in s2.links('i') if x['relation'] == 'résout vers'][0]
    assert fl['origin'] == 'module' and fl['reason'] == 'A'
    # suggestions : IA -> 'IA' / hypothèse ; corrélation -> 'corrélation'
    import analysis
    analysis.apply(s2, 'i', [
        analysis._lnk('pseudo', 'a', 'nom', 'zz', 'ia-rel', 'hypothèse', 'justif IA', 'assistant IA'),
        analysis._lnk('pseudo', 'a', 'pseudo', 'a2', 'corr-rel', 'possible', 'même pseudo')])
    am = {x['relation']: x for x in s2.links('i')}
    assert am['ia-rel']['origin'] == 'IA' and am['ia-rel']['confidence'] == 'hypothèse'
    assert am['ia-rel']['reason'] == 'justif IA' and am['corr-rel']['origin'] == 'corrélation'
print('OK - graphe pur et store')

# --- GUI
class FakeApp:
    def __init__(self, root, db, inv):
        self.db, self.active, self.fonts, self.L, self.log = db, inv, root.fonts, None, None
        self.shown, self.notes = [], []

    def notify(self, text, level='info'):
        self.notes.append(text)

    def set_active(self, i):
        pass

    def show(self, name):
        self.shown.append(name)

    def ui(self, fn, *a):
        fn(*a)

    def secrets(self):
        return []


class Ev:
    def __init__(self, x, y, delta=0, num=0, state=0):
        self.x, self.y, self.delta, self.num, self.state = x, y, delta, num, state


root = tk.Tk()
root.withdraw()
theme.apply(root)
root.geometry('1100x700')
with tempfile.TemporaryDirectory() as d:
    db = store.Store(os.path.join(d, 't.db'))
    inv = db.create('test', 'cible-x')
    e1 = db.add_entity(inv, 'cible', 'cible-x', 'vérifié', 'saisie')
    e2 = db.add_entity(inv, 'pseudo', 'alice', 'possible')
    e3 = db.add_entity(inv, 'nom', 'Alice Martin', 'hypothèse')
    db.link(inv, e1, e2, 'utilise', 'possible')
    db.link(inv, e1, e3, 'nommé', 'hypothèse')
    db.add_results(inv, 'sherlock', ['https://exemple.org/alice'])
    app = FakeApp(root, db, inv)
    page = graph.GraphPage(root, app)
    page.pack(fill='both', expand=True)
    page.refresh()
    root.update()
    assert set(page.node_r) == {e1, e2, e3}
    assert page.add_profiles() == 1 and app.notes[-1] == '1 profil(s) ajouté(s)'
    assert page.add_profiles() == 0 and app.notes[-1] == 'Aucun profil à ajouter'  # 2e clic : rien de créé
    assert sum(1 for ev in db.events(inv) if ev['kind'] == 'graphe') == 1
    prof = [e for e in db.entities(inv) if e['kind'] == 'profil']
    assert prof and prof[0]['confidence'] == 'possible'
    assert len(page.node_r) == 4
    db.add_results(inv, 'holehe', ['https://twitter.com'])  # site seul : « inscrit sur », pas un profil
    assert page.add_profiles() == 1
    site = [e for e in db.entities(inv) if e['value'] == 'twitter.com']
    assert site and site[0]['kind'] == 'domaine', [dict(e) for e in db.entities(inv)]
    assert any(l['relation'] == 'inscrit sur' for l in db.links(inv))
    page.fc['hypothèse'].set(False)
    page.redraw()
    assert e3 not in page.node_r and e1 in page.node_r, 'filtre hypothèse inactif'
    assert all(page.lnks[ln]['dst'] != e3 for ln in page.edge_items), 'lien hypothèse affiché'
    page.fc['hypothèse'].set(True)
    page.redraw()
    z, p = page.zoom, dict(page.pos)
    page._wheel(Ev(300, 300, delta=120))
    assert page.zoom > z and page.pos != p
    page._press(Ev(*map(int, (page.canvas.canvasx(0) * 0 + page.pos[e2][0] - page.canvas.canvasx(0),
                             page.pos[e2][1] - page.canvas.canvasy(0)))))
    assert page.sel == e2
    page.fit()
    page.relayout()
    # bouton Corrélations : onglet Suggestions de l'assistant, calcul local
    class _Asst2:
        nb = type('NB', (), {'select': lambda s, t: calls.append(('tab', t))})()
        t_sug = 'sug'
        def correlations(self): calls.append('corr')
    calls, app.pages = [], {'assistant': _Asst2()}
    app.show = lambda n: calls.append(('show', n))
    page.correlations()
    assert calls == [('show', 'assistant'), ('tab', 'sug'), 'corr'], calls
    # état vide : bouton « Ajouter les profils trouvés » visible ; sans profil, le message le dit
    inv2 = db.create('vide', 'vide.fr')
    app.active = inv2
    page.refresh()
    root.update()
    assert any(page.canvas.type(i) == 'window' for i in page.canvas.find_all()), 'bouton absent de l etat vide'
    assert page.add_profiles() == 0 and app.notes[-1] == 'Aucun profil à ajouter'
    app.active = inv
    page.refresh()
    # bouton Suggestions IA : délègue à l'onglet Suggestions de l'assistant
    class _Asst:
        nb = type('NB', (), {'select': lambda s, t: calls.append(('tab', t))})()
        t_sug = 'sug'
        def ai_suggest(self): calls.append('ai')
    calls, app.pages = [], {'assistant': _Asst()}
    app.show = lambda n: calls.append(('show', n))
    page.ai_suggest()
    assert calls == [('show', 'assistant'), ('tab', 'sug'), 'ai'], calls
    # --- phase 14 : filtres, clusters, panneau lien, validation IA, export, comparaison
    from tkinter import filedialog, messagebox
    asked = []
    messagebox.askyesno = lambda *a, **k: asked.append(a) or answer[0]
    messagebox.showinfo = lambda *a, **k: None
    answer = [True]
    dialogs = []
    theme.text_dialog = lambda root_, title, intro, text, ok='Envoyer', cancel='Annuler': dialogs.append(
        (title, text, ok)) or False
    page.fc['hypothèse'].set(True)
    page.q.set('')
    page.type_var.set('Tous')
    page.redraw()
    # liens créés à la main
    page._create_link(e2, e3, 'connaît', 'possible', 'vu ensemble')
    mk = [ln for ln in db.links(inv) if ln['relation'] == 'connaît'][0]
    assert mk['origin'] == 'manuel' and mk['reason'] == 'vu ensemble' and mk['source'] == 'manuel'
    # le dialogue crée avec justification (boutons et champs réels)
    page._link_dialog(e3, e1)
    top = [w for w in page.winfo_children() if isinstance(w, tk.Toplevel)][-1]
    entries = [w for w in top.winfo_children() if type(w) is ttk.Entry]
    entries[0].insert(0, 'alias de')
    entries[1].insert(0, 'même photo')
    [w for w in top.winfo_children() if isinstance(w, ttk.Button)][0].invoke()
    dl = [ln for ln in db.links(inv) if ln['relation'] == 'alias de'][0]
    assert dl['reason'] == 'même photo' and dl['origin'] == 'manuel' and dl['confidence'] == 'hypothèse'
    assert not top.winfo_exists()
    # lien IA en hypothèse : libellé, dessin en pointillés, validation après confirmation
    db.add_entity(inv, 'pseudo', 'bob', 'hypothèse', 'assistant IA')
    bob = [e for e in db.entities(inv) if e['value'] == 'bob'][0]['id']
    lid = db.link(inv, e1, bob, 'proche de', 'hypothèse', 'assistant IA', "l'IA pense que", 'IA')
    page.refresh()
    line, txt, _, _ = page.edge_items[lid]
    assert page.canvas.itemcget(txt, 'text') == 'proche de (hypothèse)'
    assert str(page.canvas.itemcget(line, 'dash')).replace(',', ' ').split() == ['2', '4']
    page._select(e1)
    row = [k for k, ln in enumerate(page.link_rows) if ln['id'] == lid][0]
    page.lb.selection_clear(0, 'end')
    page.lb.selection_set(row)
    page._pick_link()
    assert page.sel_link == lid and 'IA' in page.l_meta.get() and "l'IA pense que" in page.l_reason.get('1.0', 'end')
    assert 'créé' in page.l_hist.get('1.0', 'end') and page.l_rel.get().endswith('(hypothèse)')
    assert not page.btn_valid.instate(['disabled'])
    answer[0] = False
    page._validate_link()
    assert asked and db.links(inv)[[x['id'] for x in db.links(inv)].index(lid)]['confidence'] == 'hypothèse'
    answer[0] = True
    page._validate_link()
    cur = {x['id']: x for x in db.links(inv)}[lid]
    assert cur['confidence'] == 'possible', 'jamais vérifié directement'
    assert [h['action'] for h in db.link_history(lid)] == ['créé', 'confidence']
    assert page.btn_valid.instate(['disabled'])  # plus une hypothèse
    # modification confiance / justification, journalisée
    page.l_conf.set('vérifié')
    page.l_reason.delete('1.0', 'end')
    page.l_reason.insert('1.0', 'confirmé hors ligne')
    page._save_link()
    cur = {x['id']: x for x in db.links(inv)}[lid]
    assert cur['confidence'] == 'vérifié' and cur['reason'] == 'confirmé hors ligne'
    assert [h['action'] for h in db.link_history(lid)] == ['créé', 'confidence', 'confidence', 'reason']
    # un lien manuel en hypothèse n'offre pas « Valider » (seules les relations IA)
    page.sel_link = dl['id']
    page._fill_link()
    assert page.btn_valid.instate(['disabled'])
    # filtres : type, texte
    page.type_var.set('pseudo')
    page.redraw()
    assert set(page.node_r) == {e['id'] for e in db.entities(inv) if e['kind'] == 'pseudo'}
    page.type_var.set('Tous')
    page.q.set('alice martin')
    assert set(page.node_r) == {e3}
    page.q.set('')
    # clusters : deux composantes (le lien e1-bob, e1-e2-e3 ... plus une entité isolée)
    iso = db.add_entity(inv, 'domaine', 'isole.fr', 'possible')
    page.refresh()
    page.toggle_clusters()
    assert page.clustered and page.cl_info.get() == '2 cluster(s)', page.cl_info.get()
    big = graph.clusters(list(page.node_r), list(page.lnks.values()))
    assert len(big) == 2 and [iso] in big
    assert len({page.cl_color[i] for i in page.node_r}) == 2
    assert all(i in page.pos for i in page.node_r)
    page.toggle_clusters()
    assert not page.clustered and page.cl_info.get() == ''
    # export : format selon l'extension, contenu = graphe affiché
    outp = os.path.join(d, 'g.graphml')
    filedialog.asksaveasfilename = lambda **k: outp
    page.export()
    ET.parse(outp)
    assert 'isole.fr' in open(outp, encoding='utf-8').read()
    page.fc['hypothèse'].set(False)
    outp = os.path.join(d, 'g.dot')
    page.export()
    txt_dot = open(outp, encoding='utf-8').read()
    assert 'Alice Martin' not in txt_dot and 'isole.fr' in txt_dot and txt_dot.startswith('digraph')
    page.fc['hypothèse'].set(True)
    filedialog.asksaveasfilename = lambda **k: ''
    page.export()  # annulé : rien d'écrit, pas d'erreur
    errs = []
    messagebox.showerror = lambda *a, **k: errs.append(a)
    filedialog.asksaveasfilename = lambda **k: d  # un dossier : écriture impossible -> message, pas d'exception
    page.export()
    assert errs and errs[-1][0] == 'Exporter'
    # comparaison avec une autre investigation
    inv2 = db.create('autre', 'cible-y')
    db.add_entity(inv2, 'pseudo', 'ALICE', 'possible')
    db.add_entity(inv2, 'pseudo', 'zoe', 'possible')
    page._pick_investigation = lambda: inv2
    page.compare()
    title, body, ok = dialogs[-1]
    assert title == 'Comparaison de graphes' and ok is None
    assert '[pseudo] alice' in body and '[pseudo] zoe' in body and 'Entités communes (1)' in body
    # --- liens éditables : relation, sens, extrémités ; doublons, boucles et vide refusés avec message
    lnk = lambda i: {x['id']: x for x in db.links(inv)}[i]  # noqa: E731
    page.refresh()
    page.sel_link = lid
    page._fill_link()
    assert not page.l_rel_e.instate(['disabled']) and page.l_relation.get() == 'proche de'
    page.l_relation.set('ami de')
    page._save_link()
    assert lnk(lid)['relation'] == 'ami de' and db.link_history(lid)[-1]['detail'] == 'proche de -> ami de'
    page._swap_link()
    assert (lnk(lid)['src'], lnk(lid)['dst']) == (bob, e1)
    assert [h['detail'] for h in db.link_history(lid)][-2:] == ['cible-x -> bob', 'bob -> cible-x']
    errs.clear()
    page._edit_link(dst=bob)  # boucle
    assert errs and lnk(lid)['dst'] == e1
    errs.clear()
    page.l_relation.set('')
    page._save_link()
    assert errs and errs[-1][1] == 'Relation vide.' and lnk(lid)['relation'] == 'ami de'
    other = db.link(inv, bob, e1, 'x')
    page.refresh()
    page.sel_link = other
    errs.clear()
    page._edit_link(relation='ami de')  # doublon de lid
    assert errs and errs[-1][1] == 'Ce lien existe déjà' and lnk(other)['relation'] == 'x'
    foreign = db.add_entity(inv2, 'pseudo', 'ailleurs')
    try:
        db.update_link(lid, src=foreign)
        raise AssertionError('entité d\'une autre investigation acceptée')
    except ValueError:
        pass
    page.sel_link = lid
    page._fill_link()
    page._reattach()
    top = [w for w in page.winfo_children() if isinstance(w, tk.Toplevel)][-1]
    [w for w in top.winfo_children() if isinstance(w, ttk.Combobox)][1].set(page._ent_label(e2))
    [w for w in top.winfo_children() if isinstance(w, ttk.Button)][0].invoke()
    assert (lnk(lid)['src'], lnk(lid)['dst']) == (bob, e2) and not top.winfo_exists()
    # deux entités aux libellés tronqués identiques : le lien va vers celle qui est choisie (par position)
    long1, long2 = db.add_entity(inv, 'pseudo', 'z' * 60 + '1'), db.add_entity(inv, 'pseudo', 'z' * 60 + '2')
    page.refresh()
    page.sel_link = lid
    page._fill_link()
    page._reattach()
    top = [w for w in page.winfo_children() if isinstance(w, tk.Toplevel)][-1]
    cbs = [w for w in top.winfo_children() if isinstance(w, ttk.Combobox)]
    cbs[1].current(list(cbs[1]['values']).index(page._ent_label(long1)) + 1)  # le 2e « zzz… » (même libellé)
    [w for w in top.winfo_children() if isinstance(w, ttk.Button)][0].invoke()
    assert lnk(lid)['dst'] == long2
    # suppression d'un lien : confirmation demandée (refus = le lien reste)
    tmp_l = db.link(inv, long1, long2, 'tmp')
    page.refresh()
    page._select(long1)
    page.lb.selection_clear(0, 'end')
    page.lb.selection_set([k for k, ln in enumerate(page.link_rows) if ln['id'] == tmp_l][0])
    answer[0] = False
    page._del_link()
    assert any(ln['id'] == tmp_l for ln in db.links(inv))
    answer[0] = True
    page._del_link()
    assert not any(ln['id'] == tmp_l for ln in db.links(inv))
    # fusion : liens déplacés (doublon retiré), sources, notes, meilleure confiance, journal
    dup = db.add_entity(inv, 'pseudo', 'Alice', 'vérifié', 'manuel', 'note dup')
    db.link(inv, dup, e3, 'nommé')
    db.link(inv, e1, dup, 'utilise')  # doublon de e1 -> e2 « utilise » après fusion
    page.refresh()
    page._select(e2)
    page._merge()
    top = [w for w in page.winfo_children() if isinstance(w, tk.Toplevel)][-1]
    lbx = [w for w in top.winfo_children() if isinstance(w, tk.Listbox)][0]
    lbx.selection_set(lbx.get(0, 'end').index('pseudo : Alice'))
    [w for w in top.winfo_children() if isinstance(w, ttk.Button)][0].invoke()
    ents = {e['id']: e for e in db.entities(inv)}
    assert dup not in ents and ents[e2]['confidence'] == 'vérifié' and 'manuel' in ents[e2]['source']
    assert 'note dup' in ents[e2]['note'] and dup not in page.pos
    assert any((x['src'], x['dst'], x['relation']) == (e2, e3, 'nommé') for x in db.links(inv))
    assert sum((x['src'], x['dst'], x['relation']) == (e1, e2, 'utilise') for x in db.links(inv)) == 1
    assert any(ev['tool'] == 'fusion' for ev in db.events(inv))
    try:
        db.merge_entities(e1, foreign)
        raise AssertionError('fusion entre investigations acceptée')
    except ValueError:
        pass
    # réorganisation IA : revue, seules les propositions choisies sont appliquées après confirmation
    rel_id = {x['relation']: x['id'] for x in db.links(inv)}
    props_ = [{'type': 'relation', 'link': rel_id['connaît'], 'relation': 'connaît bien', 'label': 'l', 'reason': 'r'},
              {'type': 'delete', 'link': rel_id['alias de'], 'label': 'l', 'reason': 'r'},
              {'type': 'contradiction', 'label': 'x', 'reason': 'r'},
              {'type': 'merge', 'keep': e1, 'drop': iso, 'label': 'l', 'reason': 'r'}]
    app.pages = {'assistant': type('A', (), {'ai_reorg': lambda s, status, done: done(inv, props_)})()}
    page.ai_reorg()
    assert set(page.reorg_tree.selection()) == {'0', '1', '3'}  # contradiction non cochée
    page.reorg_tree.selection_remove('3')
    answer[0] = False
    page.reorg_apply()
    assert 'connaît' in {x['relation'] for x in db.links(inv)}  # refusé : rien n'a changé
    answer[0] = True
    page.reorg_apply()
    rels = {x['relation'] for x in db.links(inv)}
    assert 'connaît bien' in rels and 'alias de' not in rels and iso in {e['id'] for e in db.entities(inv)}
    assert page.ai_status.cget('text') == '2 changement(s) appliqué(s)', page.ai_status.cget('text')
    page.app.active = None
    page.refresh()
    root.update()
    page.destroy()
root.destroy()
print('OK - graphe')
