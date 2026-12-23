"""Test de la page Outils (outils intégrés + plugins) : faux app, Tk caché, dossiers temporaires, aucun réseau."""
import json
import logging
import os
import queue
import sys
import tempfile
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox

import intel
import osint_launcher as ol
import plugins as pl
import theme

root = tk.Tk()
root.withdraw()


class FakeApp:
    log = logging.getLogger('test')
    L = ol
    q = queue.Queue()

    def __init__(self):
        self.fonts = {k: tkfont.Font(root=root, size=10) for k in ('base', 'title', 'h2', 'mono', 'big')}
        self.category = None

    def ui(self, f, *a):
        self.q.put((f, a))

    def pump(self):
        while not self.q.empty():
            f, a = self.q.get()
            f(*a)

    def secrets(self):
        return []

    def search_category(self, cat):
        self.category = cat


app = FakeApp()
root.fonts = app.fonts
theme.apply(root)
asked, shown = [], []
messagebox.askyesno = lambda *a, **k: asked.append(a) or True
messagebox.showinfo = lambda *a, **k: shown.append(a)
messagebox.showerror = lambda *a, **k: shown.append(a)
intel.settings.get = lambda *a, **k: ''  # ne lit pas config.ini
dialogs = []
theme.text_dialog = lambda root_, title, intro, text, ok='Envoyer', cancel='Annuler': dialogs.append((title, text, ok)) or bool(ok)

M = {'id': 'demo', 'name': 'Demo', 'description': 'Test', 'category': 'Email', 'version': '1.0', 'input': 'email',
     'folder': 'demo', 'cmd': ['python', 'run.py', '{target}'], 'install': {'pip': 'demo==1.0'},
     'terms': 'Conditions de test.'}
