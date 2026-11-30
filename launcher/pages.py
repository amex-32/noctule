"""Pages de l'interface : tableau de bord, investigations, rapports, paramètres (contrat : docs/ui-contract.md)."""
import os
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk
from urllib.parse import urlparse

import analysis
import assistant
import dashboard
import exports
import local_ai
import plugins
import security
import settings
import store
import theme

FORMAT_LABELS = {'pdf': 'PDF', 'html': 'HTML', 'json': 'JSON', 'csv': 'CSV'}


def _tree(master, cols, widths=None, **kw):
    """Treeview défilant ; cols = [(id, titre, largeur)]. Retourne (cadre, arbre)."""
    frame, tv = theme.scrolled(master, ttk.Treeview, columns=[c[0] for c in cols], show='headings', **kw)
    for cid, title, w in cols:
        tv.heading(cid, text=title)
        tv.column(cid, width=w, anchor='w')
    return frame, tv


def _fill(tv, rows, iids=None):
    tv.delete(*tv.get_children())
    for i, row in enumerate(rows):
        tv.insert('', 'end', iid=iids[i] if iids else None, values=row)


def _active(app):
    """Investigation active (dict) ou None si absente / supprimée."""
    return app.db.get(app.active) if app.active else None


def _day(ts):
    return (ts or '').replace('T', ' ')


class _Page(ttk.Frame):
    def __init__(self, master, app, title):
        super().__init__(master, padding=14)
        self.app = app
        ttk.Label(self, text=title, style='Title.TLabel').pack(anchor='w', pady=(0, 10))


def _notify(app, text, level='info'):
    """Notification facultative : les pages de test ont un faux app sans notify."""
    fn = getattr(app, 'notify', None)
    if fn:
        fn(text, level)


