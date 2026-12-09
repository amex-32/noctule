"""Test du tableau de bord (Phase 16) : fonctions pures, page, notifications, guide, paramètres.
Tk caché, base temporaire, aucun réseau, config.ini jamais lu ni écrit."""
import datetime
import logging
import os
import queue
import sys
import tempfile
import tkinter as tk
import tkinter.font as tkfont

import dashboard
import osint_launcher as ol
import pages
import store
import theme

# --- fonctions pures
today = datetime.date(2026, 11, 30)
h = dashboard.histogram([], today=today)
assert len(h) == 14 and all(n == 0 for _d, n in h) and h[-1][0] == '2026-11-30' and h[0][0] == '2026-11-17', h
h = dashboard.histogram([('2026-11-30', 3), ('2026-01-01', 9)], today=today)
assert h[-1] == ('2026-11-30', 3) and sum(n for _d, n in h) == 3  # hors fenêtre ignoré

txt = dashboard.ai_status({'provider': 'anthropic', 'model': 'm1', 'api_key': 'SECRET-KEY', 'endpoint': 'http://x/SECRET'})
assert 'SECRET' not in txt and 'm1' in txt and 'Externe' in txt, txt
assert 'Local' in dashboard.ai_status({'provider': 'local', 'model': 'qwen'})
assert 'Aucun' in dashboard.ai_status({}) and 'Aucun' in dashboard.ai_status({'provider': ''})

tools = [{'name': 'A', 'cat': 'Email'}, {'name': 'B', 'cat': 'Email'}, {'name': 'P', 'cat': 'Email', 'plugin': 'pid'},
         {'name': 'Tous', 'cat': 'Email', 'all': ['A']}]