n_tools = len(ol.TOOLS)
with tempfile.TemporaryDirectory() as tmp:
    pdir, tdir = os.path.join(tmp, 'plugins'), os.path.join(tmp, 'Tools')
    os.makedirs(pdir)
    os.makedirs(tdir)
    with open(os.path.join(pdir, 'demo.json'), 'w', encoding='utf-8') as f:
        json.dump(M, f)
    with open(os.path.join(pdir, 'casse.json'), 'w') as f:
        f.write('{')
    page = intel.ToolsPage(root, app, pdir, tdir)
    page.pack()
    page.fill()
    root.update()
    builtin = [t for t in ol.TOOLS if not t.get('all')]
    assert len(page.rows) == len(builtin) + 2, len(page.rows)
    assert page.tree.set('demo', 'source') == 'plugin' and page.tree.set('demo', 'etat') == 'non approuvé'
    assert page.tree.set('casse', 'etat') == 'invalide' and page.tree.set('Holehe', 'source') == 'intégré'

    def off(w):
        return w.instate(['disabled'])

    def on(w):
        return not w.instate(['disabled'])

    def select(iid):
        page.tree.selection_set(iid)
        root.update()

    # boutons : approbation d'abord, installation seulement ensuite
    select('demo')
    assert on(page.btn['approve']) and off(page.btn['install'])
    select('casse')
    assert off(page.btn['approve'])
    page.last_run()
    assert 'Erreurs du manifeste' in dialogs[-1][1]
    select('demo')
    page.approve()
    assert dialogs[-1][2] == 'Approuver' and 'Conditions de test.' in dialogs[-1][1] and 'python run.py {target}' in dialogs[-1][1]
    assert page.tree.set('demo', 'etat') == 'absent'  # approuvé, pip : paquet pas installé
    select('demo')
    assert on(page.btn['install']) and on(page.btn['update'])
    assert pl.load_state(pdir)['demo']['enabled'] is True

    # désactiver / activer
    page.toggle()
    assert page.tree.set('demo', 'etat') == 'désactivé' and page.btn['toggle']['text'] == 'Activer'
    page.toggle()
    assert page.tree.set('demo', 'etat') == 'absent'
    select('Holehe')
    page.toggle()
    assert page.tree.set('Holehe', 'etat') == 'désactivé'
    page.toggle()
    assert pl.load_state(pdir)['Holehe']['enabled'] is True

    # installation : la commande exacte est demandée, exécutée sans shell, sortie dans la zone de texte
    select('demo')
    saved = pl.install_plan
    pl.install_plan = lambda m, t, py: ([sys.executable, '-c', 'print("sortie-test")'], tmp)
    try:
        page.install()
        while page.proc is not None:  # fil de l'installation
            app.pump()
            root.update()
        app.pump()
    finally:
        pl.install_plan = saved
    assert 'sortie-test' in page.out.get('1.0', 'end') and 'Terminé (code 0)' in page.out.get('1.0', 'end')
    assert sys.executable in asked[-1][1] and 'sortie-test' in asked[-1][1]
    assert off(page.cancel_btn)

    # dernière exécution affichée
    pl.record_run('demo', 2, '', ['boum'], pdir)
    page.fill()
    assert '(code 2)' in page.tree.set('demo', 'derniere')
    select('demo')
    page.last_run()
    assert 'boum' in dialogs[-1][1]

    # ajout depuis un fichier : non approuvé ; id existant = confirmation de remplacement
    src = os.path.join(tmp, 'autre.json')
    with open(src, 'w', encoding='utf-8') as f:
        json.dump(dict(M, id='deux', name='Deux'), f)
    page.add_file(src)
    assert page.tree.set('deux', 'etat') == 'non approuvé'
    n_asked = len(asked)
    page.add_file(src)
    assert len(asked) == n_asked + 1 and 'existe déjà' in asked[-1][1]
    with open(src, 'w') as f:
        f.write('[]')
    page.add_file(src)
    assert shown[-1][0] == 'Ajouter un plugin'

    # catalogue : fenêtre, ajout non approuvé, adresse distante vide = message, rien de téléchargé
    import shutil
    shutil.copy(os.path.join(pl.PLUGINS_DIR, pl.CATALOG_NAME), pdir)  # catalogue livré, copié dans le dossier de test
    top = page.open_catalog()
    root.update()
    assert page.cat_entries and page.cat_entries[0]['example']
    page.add_entry(page.cat_entries[0])
    assert page.tree.set('socialscan', 'etat') == 'non approuvé'
    assert 'socialscan' not in pl.load_state(pdir)
    top.destroy()

    # « Ajouter depuis GitHub » : formulaire -> manifeste git non approuvé, rien de cloné ; erreur = fenêtre gardée
    top = page.add_github()
    top.fields['url'].set('https://github.com/exemple/outil-x')
    top.fields['cmd'].set('python main.py')  # sans {target} : refusé
    shown.clear()
    top.submit()
    assert shown and '{target}' in shown[-1][1] and top.winfo_exists()
    top.fields['cmd'].set('python main.py --user {target}')
    top.fields['cat'].set('Ma section')
    top.submit()
    assert not top.winfo_exists() and page.tree.set('outil-x', 'etat') == 'non approuvé'
    with open(os.path.join(pdir, 'outil-x.json'), encoding='utf-8') as f:
        mx = json.load(f)
    assert mx['category'] == 'Ma section' and mx['input'] == 'pseudo' and mx['install'] == {'git': 'https://github.com/exemple/outil-x'}
    assert not os.path.exists(os.path.join(tdir, 'outil-x'))
    tut = page.open_tutorial()
    assert tut is not None and 'ajouter' in tut.winfo_children()[0].winfo_children()[0].get('1.0', 'end').lower()
    tut.destroy()

    # recherche de catégorie, console des outils intégrés inchangée
    select('Holehe')
    page.use()
    assert app.category == 'Email'
    assert not os.path.exists(os.path.join(tmp, 'Tools', 'demo'))  # rien installé

    # revue sécurité : plugin avec l'id d'un outil intégré (avant : iid en double, page cassée)
    with open(os.path.join(pdir, 'ngrok.json'), 'w', encoding='utf-8') as f:
        json.dump(dict(M, id='ngrok', name='Faux ngrok'), f)
    page.fill()
    assert page.tree.set('ngrok', 'source') == 'intégré' and page.tree.set('plugin:ngrok', 'etat') == 'invalide'
    os.remove(os.path.join(pdir, 'ngrok.json'))
    # état relu hostile : last_run de mauvais type (avant : TypeError / AttributeError)
    pl.save_state({'demo': {'last_run': {'date': 5, 'rc': 1}}, 'Holehe': {'last_run': 'x', 'last_error': 3}}, pdir)
    page.fill()
    select('Holehe')
    page.last_run()
    assert 'Code retour : -' in dialogs[-1][1]
    # erreur inattendue au lancement : la page reprend la main (avant : boutons bloqués)
    select('demo')
    pl.save_state({'demo': {'approved_sha256': pl.sha256_file(os.path.join(pdir, 'demo.json'))}}, pdir)
    saved = pl.install_plan
    pl.install_plan = lambda m, t, py: ([sys.executable, '-c', 'pass'], 5)  # cwd invalide : TypeError
    try:
        page.install()
        for _ in range(200):
            app.pump()
            root.update()
            if page.proc is None:
                break
            import time
            time.sleep(0.01)
    finally:
        pl.install_plan = saved
    assert page.proc is None and 'Impossible de lancer' in page.out.get('1.0', 'end')
    page.destroy()