class DashboardPage(_Page):
    CARDS = (('actives', 'Investigations'), ('resultats', 'Résultats'), ('entites', 'Entités'),
             ('outils', 'Outils disponibles'), ('echecs', 'Outils en échec'))

    def __init__(self, master, app):
        super().__init__(master, app, 'Tableau de bord')
        cards = ttk.Frame(self)
        cards.pack(fill='x')
        self.nums = {}
        for i, (key, label) in enumerate(self.CARDS):
            card = ttk.Frame(cards, style='Panel.TFrame', padding=10)
            card.grid(row=0, column=i, padx=(0, 8), sticky='nsew')
            cards.columnconfigure(i, weight=1)
            self.nums[key] = ttk.Label(card, text='0', style='Big.TLabel')
            self.nums[key].pack(anchor='w')
            ttk.Label(card, text=label, style='Panel.TLabel').pack(anchor='w')
        bar = ttk.Frame(self)
        bar.pack(anchor='w', pady=(10, 4))
        ttk.Button(bar, text='Nouvelle recherche', style='Accent.TButton',
                   command=lambda: app.show('search')).pack(side='left', padx=(0, 6))
        ttk.Button(bar, text='Investigations', command=lambda: app.show('investigations')).pack(side='left', padx=6)
        ttk.Button(bar, text='Graphe', command=lambda: app.show('graph')).pack(side='left', padx=6)
        ttk.Button(bar, text='Guide de démarrage', command=self._guide).pack(side='left', padx=6)
        mid = ttk.Frame(self)
        mid.pack(fill='x', pady=(6, 0))
        mid.columnconfigure(0, weight=3, uniform='m')
        mid.columnconfigure(1, weight=2, uniform='m')
        left, right = ttk.Frame(mid), ttk.Frame(mid)
        left.grid(row=0, column=0, sticky='nsew', padx=(0, 10))
        right.grid(row=0, column=1, sticky='nsew')
        ttk.Label(left, text='Résultats collectés sur 14 jours', style='H2.TLabel').pack(anchor='w', pady=(0, 3))
        self.chart = tk.Canvas(left, width=420, height=110, bg=theme.C['panel'])
        self.chart.pack(fill='x')
        self.top_lbl = ttk.Label(left, text='', style='Muted.TLabel', wraplength=420, justify='left')
        self.top_lbl.pack(anchor='w', pady=(3, 0))
        ttk.Label(left, text='Dernières investigations (double-clic pour ouvrir)', style='H2.TLabel').pack(
            anchor='w', pady=(8, 3))
        frame, self.inv_tv = _tree(left, [('name', 'Nom', 160), ('target', 'Cible', 160), ('upd', 'Modifiée', 120)],
                                   height=4)
        frame.pack(fill='x')
        self.inv_tv.bind('<Double-1>', self._open_inv)
        ttk.Label(right, text='Assistant IA', style='H2.TLabel').pack(anchor='w', pady=(0, 3))
        self.ai_lbl = ttk.Label(right, text='', wraplength=300, justify='left')
        self.ai_lbl.pack(anchor='w')
        self.local_lbl = ttk.Label(right, text='', style='Muted.TLabel', wraplength=300, justify='left')
        self.local_lbl.pack(anchor='w', pady=(2, 0))
        ttk.Label(right, text='Outils en échec', style='H2.TLabel').pack(anchor='w', pady=(10, 3))
        self.fail_lbl = tk.Label(right, text='', anchor='w', justify='left', wraplength=300, cursor='hand2',
                                 bg=theme.C['bg'], fg=theme.C['link'], font=app.fonts['base'])
        self.fail_lbl.pack(anchor='w', fill='x')
        self.fail_lbl.bind('<Button-1>', self._tools)
        ttk.Label(self, text='Dernières opérations', style='H2.TLabel').pack(anchor='w', pady=(10, 3))
        frame, self.tv = _tree(self, [('ts', 'Date', 140), ('inv', 'Investigation', 180), ('kind', 'Type', 100),
                                      ('tool', 'Outil', 120), ('detail', 'Détail', 420)], height=6)
        frame.pack(fill='both', expand=True)
        self.tv.bind('<Double-1>', self._open)
        self._ids, self._inv_ids, self._detecting = [], [], False

    def _open(self, _e=None):
        sel = self.tv.selection()
        if sel and self._ids[self.tv.index(sel[0])]:
            self.app.set_active(self._ids[self.tv.index(sel[0])])
            self.app.show('investigations')

    def _open_inv(self, _e=None):
        sel = self.inv_tv.selection()
        if sel:
            self.app.set_active(self._inv_ids[self.inv_tv.index(sel[0])])
            self.app.show('investigations')

    def _tools(self, _e=None):
        self.app.show('tools')

    def _guide(self):
        getattr(self.app, 'show_guide', lambda: None)()

    def refresh(self):
        L = self.app.L
        st = dashboard.dashboard_stats(
            self.app.db, L.TOOLS, plugins.load_state(),
            installed=lambda t: not t.get('folder') or os.path.isdir(L.tool_folder(t)))
        for k in self.nums:
            self.nums[k].configure(text=str(len(st[k]) if k == 'echecs' else st[k]))
        dashboard.draw_histogram(self.chart, st['par_jour'])
        top = ', '.join(f'{n} ({c})' for n, c in st['top_outils']) or 'aucun pour le moment'
        self.top_lbl.configure(text='Outils les plus utilisés : ' + top)
        self.fail_lbl.configure(text='\n'.join(f'{n} : {dashboard.clean(e.splitlines()[-1], 80)}' for n, e in st['echecs'][:5])
                                + '\n(clic : page Outils)' if st['echecs'] else 'Aucun échec. Tout va bien.',
                                fg=theme.C['link'] if st['echecs'] else theme.C['muted'])
        invs = self.app.db.search('')[:5]
        self._inv_ids = [i['id'] for i in invs]
        _fill(self.inv_tv, [(i['name'], i['target'], _day(i['updated'])) for i in invs])
        ev = self.app.db.recent_events(8)
        self._ids = [e['inv_id'] for e in ev]
        _fill(self.tv, [(_day(e['ts']), e['inv_name'], e['kind'], e['tool'], e['detail']) for e in ev])
        self.ai_lbl.configure(text=dashboard.ai_status(settings.ai_config()))
        if not self._detecting:
            self._detecting = True
            self.local_lbl.configure(text='Modèle local : détection...')
            threading.Thread(target=self._detect, daemon=True).start()

    def _detect(self):
        """Ollama local (localhost, délai court) : hors du fil Tk."""
        try:
            if local_ai.version():
                models = [m['name'] for m in local_ai.running()]
                text = 'Modèle local actif : ' + ', '.join(models) if models else \
                    'Ollama détecté, aucun modèle chargé en mémoire.'
            else:
                text = 'Ollama non détecté (IA locale facultative).'
        except Exception:  # noqa: BLE001 : la détection ne doit jamais gêner le tableau de bord
            text = 'Ollama non détecté (IA locale facultative).'
        self.app.ui(self._detected, text)

    def _detected(self, text):
        self._detecting = False
        if self.winfo_exists():
            self.local_lbl.configure(text=text)