state = {'A': {'last_error': 'boom\nligne 2'}, 'B': {'enabled': False}, 'pid': {'last_error': ''}}
with tempfile.TemporaryDirectory() as tmp:
    store.DB_FILE = os.path.join(tmp, 'noctule.db')  # avant toute création de Store / App
    db = store.Store(store.DB_FILE)
    empty = dashboard.dashboard_stats(db, tools, state, today=today)
    assert empty['actives'] == 0 and empty['outils'] == 2 and empty['echecs'] == [('A', 'boom\nligne 2')], empty
    assert [n for _d, n in empty['par_jour']] == [0] * 14 and empty['top_outils'] == []
    inv = db.create('Cible', 'a@b.fr')
    db.add_results(inv, 'A', ['http://x/1', 'http://x/2'])
    db.event(inv, 'fin', 'A', 'Code 0')
    st = dashboard.dashboard_stats(db, tools, state, installed=lambda t: t['name'] != 'P')
    assert st['actives'] == 1 and st['resultats'] == 2 and st['outils'] == 1, st
    assert st['par_jour'][-1][1] == 2 and st['top_outils'] == [('A', 1)], st

    root = tk.Tk()
    root.withdraw()

    class FakeApp:
        log = logging.getLogger('test')
        L = ol
        q = queue.Queue()

        def __init__(self):
            self.fonts = {k: tkfont.Font(root=root, size=10) for k in ('base', 'title', 'h2', 'mono', 'big')}
            self.db, self.active, self.shown = db, None, []

        def ui(self, f, *a):
            self.q.put((f, a))

        def pump(self):
            while not self.q.empty():
                f, a = self.q.get()
                f(*a)

        def show(self, name):
            self.shown.append(name)

        def set_active(self, inv_id):
            self.active = inv_id

    fake = FakeApp()
    root.fonts = fake.fonts
    theme.apply(root)
    pages.settings.ai_config = lambda: {'provider': 'local', 'model': 'qwen', 'api_key': 'SECRET-KEY'}
    pages.settings.get = lambda *a, **k: ''
    pages.local_ai.version = lambda *a, **k: '0.5'
    pages.local_ai.running = lambda *a, **k: [{'name': 'qwen:7b'}]

    # --- page tableau de bord
    page = pages.DashboardPage(root, fake)
    page.pack()
    page.refresh()
    import time
    for _ in range(50):  # détection Ollama dans un fil
        time.sleep(0.05)
        fake.pump()
        if 'qwen:7b' in page.local_lbl.cget('text'):
            break
    root.update()
    assert page.nums['actives'].cget('text') == '1' and page.nums['resultats'].cget('text') == '2'
    assert page.nums['echecs'].cget('text') == str(len(dashboard.failed_tools(ol.TOOLS, pages.plugins.load_state())))
    assert 'Local : qwen' in page.ai_lbl.cget('text') and 'SECRET' not in page.ai_lbl.cget('text')
    assert 'qwen:7b' in page.local_lbl.cget('text'), page.local_lbl.cget('text')
    assert len(page.inv_tv.get_children()) == 1 and len(page.tv.get_children()) >= 2
    page.inv_tv.selection_set(page.inv_tv.get_children()[0])
    page._open_inv()
    assert fake.active == inv and fake.shown[-1] == 'investigations'
    page._tools()
    assert fake.shown[-1] == 'tools'
    page._guide()
    # --- outils externes : bouton Consensus, FOCA introuvable -> page officielle, FOCA trouvé -> Popen sans shell
    import tempfile
    from unittest import mock
    fake.open_consensus = lambda: fake.shown.append('consensus')
    page._consensus()
    assert fake.shown[-1] == 'consensus'
    fake.L = type('L', (), {'TOOLS_DIR': tempfile.mkdtemp()})
    with mock.patch.object(pages.webbrowser, 'open') as wo, mock.patch.object(pages.messagebox, 'showinfo'),             mock.patch.object(pages.subprocess, 'Popen') as po:
        page._foca()
        wo.assert_called_once_with('https://github.com/ElevenPaths/FOCA/releases')
        assert not po.called
    os.makedirs(os.path.join(fake.L.TOOLS_DIR, 'FOCA'))
    exe = os.path.join(fake.L.TOOLS_DIR, 'FOCA', 'FOCA.exe')
    open(exe, 'w').close()
    with mock.patch.object(pages.webbrowser, 'open') as wo, mock.patch.object(pages.subprocess, 'Popen') as po:
        page._foca()
        po.assert_called_once_with([exe], cwd=os.path.dirname(exe))
        assert not wo.called
    del fake.L
    pages._notify(fake, 'sans notify', 'ok')

    # --- import d'un résultat externe dans l'investigation active
    ip = pages.InvestigationsPage(root, fake)
    fake.active = inv
    f = os.path.join(tempfile.mkdtemp(), 'r.html')
    open(f, 'w', encoding='utf-8').write('<script>evil()</script><p>trouvaille</p>')
    ip._import_result(f, 'FOCA')
    rows = [r for r in db.results(inv) if r['kind'] == 'import']
    assert [r['value'] for r in rows] == ['trouvaille'] and rows[0]['tools'] == 'FOCA'
    assert any(e['kind'] == 'import' for e in db.events(inv))
    import assistant
    assert 'trouvaille' in assistant.context_text({'results': rows})

    # --- archiver l'investigation active la désactive ; import d'un export archivé : visible (Archivées cochée)
    ip.refresh()
    ip._toggle_arch()
    assert fake.active is None and db.get(inv)['archived'] == 1
    arch_file = os.path.join(tempfile.mkdtemp(), 'arch.json')
    db.export_file(inv, arch_file)
    with mock.patch.object(pages.filedialog, 'askopenfilename', return_value=arch_file):
        ip._import()
    assert fake.active != inv and db.get(fake.active)['archived'] == 1 and ip.arch.get() and fake.active in ip.rows
    db.archive(inv, False)
    fake.active = inv
    ip.arch.set(False)

    # --- paramètres : tous les champs présents, Avancé replié par défaut
    sp = pages.SettingsPage(root, fake)
    sp.pack()
    assert set(sp.vars) == {(f[0], f[1]) for f in pages.settings.FIELDS}
    root.update()
    assert not sp.advanced.winfo_manager()
    sp._toggle()
    root.update()
    assert sp.advanced.winfo_manager() == 'pack'
    sp._toggle()
    assert not sp.advanced.winfo_manager()
    assert {('ai', 'api_key'), ('ai', 'endpoint')} <= sp.ESSENTIAL
    # modèle : menu selon le fournisseur, saisie libre conservée
    def _all(w):
        for c in w.winfo_children():
            yield c
            yield from _all(c)
    mbox = next(w for w in _all(sp) if isinstance(w, pages.ttk.Combobox)
                and str(w.cget('textvariable')) == str(sp.vars['ai', 'model']))
    assert str(mbox.cget('state')) != 'readonly'
    sp.vars['ai', 'provider'].set('gemini')
    assert 'gemini-3.8-flash' in mbox.cget('values') and 'claude-sonnet-5-5' not in mbox.cget('values')
    sp.vars['ai', 'provider'].set('local')
    assert list(mbox.cget('values')) in ([''], [], ('',))
    sp.vars['ai', 'model'].set('mon-modele-perso')
    assert sp.vars['ai', 'model'].get() == 'mon-modele-perso'
    sp.vars['ai', 'provider'].set('')
    sp.vars['ai', 'model'].set('')
    sp.show_advanced()
    sp.show_advanced()  # idempotent
    assert sp.advanced.winfo_manager() == 'pack'
    sp._toggle()
    # num_ctx entier positif et catalogue https:// uniquement : sinon erreur, rien d'écrit
    wrote = []
    with mock.patch.object(pages.settings, 'put', lambda *a, **k: wrote.append(a)), \
            mock.patch.object(pages.messagebox, 'showerror') as err:
        for key, bad in ((('ai', 'num_ctx'), 'abc'), (('ai', 'num_ctx'), '0'), (('plugins', 'catalog_url'), 'http://x.y')):
            sp.vars[key].set(bad)
            sp._save()
            assert err.call_count and not wrote
            err.reset_mock()
            sp.vars[key].set('')
        sp.vars['ai', 'num_ctx'].set('4096')
        sp.vars['plugins', 'catalog_url'].set('https://x.y/c.json')
        sp._save()
        assert not err.called and ('ai', 'num_ctx', '4096') in wrote and sp.status.cget('text').startswith('Enregistré')
    for f in pages.settings.FIELDS:
        if f[3]:  # secrets : champ masqué
            assert sp.vars[f[0], f[1]].get() == ''

    # --- guide de démarrage
    closed = []
    g = dashboard.guide(root, lambda: closed.append(1))
    titles = []
    for _ in range(len(dashboard.STEPS)):
        titles.append([w for w in g.winfo_children() if isinstance(w, tk.Widget)][0].cget('text'))
        g.update()
        nxt = [w for w in g.winfo_children()[2].winfo_children() if w.cget('text') in ('Suivant', 'Terminer')][0]
        nxt.invoke()
    assert titles[0].startswith('1.') and titles[-1].startswith('3.') and closed == [1], (titles, closed)
    assert len(dashboard.STEPS) == 3 and 'barre de recherche' in dashboard.STEPS[0][1] and 'Assistant IA' in dashboard.STEPS[2][1]
    assert not g.winfo_exists()
    g = dashboard.guide(root, lambda: closed.append(2))
    [w for w in g.winfo_children()[2].winfo_children() if w.cget('text') == 'Passer'][0].invoke()
    assert closed == [1, 2]

    # --- vraie fenêtre : notify, historique, guide (base temporaire, config.ini non touché)
    puts = []
    ol.settings.put = lambda *a, **k: puts.append(a)
    ol.settings.get = lambda *a, **k: ''
    root.destroy()
    app = ol.App(onboarding=False)
    app.withdraw()
    app.update()
    for i in range(55):
        app.notify(f'note {i}', 'ok' if i % 2 else 'error')
    app.notify('dernière', 'info')
    app.update()
    assert len(app.notes) == 50 and app.notes[-1][2] == 'dernière' and app.banner.winfo_manager() == 'place'
    app.notify('evil‮\x1b[31m\nligne2' + 'x' * 500, 'error')  # sortie d'outil non fiable
    t = app.notes[-1][2]
    assert len(t) == 200 and '‮' not in t and '\n' not in t and '\x1b' not in t and t.startswith('evil [31m ligne2'), t
    assert dashboard.clean('a⁦b\tc', 80) == 'a b c'
    app.notify('autre')
    app.show_notifications().destroy()
    top = app.show_guide()
    top.update()
    [w for w in top.winfo_children()[2].winfo_children() if w.cget('text') == 'Passer'][0].invoke()
    assert puts == [('ui', 'onboarded', '1')], puts
    # recherche rapide : outils filtrés par type, saisie préremplie ; « Enrichir » ouvre l'enrichissement
    saved_en = ol.plugins.is_enabled
    app.quick_var.set('jdoe@example.com')
    app.quick_search()
    assert app._tools_view and all(t['input'] == 'email' for t in app._tools_view)
    assert app.fields[0][2].get() == 'jdoe@example.com' and 'e-mail' in app.quick_lbl.cget('text')
    ran = []
    app.run = lambda: ran.append(app.current['name'])
    app.quick_search(launch=True)
    assert len(ran) == 1 and app.current.get('all') and app.current['input'] == 'email', ran
    app.quick_var.set('8.8.8.8')
    app.quick_search(launch=True)
    assert len(ran) == 1, ran  # IP : Nmap seul = scan actif, jamais lancé par Entrée
    ol.plugins.is_enabled = lambda *a, **k: False
    try:
        app.quick_search()  # aucun outil : message clair, pas « 0 outil(s) »
    finally:
        ol.plugins.is_enabled = saved_en
    assert app.quick_lbl.cget('text') == 'Type détecté : adresse IP ; aucun outil activé', app.quick_lbl.cget('text')
    app.quick_var.set('ghp_' + 'a' * 36)  # jeton reconnu : nommé, aucun outil, rien lancé par Entrée
    app.quick_search(launch=True)
    assert not app._tools_view and len(ran) == 1 and 'GitHub Personal Access Token' in app.quick_lbl.cget('text')
    # suggestions pendant la frappe : cartes sous la barre, un clic choisit l'outil sans le lancer
    app.quick_var.set('jdoe@example.com')
    app.suggest_tools()
    cards = [w for w in app.suggest.winfo_children() if isinstance(w, tk.Frame)]
    assert 0 < len(cards) <= app.SUGGEST_MAX, len(cards)
    app.pick_suggestion(1)
    assert len(ran) == 1 and app.current is app._tools_view[1] and app.fields[0][2].get() == 'jdoe@example.com'
    app.quick_var.set('')
    app.suggest_tools()
    assert not app.suggest.winfo_children() and not app.suggest.winfo_manager()  # cadre masqué : pas de vide
    app.quick_var.set('jdoe@example.com')
    app.quick_enrich()
    assert app.page_name == 'enrich' and app.pages['enrich'].var.get() == 'jdoe@example.com'
    assert 'leakcheck' in app.pages['enrich'].mods
    # catégorie sans bouton dans le menu : pas d'erreur ; aucun outil activé : panneau vidé, « Lancer » inactif
    app.show('cat:Pseudo')
    assert app.page_name == 'search' and app.current
    saved = ol.plugins.is_enabled
    ol.plugins.is_enabled = lambda *a, **k: False
    try:
        app.refresh_tools()
    finally:
        ol.plugins.is_enabled = saved
    assert app.current is None and not app._tools_view and app.title_var.get() == ''
    assert app.run_btn.instate(['disabled']) and app.install_btn.instate(['disabled'])
    # mises à jour au démarrage : bandeau non bloquant (aucune boîte modale), vérification laissée désactivée
    puts.clear()
    ol.settings.get = lambda s, k, *a, **kw: '' if k == 'check' else '1'
    with mock.patch.object(ol.messagebox, 'askyesno', side_effect=AssertionError('boîte modale')):
        app.update_startup()
    assert ('update', 'check', '0') in puts and 'Paramètres > Mises à jour' in app.notes[-1][2], (puts, app.notes[-1])
    # « Voir dans le graphe » : sans investigation active, un message ; sinon page Graphe puis ajout des profils
    got = []
    app.active = None
    app.links_to_graph()
    assert app.notes[-1][2] == 'Aucune investigation active'
    app.active = 'x'
    app.pages['graph'] = type('G', (), {'add_profiles': lambda s: got.append('add'), 'pack': lambda *a, **k: None,
                                        'pack_forget': lambda *a: None})()
    with mock.patch.object(app, 'show', lambda n: got.append(n)):
        app.links_to_graph()
    assert got == ['graph', 'add'], got
    assert 'double-clic' in app.links_var.get()
    app.destroy()