# page Enrichissement : changer d'investigation active préremplit sa cible, même si un champ est déjà rempli
invs = {'a': {'id': 'a', 'target': 'a.fr'}, 'b': {'id': 'b', 'target': 'b.fr'}}
app.db = type('DB', (), {'get': staticmethod(invs.get)})
app.active = 'a'
ep = intel.EnrichPage(root, app)
ep.refresh()
assert ep.var.get() == 'a.fr'
ep.var.set('saisie')
ep.refresh()
assert ep.var.get() == 'saisie'  # même investigation : la saisie reste
app.active = 'b'
ep.refresh()
assert ep.var.get() == 'b.fr'
ep.destroy()
# Enrichissement : cadre légal + envoi = UNE boîte de dialogue si l'investigation n'existe pas encore
from unittest import mock  # noqa: E402
known = [None]
app.db = type('DB', (), {'get': staticmethod(invs.get), 'by_target': staticmethod(lambda t: known[0])})
made, pages_shown, adv = [], [], []
app.ensure_investigation = lambda t, c='', confirmed=False: made.append(confirmed) or 'newid'
app.open_investigation = lambda t: known[0]
app.show = lambda n: pages_shown.append(n)
app.pages = {'settings': type('SP', (), {'ESSENTIAL': {('ai', 'api_key')}, 'show_advanced': lambda s: adv.append(1)})()}
app.active = None
ep = intel.EnrichPage(root, app)
ep._work = lambda *a: None
ep.var.set('8.8.8.8')
ep.analyse()
with mock.patch.object(intel.settings, 'get', lambda *a, **k: ''):
    ep.analyse()  # module à clé (Shodan) : bouton vers Paramètres, section Avancé dépliée
    btns = []
    stack = [ep.box]
    while stack:
        w = stack.pop()
        stack.extend(w.winfo_children())
        if isinstance(w, tk.Widget) and w.winfo_class() == 'TButton' and w.cget('text') == 'Ajouter la clé dans Paramètres':
            btns.append(w)
    assert btns, 'bouton « Ajouter la clé dans Paramètres » absent'
    btns[0].invoke()
assert pages_shown == ['settings'] and adv == [1], (pages_shown, adv)
asked.clear()
ep.launch()
assert len(asked) == 1 and 'cadre légal' in asked[0][1] and 'Services qui seront contactés' in asked[0][1], asked
assert made == [True]  # consentement enregistré par ensure_investigation, sans seconde question
known[0] = 'inv'
asked.clear()
ep.running = False
ep.launch()
assert len(asked) == 1 and 'cadre légal' not in asked[0][1] and made == [True, False],(asked, made)
ep.destroy()
# Enrichissement : _work écrit une ligne d'état par module (trouvé, rien trouvé, erreur) et la base depuis un seul thread
import enrich  # noqa: E402
import threading as _th  # noqa: E402
writers, events = set(), []
app.db = type('DB', (), {'path': os.path.join(tempfile.mkdtemp(), 'x.db'),
                         'add_findings': staticmethod(lambda *a: writers.add(_th.get_ident())),
                         'event': staticmethod(lambda *a: events.append(a))})
fake_run = lambda names, t, keys, cache=None: iter([('dns', [enrich._f('ip', '1.2.3.4', 'résout vers', 'vérifié', 'DNS')], False, None),
                                                    ('crtsh', [], True, None), ('rdap', None, False, 'Délai dépassé')])
ep = intel.EnrichPage(root, app)
with mock.patch.object(intel.enrich, 'run_many', fake_run):
    ep._work('inv', 'example.com', ['dns', 'crtsh', 'rdap'])
app.pump()
rows = [ep.tree.item(i) for i in ep.tree.get_children()]
states = {r['values'][0]: (r['values'][2], r['tags'][0]) for r in rows if r['values'][1] == 'état'}
assert states[enrich.MODULES['dns']['label']] == ('1 résultat(s)', 'trouvé'), states
assert states[enrich.MODULES['crtsh']['label']] == ('Rien trouvé (cache, moins de 24 h)', 'vide'), states
assert states[enrich.MODULES['rdap']['label']] == ('Délai dépassé', 'erreur'), states
assert len(writers) == 1 and any(e[1] == 'erreur' for e in events), (writers, events)
btns = [w for w in ep.pivot_box.winfo_children() if w.winfo_class() == 'TButton']
assert [b.cget('text') for b in btns] == ['1.2.3.4'], [b.cget('text') for b in btns]
asked.clear()
btns[0].invoke()  # pivot : prépare l'analyse, n'envoie rien
assert ep.var.get() == '1.2.3.4' and ep.target == '1.2.3.4' and not asked
ep.destroy()
assert len(ol.TOOLS) == n_tools  # la page n'ajoute aucun outil au lanceur
# résultats copiables : valeur seule ou ligne entière, et Ctrl+C
_f, _t = theme.scrolled(root, theme.ttk.Treeview, columns=('type', 'valeur'), show='headings')
theme.copyable(_t, 'valeur')
_a = _t.insert('', 'end', values=('adresse', 'Brisbane, Queensland'))
_b = _t.insert('', 'end', values=('pays', 'AU'))
_t.selection_set((_a, _b))
assert theme.tree_text(_t, 'valeur') == 'Brisbane, Queensland\nAU'
assert theme.tree_text(_t) == 'adresse\tBrisbane, Queensland\npays\tAU'
_t.selection_set(_b)
[w for w in _t.winfo_children() if isinstance(w, tk.Menu)][0].invoke(0)  # « Copier la valeur »
assert root.clipboard_get() == 'AU'
_f.destroy()
root.destroy()
print('test_tools_page OK')