class InvestigationsPage(_Page):
    def __init__(self, master, app):
        super().__init__(master, app, 'Investigations')
        self.rows = {}
        self._loading = False
        pw = ttk.Panedwindow(self, orient='horizontal')
        pw.pack(fill='both', expand=True)
        left = ttk.Frame(pw, padding=(0, 0, 8, 0))
        right = ttk.Frame(pw, padding=(8, 0, 0, 0))
        pw.add(left, weight=1)
        pw.add(right, weight=2)
        # liste
        self.q = tk.StringVar()
        self.arch = tk.BooleanVar()
        ttk.Entry(left, textvariable=self.q).pack(fill='x')
        self.q.trace_add('write', lambda *_: self._load())
        ttk.Checkbutton(left, text='Archivées', variable=self.arch, command=self._load).pack(anchor='w', pady=4)
        frame, self.tv = _tree(left, [('name', 'Nom', 130), ('target', 'Cible', 110), ('upd', 'Mise à jour', 110)],
                               selectmode='extended')
        frame.pack(fill='both', expand=True)
        self.tv.bind('<<TreeviewSelect>>', self._select)
        btns = ttk.Frame(left)
        btns.pack(fill='x', pady=(6, 0))
        for text, cmd in (('Nouvelle', self._new), ('Importer', self._import), ('Comparer', self._compare)):
            ttk.Button(btns, text=text, command=cmd).pack(side='left', padx=(0, 4))
        # détail
        self.msg = ttk.Label(right, text="Sélectionnez ou créez une investigation.", style='Muted.TLabel')
        self.detail = ttk.Frame(right)
        self.name = tk.StringVar()
        self.desc = tk.StringVar()
        self.target = tk.StringVar()
        self.scope = tk.StringVar()
        grid = ttk.Frame(self.detail)
        grid.pack(fill='x')
        grid.columnconfigure(1, weight=1)
        for r, (label, var) in enumerate((('Nom', self.name), ('Description', self.desc), ('Cible', None),
                                          ("Cadre d'autorisation", self.scope))):
            ttk.Label(grid, text=label).grid(row=r, column=0, sticky='w', pady=2, padx=(0, 8))
            if var is None:
                ttk.Label(grid, textvariable=self.target).grid(row=r, column=1, sticky='w')
            else:
                ttk.Entry(grid, textvariable=var).grid(row=r, column=1, sticky='ew', pady=2)
        ttk.Label(self.detail, text='Notes').pack(anchor='w', pady=(6, 0))
        self.notes = tk.Text(self.detail, height=4, wrap='word', font=app.fonts['base'])
        self.notes.pack(fill='x')
        acts = ttk.Frame(self.detail)
        acts.pack(fill='x', pady=6)
        ttk.Button(acts, text='Enregistrer', style='Accent.TButton', command=self._save).pack(side='left')
        self.arch_btn = ttk.Button(acts, text='Archiver', command=self._toggle_arch)
        self.arch_btn.pack(side='left', padx=6)
        ttk.Button(acts, text='Exporter (JSON)', command=self._export).pack(side='left')
        ttk.Button(acts, text='Supprimer', style='Danger.TButton', command=self._delete).pack(side='left', padx=6)
        nb = ttk.Notebook(self.detail)
        nb.pack(fill='both', expand=True)
        # chronologie
        tl = ttk.Frame(nb, padding=6)
        nb.add(tl, text='Chronologie')
        flt = ttk.Frame(tl)
        flt.pack(fill='x', pady=(0, 4))
        self.f_kind = tk.StringVar(value='Tous')
        self.f_tool = tk.StringVar(value='Tous')
        ttk.Label(flt, text='Type').pack(side='left')
        self.cb_kind = ttk.Combobox(flt, textvariable=self.f_kind, state='readonly', width=14, values=['Tous'])
        self.cb_kind.pack(side='left', padx=(4, 12))
        ttk.Label(flt, text='Outil').pack(side='left')
        self.cb_tool = ttk.Combobox(flt, textvariable=self.f_tool, state='readonly', width=14, values=['Tous'])
        self.cb_tool.pack(side='left', padx=4)
        for cb in (self.cb_kind, self.cb_tool):
            cb.bind('<<ComboboxSelected>>', lambda e: self._timeline())
        f, self.t_ev = _tree(tl, [('ts', 'Date', 130), ('kind', 'Type', 90), ('tool', 'Outil', 100),
                                  ('detail', 'Détail', 300)])
        f.pack(fill='both', expand=True)
        # résultats
        rs = ttk.Frame(nb, padding=6)
        nb.add(rs, text='Résultats')
        f, self.t_res = _tree(rs, [('value', 'Valeur', 320), ('tools', 'Sources', 120), ('seen', 'Première vue', 130),
                                   ('status', 'Statut', 80)])
        f.pack(fill='both', expand=True)
        self.t_res.bind('<Double-1>', self._open_result)
        self._res = []
        # rapports
        rp = ttk.Frame(nb, padding=6)
        nb.add(rp, text='Rapports')
        f, self.t_rep = _tree(rp, [('ts', 'Date', 130), ('tool', 'Outil', 140), ('file', 'Fichier', 300)])
        f.pack(fill='both', expand=True)
        self.t_rep.bind('<Double-1>', self._open_report)
        self._rep = []

    # --- liste
    def _load(self):
        self._loading = True
        keep = set(self.tv.selection())
        self.rows = {r['id']: r for r in self.app.db.search(self.q.get().strip(), self.arch.get())}
        _fill(self.tv, [(r['name'], r['target'], _day(r['updated'])) for r in self.rows.values()], list(self.rows))
        sel = [i for i in self.rows if i in keep or i == self.app.active and not keep]
        if sel:
            self.tv.selection_set(sel)
        self._loading = False

    def _select(self, _e=None):
        sel = self.tv.selection()
        if not self._loading and len(sel) == 1 and sel[0] != self.app.active:
            self.app.set_active(sel[0])

    # --- détail
    def refresh(self):
        self._load()
        inv = _active(self.app)
        if not inv:
            self.detail.pack_forget()
            self.msg.pack(anchor='w', pady=20)
            return
        self.msg.pack_forget()
        self.detail.pack(fill='both', expand=True)
        self.name.set(inv['name'])
        self.desc.set(inv['description'])
        self.target.set(inv['target'])
        self.scope.set(inv['scope'])
        self.notes.delete('1.0', 'end')
        self.notes.insert('1.0', inv['notes'])
        self.arch_btn.configure(text='Désarchiver' if inv['archived'] else 'Archiver')
        ev = self.app.db.events(inv['id'])
        self.cb_kind.configure(values=['Tous'] + sorted({e['kind'] for e in ev}))
        self.cb_tool.configure(values=['Tous'] + sorted({e['tool'] for e in ev if e['tool']}))
        self.f_kind.set('Tous')
        self.f_tool.set('Tous')
        self._timeline()
        self._res = self.app.db.results(inv['id'])
        _fill(self.t_res, [(r['value'], r['tools'], _day(r['first_seen']), r['status']) for r in self._res])
        self._rep = self.app.db.reports(inv['id'])
        _fill(self.t_rep, [(_day(r['ts']), r['tool'], os.path.basename(r['path'])) for r in self._rep])

    def _timeline(self):
        inv = _active(self.app)
        if not inv:
            return
        pick = lambda v: None if v.get() == 'Tous' else v.get()  # noqa: E731
        ev = self.app.db.events(inv['id'], pick(self.f_kind), pick(self.f_tool))
        _fill(self.t_ev, [(_day(e['ts']), e['kind'], e['tool'], e['detail']) for e in ev])

    def _save(self):
        inv = _active(self.app)
        if not inv:
            return
        new = {'name': self.name.get().strip(), 'description': self.desc.get().strip(),
               'scope': self.scope.get().strip(), 'notes': self.notes.get('1.0', 'end').strip()}
        if not new['name'] or not new['scope']:
            messagebox.showwarning('Investigation', "Le nom et le cadre d'autorisation sont obligatoires.")
            return
        changed = {k: v for k, v in new.items() if v != inv[k]}
        if changed:
            self.app.db.update(inv['id'], **changed)
            self.app.set_active(inv['id'])
            self.refresh()

    def _toggle_arch(self):
        inv = _active(self.app)
        if inv:
            self.app.db.archive(inv['id'], not inv['archived'])
            self.refresh()

    def _export(self):
        inv = _active(self.app)
        if not inv:
            return
        path = filedialog.asksaveasfilename(defaultextension='.json', filetypes=[('JSON', '*.json')],
                                            initialfile=security.safe_dirname(inv['name']) + '.json')
        if path:
            try:
                self.app.db.export_file(inv['id'], path, self.app.secrets())
            except OSError as exc:
                messagebox.showerror('Export', security.redact(str(exc), self.app.secrets()))

    def _delete(self):
        inv = _active(self.app)
        if inv and messagebox.askyesno(
                'Supprimer', f"Supprimer définitivement l'investigation {inv['name']} ? Chronologie, résultats, "
                "entités et liens seront effacés. Les fichiers PDF restent dans Reports. Action irréversible.",
                icon='warning', default='no'):
            self.app.db.delete(inv['id'])
            self.app.set_active(None)
            self.refresh()

    def _open_result(self, _e=None):
        sel = self.t_res.selection()
        if sel:
            value = self._res[self.t_res.index(sel[0])]['value']
            if value.startswith(('http://', 'https://')):
                webbrowser.open(value)

    def _open_report(self, _e=None):
        sel = self.t_rep.selection()
        if sel:
            path = self._rep[self.t_rep.index(sel[0])]['path']
            if os.path.splitext(path)[1].lower() not in store.REPORT_EXT:
                messagebox.showwarning('Rapport', "Type de fichier non ouvert : " + os.path.basename(path))
            elif os.path.isfile(path):
                self.app.L.open_path(path)

    # --- nouvelle / import / comparaison
    def _new(self):
        top = tk.Toplevel(self)
        top.title('Nouvelle investigation')
        top.transient(self.winfo_toplevel())
        top.columnconfigure(1, weight=1)
        vars_ = {}
        for r, (key, label) in enumerate((('name', 'Nom'), ('target', 'Cible'), ('description', 'Description'),
                                          ('scope', "Cadre d'autorisation"))):
            ttk.Label(top, text=label).grid(row=r, column=0, sticky='w', padx=10, pady=4)
            vars_[key] = tk.StringVar()
            ttk.Entry(top, textvariable=vars_[key], width=48).grid(row=r, column=1, padx=10, pady=4, sticky='ew')
        ttk.Label(top, text="Le cadre (mandat, consentement, source publique…) est obligatoire.",
                  style='Muted.TLabel').grid(row=4, column=0, columnspan=2, padx=10, sticky='w')

        def ok():
            v = {k: s.get().strip() for k, s in vars_.items()}
            if not (v['name'] and v['target'] and v['scope']):
                messagebox.showwarning('Investigation', 'Nom, cible et cadre sont obligatoires.', parent=top)
                return
            inv_id = self.app.db.create(v['name'], v['target'], v['description'], scope=v['scope'])
            top.destroy()
            self.app.set_active(inv_id)
            self.refresh()
        bar = ttk.Frame(top)
        bar.grid(row=5, column=0, columnspan=2, sticky='e', padx=10, pady=10)
        ttk.Button(bar, text='Annuler', command=top.destroy).pack(side='right', padx=4)
        ttk.Button(bar, text='Créer', style='Accent.TButton', command=ok).pack(side='right')
        top.grab_set()

    def _import(self):
        path = filedialog.askopenfilename(filetypes=[('JSON', '*.json')])
        if not path:
            return
        try:
            inv_id = self.app.db.import_file(path)
        except (ValueError, KeyError, OSError) as exc:  # JSONDecodeError est un ValueError
            messagebox.showerror('Import', f'Fichier invalide : {security.redact(str(exc), self.app.secrets())}')
            return
        self.app.set_active(inv_id)
        self.refresh()

    def _compare(self):
        sel = self.tv.selection()
        if len(sel) != 2:
            messagebox.showinfo('Comparer', 'Sélectionnez exactement deux investigations (Ctrl+clic).')
            return
        a, b = sel
        na, nb_ = self.rows[a]['name'], self.rows[b]['name']
        res = self.app.db.compare(a, b)
        block = lambda title, items: f"{title} ({len(items)})\n" + ''.join(f'  {i}\n' for i in items)  # noqa: E731
        text = '\n'.join((block('Communs', res['communs']), block(f'Seulement A ({na})', res['seulement_a']),
                          block(f'Seulement B ({nb_})', res['seulement_b'])))
        theme.text_dialog(self.winfo_toplevel(), 'Comparaison', f'{na} et {nb_}', text, ok=None, cancel='Fermer')