# taille du texte : X11 prend Xft.dpi (sinon 96), puis le réglage en % ; autres systèmes : réglage seul
import theme as _theme  # noqa: E402


class _Tk:
    def __init__(self, ws, sc=1.0):
        self.ws, self.sc = ws, sc

    def call(self, *a):
        if a[1] == 'windowingsystem':
            return self.ws
        if len(a) == 3:
            self.sc = a[2]
        return self.sc


def _root(ws, sc=1.0):
    return type('R', (), {'tk': _Tk(ws, sc)})()


def _xrdb(out):
    return lambda *a, **k: type('P', (), {'stdout': out})()


def _no_xrdb(*a, **k):
    raise FileNotFoundError


for ws, run, size, want in (('x11', _xrdb('Xft.dpi:\t144\n'), '', 2.0), ('x11', _no_xrdb, '', 96 / 72),
                            ('x11', _xrdb('Xft.dpi: 9999\n'), '125', 96 / 72 * 1.25), ('win32', _no_xrdb, '80%', 0.8),
                            ('aqua', _no_xrdb, 'abc', 1.0)):
    r = _root(ws)
    _theme.scaling(r, size, run=run)
    assert abs(r.tk.sc - want) < 1e-9, (ws, size, r.tk.sc)
print('TEST DASHBOARD OK')