class ReportsPage(_Page):
    def __init__(self, master, app):
        super().__init__(master, app, 'Rapports')
        self.msg = ttk.Frame(self)
        ttk.Label(self.msg, text="Aucune investigation active.", style='Muted.TLabel').pack(anchor='w')
        ttk.Button(self.msg, text='Choisir une investigation',
                   command=lambda: app.show('investigations')).pack(anchor='w', pady=6)
        self.body = ttk.Frame(self)
        ttk.Label(self.body, text="Rapport d'investigation", style='H2.TLabel').pack(anchor='w')
        self.fmt = tk.StringVar(value='pdf')
        row = ttk.Frame(self.body)
        row.pack(anchor='w', pady=6)
        for f in exports.FORMATS:
            ttk.Radiobutton(row, text=FORMAT_LABELS.get(f, f.upper()), value=f, variable=self.fmt).pack(side='left', padx=(0, 10))
        self.gen = ttk.Button(row, text='Générer', style='Accent.TButton', command=self._generate)
        self.gen.pack(side='left', padx=10)
        opt = ttk.Frame(self.body)
        opt.pack(anchor='w', pady=(0, 6))
        ttk.Label(opt, text='Modèle :').pack(side='left', padx=(0, 6))
        self.tpl = tk.StringVar(value=exports.TEMPLATE_LABELS['complet'])
        ttk.Combobox(opt, textvariable=self.tpl, state='readonly', width=14,
                     values=list(exports.TEMPLATE_LABELS.values())).pack(side='left', padx=(0, 14))
        self.ai = tk.BooleanVar(value=False)
        ttk.Checkbutton(opt, text='Ajouter une synthèse IA (facultatif)', variable=self.ai).pack(side='left')
        self.status = ttk.Label(self.body, text='', style='Muted.TLabel')
        self.status.pack(anchor='w')
        ttk.Label(self.body, text="Les secrets de config.ini sont masqués dans tous les formats. "
                  "Les hypothèses restent séparées des faits.", style='Muted.TLabel').pack(anchor='w', pady=(2, 12))
        ttk.Label(self.body, text="Rapports de l'investigation", style='H2.TLabel').pack(anchor='w', pady=(0, 4))
        f, self.tv = _tree(self.body, [('ts', 'Date', 140), ('tool', 'Outil', 160), ('file', 'Fichier', 360)])
        f.pack(fill='both', expand=True)
        self.tv.bind('<Double-1>', self._open)
        ttk.Button(self.body, text='Ouvrir le dossier', command=self._folder).pack(anchor='w', pady=6)
        self._rows = []

    def _dir(self, inv):
        return self.app.L.rr.target_dir(inv['target'])

    def refresh(self):
        inv = _active(self.app)
        self.msg.pack_forget()
        self.body.pack_forget()
        if not inv:
            self.msg.pack(anchor='w')
            return
        self.body.pack(fill='both', expand=True)
        self._rows = self.app.db.reports(inv['id'])
        _fill(self.tv, [(_day(r['ts']), r['tool'], os.path.basename(r['path'])) for r in self._rows])

    def _generate(self):
        inv = _active(self.app)
        if not inv:
            return
        fmt = self.fmt.get()
        folder = self._dir(inv)
        os.makedirs(folder, exist_ok=True)
        path = filedialog.asksaveasfilename(initialdir=folder, defaultextension='.' + fmt,
                                            initialfile=f"{time.strftime('%Y-%m-%d_%H-%M-%S')}_investigation.{fmt}")
        if not path:
            return
        app, inv_id = self.app, inv['id']
        secrets = app.secrets()
        tpl = next((k for k, v in exports.TEMPLATE_LABELS.items() if v == self.tpl.get()), 'complet')
        cfg, sent, note = None, None, ''
        if self.ai.get():
            cfg = settings.ai_config()
            if not assistant.enabled(cfg):
                note, cfg = ' Synthèse IA ignorée : assistant non configuré.', None
            else:
                sent = security.redact_all(app.db.export(inv_id), secrets)  # envoyé tel que montré
                if assistant.is_external(cfg) and not self._confirm_external(
                        cfg, assistant.payload_preview(cfg, analysis.SUMMARY_QUESTION, sent)):
                    note, cfg = ' Synthèse IA non envoyée (refus).', None
        self.gen.state(['disabled'])
        self.status.configure(text='Génération en cours…')

        def work():
            nonlocal note
            summary = ''
            try:
                if cfg:
                    try:
                        summary = analysis.summarize(cfg, sent)
                    except Exception as exc:  # noqa: BLE001 : le rapport reste généré sans synthèse
                        note = ' Synthèse IA indisponible : ' + security.redact(str(exc), secrets)[:200]
                exports.write(app.db.export(inv_id), fmt, path, secrets=secrets, template=tpl, ai_summary=summary)
                app.ui(done)
            except Exception as exc:  # noqa: BLE001 : toute erreur d'export est montrée
                app.ui(fail, security.redact(str(exc), secrets))

        def done():
            self.gen.state(['!disabled'])
            app.db.add_report(inv_id, f'Rapport {fmt.upper()}', path)
            app.db.event(inv_id, 'rapport', '', os.path.basename(path))
            self.status.configure(text=f'Rapport enregistré : {os.path.basename(path)}.{note}')
            _notify(app, f'Rapport généré : {os.path.basename(path)}', 'ok')
            if app.active == inv_id:
                self.refresh()
            app.L.open_path(path)

        def fail(text):
            self.gen.state(['!disabled'])
            self.status.configure(text='')
            messagebox.showerror('Rapport', text)
        threading.Thread(target=work, daemon=True).start()

    def _confirm_external(self, cfg, preview):
        """Même règle que l'assistant : texte exact montré, confirmation avant tout envoi externe."""
        ep = (cfg.get('endpoint') or '').strip() or assistant.PROVIDERS[cfg['provider']][1]
        host = urlparse(ep).hostname or ep
        return theme.text_dialog(self.app, 'Envoi vers un service externe',
                                 f"Le texte ci-dessous sera envoyé à {host} pour la synthèse IA. "
                                 "Les secrets de config.ini sont masqués. Continuer ?", preview)

    def _open(self, _e=None):
        sel = self.tv.selection()
        if sel:
            path = self._rows[self.tv.index(sel[0])]['path']
            if os.path.splitext(path)[1].lower() not in store.REPORT_EXT:
                messagebox.showwarning('Rapport', "Type de fichier non ouvert : " + os.path.basename(path))
            elif os.path.isfile(path):
                self.app.L.open_path(path)

    def _folder(self):
        inv = _active(self.app)
        if inv and os.path.isdir(self._dir(inv)):
            self.app.L.open_path(self._dir(inv))


class SettingsPage(_Page):
    ESSENTIAL = {('ai', 'provider'), ('ai', 'model')}

    def __init__(self, master, app):
        super().__init__(master, app, 'Paramètres')
        ttk.Label(self, text="Les clés sont enregistrées dans launcher/config.ini (local, jamais publié, "
                  "jamais dans la base).", style='Muted.TLabel').pack(anchor='w', pady=(0, 8))
        self.vars, self.state_lbl = {}, {}
        ttk.Label(self, text='Essentiel : assistant IA (facultatif)', style='H2.TLabel').pack(anchor='w', pady=(0, 2))
        essential, self.advanced = ttk.Frame(self), ttk.Frame(self)
        essential.pack(fill='x')
        for grid, fields in ((essential, [f for f in settings.FIELDS if f[:2] in self.ESSENTIAL]),
                             (self.advanced, [f for f in settings.FIELDS if f[:2] not in self.ESSENTIAL])):
            grid.columnconfigure(1, weight=1)
            for r, (sec, key, label, secret) in enumerate(fields):
                self._row(grid, r, sec, key, label, secret)
        ttk.Label(essential, text="anthropic = API Anthropic ; openai = API compatible OpenAI ; local = modèle local "
                  "(Ollama, http://localhost:11434/v1). Désactivé si vide. Tout envoi vers un service externe "
                  "est confirmé avant.", style='Muted.TLabel', wraplength=720, justify='left').grid(
                      row=9, column=0, columnspan=4, sticky='w', pady=(2, 0))
        self.adv_btn = ttk.Button(self, text='Avancé : clés API, adresses, dossiers (afficher)', command=self._toggle)
        self.adv_btn.pack(anchor='w', pady=(12, 4))
        bar = ttk.Frame(self)
        bar.pack(anchor='w', pady=10)
        ttk.Button(bar, text='Enregistrer', style='Accent.TButton', command=self._save).pack(side='left')
        self.status = ttk.Label(bar, text='', style='Muted.TLabel')
        self.status.pack(side='left', padx=10)
        ttk.Label(self, text='Journal et données', style='H2.TLabel').pack(anchor='w', pady=(14, 4))
        row = ttk.Frame(self)
        row.pack(anchor='w')
        ttk.Button(row, text='Ouvrir le dossier Data', command=lambda: app.L.open_path(store.DATA_DIR)).pack(side='left')
        ttk.Button(row, text='Ouvrir le journal', command=self._log).pack(side='left', padx=6)

    def _row(self, grid, r, sec, key, label, secret):
        ttk.Label(grid, text=label).grid(row=r, column=0, sticky='w', pady=3, padx=(0, 10))
        var = self.vars[sec, key] = tk.StringVar()
        if (sec, key) == ('ai', 'provider'):
            w = ttk.Combobox(grid, textvariable=var, state='readonly', values=['', 'anthropic', 'openai', 'local'])
        else:
            w = ttk.Entry(grid, textvariable=var, show='•' if secret else '')
        w.grid(row=r, column=1, sticky='ew', pady=3)
        if secret:
            lbl = self.state_lbl[sec, key] = ttk.Label(grid, text='', style='Muted.TLabel', width=14)
            lbl.grid(row=r, column=2, padx=6)
            ttk.Button(grid, text='Effacer', command=lambda s=sec, k=key: self._clear(s, k)).grid(row=r, column=3)

    def _toggle(self):
        """Niveau « Avancé » replié par défaut ; tous les champs restent accessibles."""
        if self.advanced.winfo_manager():
            self.advanced.pack_forget()
            self.adv_btn.configure(text='Avancé : clés API, adresses, dossiers (afficher)')
        else:
            self.advanced.pack(fill='x', after=self.adv_btn)
            self.adv_btn.configure(text='Avancé : clés API, adresses, dossiers (masquer)')

    def refresh(self):
        for (sec, key, _label, secret) in settings.FIELDS:
            if secret:
                self.vars[sec, key].set('')  # jamais la valeur courante
                self.state_lbl[sec, key].configure(text='renseignée' if settings.get(sec, key) else 'non renseignée')
            else:
                self.vars[sec, key].set(settings.get(sec, key))

    def _save(self):
        try:
            for sec, key, _label, secret in settings.FIELDS:
                new = self.vars[sec, key].get().strip()
                if (secret and new) or (not secret and new != settings.get(sec, key)):
                    settings.put(sec, key, new)
        except ValueError as exc:
            messagebox.showerror('Paramètres', str(exc))
            return
        self.refresh()
        self.status.configure(text='Enregistré')

    def _clear(self, sec, key):
        if messagebox.askyesno('Effacer', 'Effacer cette clé de config.ini ?', default='no'):
            try:
                settings.put(sec, key, '')
            except ValueError as exc:
                messagebox.showerror('Paramètres', str(exc))
            self.refresh()
            self.status.configure(text='Clé effacée')

    def _log(self):
        if os.path.isfile(self.app.L.LOG_FILE):
            self.app.L.open_path(self.app.L.LOG_FILE)
