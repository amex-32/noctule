"""Pages Enrichissement passif, Gestionnaire d'outils et Assistant IA."""
import datetime
import os
import shutil
import subprocess
import threading
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk
from urllib.parse import urlparse

import analysis
import assistant
import enrich
import security
import settings
import theme

ROOT_KIND = {'email': 'email', 'ip': 'ip', 'domain': 'domaine', 'url': 'url', 'address': 'adresse'}
NOCONSOLE = 0x08000000 if os.name == 'nt' else 0


def _alive(w):
    try:
        return bool(w.winfo_exists())
    except tk.TclError:
        return False


class EnrichPage(ttk.Frame):
    COLS = (('module', 'Module', 120), ('type', 'Type', 90), ('valeur', 'Valeur', 240),
            ('relation', 'Relation', 150), ('confiance', 'Confiance', 80), ('source', 'Source', 130),
            ('detail', 'Détail', 220))

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.target = None      # cible analysée
        self.mods = {}          # module -> BooleanVar
        self.running = False
        ttk.Label(self, text='Enrichissement passif', style='Title.TLabel').pack(anchor='w', padx=16, pady=(14, 4))
        ttk.Label(self, style='Muted.TLabel', wraplength=800, justify='left',
                  text="Interroge des services publics (DNS, registres, archives, certificats). "
                       "Aucun scan : seule la cible est envoyée au service choisi, après ta confirmation."
                  ).pack(anchor='w', padx=16)
        row = ttk.Frame(self)
        row.pack(fill='x', padx=16, pady=8)
        self.var = tk.StringVar()
        self.entry = ttk.Entry(row, textvariable=self.var)
        self.entry.pack(side='left', fill='x', expand=True)
        self.entry.bind('<Return>', lambda e: self.analyse())
        ttk.Button(row, text='Analyser', command=self.analyse).pack(side='left', padx=(8, 0))
        self.box = ttk.Frame(self)
        self.box.pack(fill='x', padx=16)
        bar = ttk.Frame(self)
        bar.pack(fill='x', padx=16, pady=6)
        self.run_btn = ttk.Button(bar, text='Lancer', style='Accent.TButton', command=self.launch, state='disabled')
        self.run_btn.pack(side='left')
        self.status = ttk.Label(bar, text='', style='Muted.TLabel')
        self.status.pack(side='left', padx=10)
        self.graph_btn = ttk.Button(bar, text='Voir le graphe', command=lambda: app.show('graph'))
        frame, self.tree = theme.scrolled(self, ttk.Treeview, columns=[c[0] for c in self.COLS],
                                          show='headings', height=10)
        for cid, label, w in self.COLS:
            self.tree.heading(cid, text=label)
            self.tree.column(cid, width=w, anchor='w')
        for conf, col in theme.CONF.items():
            self.tree.tag_configure(conf, foreground=col)
        self.tree.bind('<Double-1>', self.open_row)
        frame.pack(fill='both', expand=True, padx=16, pady=(0, 14))

    def refresh(self):
        if not self.var.get().strip() and self.app.active:
            inv = self.app.db.get(self.app.active)
            if inv:
                self.var.set(inv.get('target', ''))

    def analyse(self):
        for w in self.box.winfo_children():
            w.destroy()
        self.mods = {}
        self.run_btn.configure(state='disabled')
        t = self.var.get().strip()
        mods = enrich.modules_for(t) if t else []
        if not mods:
            ttk.Label(self.box, style='Muted.TLabel',
                      text='Cible invalide ou aucun module applicable.').pack(anchor='w')
            return
        self.target = t
        ttk.Label(self.box, style='Muted.TLabel', text=f'Type détecté : {enrich.kind_of(t)}').pack(anchor='w')
        for m in mods:
            info = enrich.MODULES[m]
            missing = bool(info['key']) and not settings.get(*info['key'])
            v = tk.BooleanVar(value=not missing)
            self.mods[m] = v
            r = ttk.Frame(self.box)
            r.pack(anchor='w')
            ttk.Checkbutton(r, text=info['label'], variable=v,
                            state='disabled' if missing else 'normal').pack(side='left')
            ttk.Label(r, style='Muted.TLabel',
                      text=f"  → {info['service']}" + ('  (clé requise, absente)' if missing else '')
                      ).pack(side='left')
        if not self.running:
            self.run_btn.configure(state='normal')

    def launch(self):
        if self.running or not self.target:
            return
        chosen = [m for m, v in self.mods.items() if v.get()]
        if not chosen:
            messagebox.showinfo('Enrichissement', 'Coche au moins un module.')
            return
        target = self.target
        services = '\n'.join(f"- {enrich.MODULES[m]['service']}" for m in chosen)
        if not messagebox.askyesno('Confirmer l\'envoi',
                                   f'Services qui seront contactés :\n{services}\n\nDonnée envoyée : {target}'):
            return
        inv = self.app.ensure_investigation(target, 'Enrichissement')
        if inv is None:
            return
        self.running = True
        self.run_btn.configure(state='disabled')
        self.graph_btn.pack_forget()
        self.tree.delete(*self.tree.get_children())
        threading.Thread(target=self._work, args=(inv, target, chosen), daemon=True).start()

    def _work(self, inv, target, chosen):
        app, total, added = self.app, len(chosen), 0
        root_kind = ROOT_KIND.get(enrich.kind_of(target), 'adresse')
        for i, m in enumerate(chosen, 1):
            info = enrich.MODULES[m]
            app.ui(self._set_status, f'{i}/{total} modules…')
            try:
                key = settings.get(*info['key']) if info['key'] else None
                found = enrich.run(m, target, key)
                app.ui(self._rows, info['label'], found)
                app.db.add_findings(inv, root_kind, target, found)
                app.db.event(inv, 'enrichissement', info['label'], f'{len(found)} résultat(s)')
                added += len(found)
            except Exception as e:  # EnrichError ou autre : on continue avec le module suivant
                msg = f"{info['label']} : " + security.redact(str(e), app.secrets())
                app.ui(self._error_row, msg)
                try:
                    app.db.event(inv, 'erreur', info['label'], msg)
                except Exception:
                    pass
        app.ui(self._done, added)

    def _set_status(self, text):
        if _alive(self):
            self.status.configure(text=text)

    def _rows(self, label, found):
        if not _alive(self):
            return
        for f in found:
            self.tree.insert('', 'end', tags=(f['confidence'],),
                             values=(label, f['kind'], f['value'], f['relation'], f['confidence'],
                                     f['source'], f.get('detail', '')))

    def _error_row(self, msg):
        if _alive(self):
            self.tree.insert('', 'end', values=(msg, '', '', '', '', '', ''))

    def _done(self, added):
        self.running = False
        if not _alive(self):
            return
        self.status.configure(text=f'Terminé : {added} résultat(s) ajoutés au graphe')
        self.run_btn.configure(state='normal' if self.mods else 'disabled')
        self.graph_btn.pack(side='left')

    def open_row(self, _e=None):
        sel = self.tree.selection()
        if sel:
            v = str(self.tree.set(sel[0], 'valeur'))
            if v.lower().startswith(('http://', 'https://')):
                webbrowser.open(v)


class ToolsPage(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.tools = [t for t in app.L.TOOLS if not t.get('all')]
        self.items = {}  # iid -> outil
        self.versions = {}  # iid -> version trouvée
        self.versions_started = False
        ttk.Label(self, text="Gestionnaire d'outils", style='Title.TLabel').pack(anchor='w', padx=16, pady=(14, 4))
        row = ttk.Frame(self)
        row.pack(fill='x', padx=16, pady=6)
        self.cat = tk.StringVar(value='Toutes')
        self.state = tk.StringVar(value='Tous')
        ttk.Combobox(row, textvariable=self.cat, state='readonly', width=18,
                     values=['Toutes'] + list(app.L.CATEGORIES)).pack(side='left')
        ttk.Combobox(row, textvariable=self.state, state='readonly', width=12,
                     values=['Tous', 'installé', 'absent', 'système', 'non trouvé']).pack(side='left', padx=6)
        self.summary = ttk.Label(row, text='', style='Muted.TLabel')
        self.summary.pack(side='left', padx=10)
        for v in (self.cat, self.state):
            v.trace_add('write', lambda *a: self.fill())
        cols = ('outil', 'cat', 'etat', 'version', 'lancement')
        frame, self.tree = theme.scrolled(self, ttk.Treeview, columns=cols, show='headings', height=14)
        for c, label, w in zip(cols, ('Outil', 'Catégorie', 'État', 'Version', 'Lancement'), (200, 130, 90, 150, 100)):
            self.tree.heading(c, text=label)
            self.tree.column(c, width=w, anchor='w')
        frame.pack(fill='both', expand=True, padx=16)
        bar = ttk.Frame(self)
        bar.pack(fill='x', padx=16, pady=8)
        ttk.Button(bar, text='Installer les dépendances', command=self.install).pack(side='left')
        ttk.Button(bar, text='Ouvrir le dossier', command=self.open_folder).pack(side='left', padx=6)
        ttk.Button(bar, text='Utiliser', command=self.use).pack(side='left')
        ttk.Label(self, style='Muted.TLabel', wraplength=800, justify='left',
                  text="Installer un outil absent : relancer l'installeur (Installer.cmd, install.sh). "
                       "Sonar ne lance jamais un outil sans ton clic.").pack(anchor='w', padx=16, pady=(0, 12))

    def _state(self, t):
        folder = self.app.L.tool_folder(t) if t.get('folder') else None
        if folder:
            return 'installé' if os.path.isdir(folder) else 'absent'
        cmd = t.get('cmd')
        if isinstance(cmd, list) and cmd and isinstance(cmd[0], str) and not cmd[0].startswith('{') \
                and shutil.which(cmd[0]):
            return 'système'
        return 'non trouvé'

    def refresh(self):
        self.fill()
        if not self.versions_started:
            self.versions_started = True
            todo = [(i, self.app.L.tool_folder(t)) for i, t in enumerate(self.tools)
                    if self._state(t) == 'installé']
            threading.Thread(target=self._versions, args=(todo,), daemon=True).start()

    def fill(self):
        self.tree.delete(*self.tree.get_children())
        self.items = {}
        cat, st, installed = self.cat.get(), self.state.get(), 0
        for i, t in enumerate(self.tools):
            state = self._state(t)
            installed += state == 'installé'
            if cat not in ('Toutes', t.get('cat')) or st not in ('Tous', state):
                continue
            mode = 'automatique' if t.get('input') else 'console' if t.get('console') else 'manuel'
            iid = str(i)
            self.items[iid] = t
            self.tree.insert('', 'end', iid=iid, values=(t.get('name', '?'), t.get('cat', ''), state,
                                                          self.versions.get(iid, ''), mode))
        self.summary.configure(text=f'{installed} installés / {len(self.tools)}')

    def _versions(self, todo):
        for i, folder in todo:
            v = '?'
            if os.path.isdir(os.path.join(folder, '.git')):
                try:
                    r = subprocess.run(['git', '-C', folder, 'log', '-1', '--format=%h %cs'], capture_output=True,
                                       text=True, timeout=10, creationflags=NOCONSOLE)
                    v = r.stdout.strip() or '?'
                except Exception:
                    pass
            self.app.ui(self._set_version, str(i), v)

    def _set_version(self, iid, v):
        self.versions[iid] = v
        if _alive(self) and self.tree.exists(iid):
            self.tree.set(iid, 'version', v)

    def _selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo('Outils', 'Choisis un outil dans la liste.')
            return None
        return self.items.get(sel[0])

    def install(self):
        t = self._selected()
        if not t:
            return
        cmd = self.app.L.install_command(t)
        if not cmd:
            messagebox.showinfo('Installer', 'Rien à installer automatiquement : voir README / install.ps1')
            return
        try:
            self.app.L.open_console(*cmd)
        except OSError as e:
            messagebox.showerror('Installer', str(e))

    def open_folder(self):
        t = self._selected()
        if not t:
            return
        folder = self.app.L.tool_folder(t) if t.get('folder') else None
        if folder and os.path.isdir(folder):
            self.app.L.open_path(folder)
        else:
            messagebox.showinfo('Dossier', "Cet outil n'a pas de dossier installé.")

    def use(self):
        t = self._selected()
        if t:
            self.app.search_category(t.get('cat'))


class AssistantPage(ttk.Frame):
    BANNER = 'Réponse générée automatiquement : les hypothèses doivent être vérifiées avant toute conclusion.'

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.answer = ''
        self.busy = False       # une seule opération longue à la fois (discussion, suggestions, lot)
        self.asked_inv = None
        self.history = []       # [{'role','content'}] de la discussion en cours (déjà masqués)
        self.sugs, self.sug_inv = [], None
        self.batch_rows = {}
        self.cancel = threading.Event()
        ttk.Label(self, text='Assistant IA', style='Title.TLabel').pack(anchor='w', padx=16, pady=(14, 4))
        top = ttk.Frame(self)
        top.pack(fill='x', padx=16)
        self.info = ttk.Label(top, style='Muted.TLabel')
        self.info.pack(side='left')
        self.choices = ttk.Frame(self)  # affiché seulement quand l'assistant est désactivé
        ttk.Button(self.choices, text='IA locale (recommandé, rien ne quitte ce PC)', style='Accent.TButton',
                   command=lambda: app.show('localai')).pack(anchor='w')
        ext = ttk.Frame(self.choices)
        ext.pack(anchor='w', pady=6)
        ttk.Button(ext, text='IA externe (Anthropic / OpenAI)', command=lambda: app.show('settings')).pack(side='left')
        ttk.Label(ext, text="  Attention : vos questions et les données jointes sont envoyées à un service tiers.",
                  style='Muted.TLabel').pack(side='left')
        ttk.Label(self.choices, text='Ou continuez sans IA : les corrélations (onglet Suggestions) fonctionnent '
                                     'sans assistant, le reste de Sonar aussi.', style='Muted.TLabel').pack(anchor='w')
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill='both', expand=True, padx=16, pady=(6, 14))
        self.t_chat, self.t_sug, self.t_batch = (ttk.Frame(self.nb) for _ in range(3))
        self.nb.add(self.t_chat, text='Discussion')
        self.nb.add(self.t_sug, text='Suggestions')
        self.nb.add(self.t_batch, text='Analyse par lots')
        self._build_chat(self.t_chat)
        self._build_sug(self.t_sug)
        self._build_batch(self.t_batch)

    # --- construction
    def _build_chat(self, p):
        self.q = tk.Text(p, height=5, wrap='word', font=self.app.fonts['base'])
        self.q.pack(fill='x', pady=8)
        self.attach = tk.BooleanVar(value=True)
        self.chk = ttk.Checkbutton(p, text="Joindre les données de l'investigation active", variable=self.attach)
        self.chk.pack(anchor='w')
        bar = ttk.Frame(p)
        bar.pack(fill='x', pady=6)
        self.send_btn = ttk.Button(bar, text='Envoyer', style='Accent.TButton', command=self.send)
        self.send_btn.pack(side='left')
        ttk.Button(bar, text='Effacer', command=self.clear).pack(side='left', padx=6)
        ttk.Button(bar, text='Nouvelle discussion', command=self.new_chat).pack(side='left')
        self.notes_btn = ttk.Button(bar, text='Ajouter aux notes', command=self.to_notes, state='disabled')
        self.notes_btn.pack(side='left', padx=6)
        self.status = ttk.Label(bar, text='', style='Muted.TLabel')
        self.status.pack(side='left', padx=10)
        frame, self.out = theme.scrolled(p, tk.Text, wrap='word', height=12, state='disabled',
                                         font=self.app.fonts['base'])
        frame.pack(fill='both', expand=True)

    def _build_sug(self, p):
        ttk.Label(p, text="Les suggestions ne sont ajoutées au graphe qu'après votre validation.",
                  style='Muted.TLabel').pack(anchor='w', pady=(8, 4))
        bar = ttk.Frame(p)
        bar.pack(fill='x', pady=4)
        self.corr_btn = ttk.Button(bar, text='Corrélations', style='Accent.TButton', command=self.correlations)
        self.corr_btn.pack(side='left')
        self.ai_btn = ttk.Button(bar, text='Suggestions IA', command=self.ai_suggest)
        self.ai_btn.pack(side='left', padx=6)
        self.add_btn = ttk.Button(bar, text='Ajouter la sélection au graphe', command=self.add_selection)
        self.add_btn.pack(side='left')
        ttk.Button(bar, text='Ignorer', command=self.ignore).pack(side='left', padx=6)
        self.sug_status = ttk.Label(bar, text='', style='Muted.TLabel')
        self.sug_status.pack(side='left', padx=10)
        cols = (('type', 'Type', 70), ('element', 'Élément', 300), ('confiance', 'Confiance', 80),
                ('raison', 'Raison', 330), ('source', 'Source', 110))
        frame, self.sug_tree = theme.scrolled(p, ttk.Treeview, columns=[c[0] for c in cols], show='headings',
                                              selectmode='extended', height=12)
        for c, label, w in cols:
            self.sug_tree.heading(c, text=label)
            self.sug_tree.column(c, width=w, anchor='w')
        for c, color in theme.CONF.items():
            self.sug_tree.tag_configure(c, foreground=color)
        frame.pack(fill='both', expand=True, pady=(4, 0))

    def _build_batch(self, p):
        ttk.Label(p, text='Investigations à analyser (sélection multiple) :', style='Muted.TLabel').pack(
            anchor='w', pady=(8, 4))
        frame, self.inv_tree = theme.scrolled(p, ttk.Treeview, columns=('name', 'target'), show='headings',
                                              selectmode='extended', height=5)
        for c, label, w in (('name', 'Investigation', 320), ('target', 'Cible', 260)):
            self.inv_tree.heading(c, text=label)
            self.inv_tree.column(c, width=w, anchor='w')
        frame.pack(fill='x')
        bar = ttk.Frame(p)
        bar.pack(fill='x', pady=6)
        self.summary = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text='Inclure une synthèse IA', variable=self.summary).pack(side='left')
        self.run_btn = ttk.Button(bar, text='Lancer', style='Accent.TButton', command=self.run_batch)
        self.run_btn.pack(side='left', padx=8)
        ttk.Button(bar, text='Annuler', command=self.cancel.set).pack(side='left')
        self.bar = ttk.Progressbar(bar, length=180, mode='determinate')
        self.bar.pack(side='left', padx=10)
        self.batch_status = ttk.Label(bar, text='', style='Muted.TLabel')
        self.batch_status.pack(side='left')
        frame, self.res_tree = theme.scrolled(p, ttk.Treeview, columns=('name', 'n', 'state'), show='headings',
                                              selectmode='browse', height=5)
        for c, label, w in (('name', 'Investigation', 320), ('n', 'Suggestions', 90), ('state', 'État', 200)):
            self.res_tree.heading(c, text=label)
            self.res_tree.column(c, width=w, anchor='w')
        frame.pack(fill='x', pady=(4, 0))
        self.res_tree.bind('<<TreeviewSelect>>', lambda e: self._show_row())
        bar2 = ttk.Frame(p)
        bar2.pack(fill='x', pady=4)
        self.send_sug_btn = ttk.Button(bar2, text='Envoyer vers Suggestions', command=self.to_suggestions)
        self.send_sug_btn.pack(side='left')
        frame, self.res_out = theme.scrolled(p, tk.Text, wrap='word', height=8, state='disabled',
                                             font=self.app.fonts['base'])
        frame.pack(fill='both', expand=True)

    def refresh(self):
        cfg = settings.ai_config()
        if not assistant.enabled(cfg):
            self.info.configure(text="Assistant désactivé. Choisissez comment l'utiliser :")
            self.choices.pack(fill='x', padx=16, pady=(6, 0), before=self.nb)
        else:
            label, _, default = assistant.PROVIDERS[cfg['provider']]
            where = 'externe' if assistant.is_external(cfg) else 'local'
            self.info.configure(text=f"Fournisseur : {label} · modèle {cfg['model'] or default} · {where}")
            self.choices.pack_forget()
        has = bool(self.app.active and self.app.db.get(self.app.active))
        self.chk.configure(state='normal' if has else 'disabled')
        self.inv_tree.delete(*self.inv_tree.get_children())
        for r in self.app.db.search(''):
            self.inv_tree.insert('', 'end', iid=r['id'], values=(r['name'], r['target']))

    # --- discussion
    def clear(self):
        self.q.delete('1.0', 'end')
        self._show('')
        self.answer = ''
        self.notes_btn.configure(state='disabled')
        self.status.configure(text='')

    def new_chat(self):
        self.history = []
        self.clear()

    def _show(self, text):
        self.out.configure(state='normal')
        self.out.delete('1.0', 'end')
        self.out.insert('1.0', text)
        self.out.configure(state='disabled')

    def _confirm_external(self, cfg, preview, intro=None):
        """Montre le texte exact et demande confirmation si le service est externe ; True si on peut envoyer."""
        if not assistant.is_external(cfg):
            return True
        ep = (cfg.get('endpoint') or '').strip() or assistant.PROVIDERS[cfg['provider']][1]
        host = urlparse(ep).hostname or ep
        preview = security.redact(preview, self.app.secrets())
        return theme.text_dialog(self.app, 'Envoi vers un service externe',
                                 f"{intro or 'Le texte ci-dessous sera envoyé'} à {host}. "
                                 "Les secrets de config.ini sont masqués. Continuer ?", preview)

    def send(self):
        if self.busy:
            return
        question = self.q.get('1.0', 'end').strip()
        if not question:
            return
        cfg = settings.ai_config()
        if not assistant.enabled(cfg):
            messagebox.showinfo('Assistant IA', 'Assistant désactivé : configure un fournisseur dans Paramètres.')
            return
        app, secrets = self.app, self.app.secrets()
        active = app.active if app.active and app.db.get(app.active) else None
        data = None
        if self.attach.get() and active:
            data = security.redact_all(app.db.export(active), secrets)
        question = security.redact(question, secrets)
        # re-masqué avec les secrets actuels : une clé ajoutée depuis le tour précédent ne part pas en clair
        hist = [{'role': m['role'], 'content': security.redact(m['content'], secrets)} for m in self.history]
        if not self._confirm_external(cfg, assistant.payload_preview(cfg, question, data, hist)):
            return
        self.busy = True
        self.asked_inv = active
        self.send_btn.configure(state='disabled')
        self.notes_btn.configure(state='disabled')
        self.status.configure(text='Analyse en cours…')
        threading.Thread(target=self._work, args=(cfg, question, data, active, hist), daemon=True).start()

    def _work(self, cfg, question, data, active, hist):
        app = self.app
        try:
            res = assistant.ask(cfg, question, data, history=hist)
            app.ui(self._ok, cfg, question, res, active, data)
        except assistant.AssistantError as e:
            app.ui(self._fail, security.redact(str(e), app.secrets()))
        except Exception as e:
            app.ui(self._fail, security.redact(f'Erreur inattendue : {e}', app.secrets()))

    def _end(self):
        self.busy = False
        if _alive(self):
            self.send_btn.configure(state='normal')
            self.status.configure(text='')

    def _ok(self, cfg, question, res, active, data=None):
        self._end()
        if not _alive(self):
            return
        self.answer = security.redact(res, self.app.secrets())
        self.history += [{'role': 'user', 'content': question}, {'role': 'assistant', 'content': self.answer}]
        self.history = self.history[-assistant.HISTORY_MAX:]
        text = f'{self.BANNER}\n\n{self.answer}'
        _, sources = analysis.cite(self.answer, data)
        if sources:
            text += '\n\nSources citées :\n' + '\n'.join(
                f'- [E{i}] {k} : {v} (source : {s})' if k else f'- [E{i}] source inconnue' for i, k, v, s in sources)
        self._show(text)
        self.notes_btn.configure(state='normal' if active else 'disabled')
        if active:
            try:
                self.app.db.event(active, 'assistant', cfg['provider'], 'Question : ' + question[:120])
            except Exception:
                pass

    def _fail(self, msg):
        self._end()
        if _alive(self):
            messagebox.showerror('Assistant IA', msg)

    def to_notes(self):
        inv = self.asked_inv
        row = self.app.db.get(inv) if inv else None
        if not row or not self.answer:
            return
        if not messagebox.askyesno('Notes', "Ajouter cette réponse aux notes de l'investigation ?"):
            return
        stamp = datetime.date.today().isoformat()
        notes = (row.get('notes') or '').rstrip()
        self.app.db.update(inv, notes=(notes + '\n\n' if notes else '') + f'[Assistant {stamp}]\n{self.answer}')

    # --- opérations longues en thread (une à la fois)
    def _start(self, fn, done, status):
        if self.busy:
            messagebox.showinfo('Assistant IA', 'Une opération est déjà en cours.')
            return
        self.busy = True
        status.configure(text='En cours…')

        def run():
            try:
                res = fn()
            except (assistant.AssistantError, analysis.AnalysisError) as e:
                self.app.ui(self._op_fail, security.redact(str(e), self.app.secrets()), status)
            except Exception as e:
                self.app.ui(self._op_fail, security.redact(f'Erreur inattendue : {e}', self.app.secrets()), status)
            else:
                self.app.ui(self._op_done, done, res, status)
        threading.Thread(target=run, daemon=True).start()

    def _op_done(self, done, res, status):
        self._end()
        if _alive(self):
            status.configure(text='')
            done(res)

    def _op_fail(self, msg, status):
        self._end()
        if _alive(self):
            status.configure(text='')
            messagebox.showerror('Assistant IA', msg)

    # --- onglet Suggestions
    def _active(self):
        inv = self.app.active
        if not (inv and self.app.db.get(inv)):
            messagebox.showinfo('Suggestions', "Choisissez d'abord une investigation active.")
            return None
        return inv

    def _set_sugs(self, inv, sugs):
        self.sug_inv, self.sugs = inv, list(sugs)
        self.sug_tree.delete(*self.sug_tree.get_children())
        for i, s in enumerate(self.sugs):
            el = (f"{s['kind']} : {s['value']}" if s['type'] == 'entity'
                  else f"{s['src_value']} --{s['relation']}--> {s['dst_value']}")
            self.sug_tree.insert('', 'end', iid=str(i), tags=(s['confidence'],), values=(
                'entité' if s['type'] == 'entity' else 'lien', el, s['confidence'], s['reason'], s['source']))
        self.sug_status.configure(text=f'{len(self.sugs)} suggestion(s)')

    def correlations(self):
        inv = self._active()
        if inv:  # calcul local : aucune donnée n'est envoyée, l'IA n'est pas requise
            self._start(lambda: analysis.correlate(self.app.db.export(inv)),
                        lambda r: self._set_sugs(inv, r), self.sug_status)

    def ai_suggest(self):
        cfg = settings.ai_config()
        if not assistant.enabled(cfg):
            messagebox.showinfo('Assistant IA', "Assistant désactivé : seules les corrélations sont disponibles.")
            return
        inv = self._active()
        if not inv or self.busy:
            return
        data = security.redact_all(self.app.db.export(inv), self.app.secrets())
        if not self._confirm_external(cfg, assistant.payload_preview(cfg, analysis.AI_QUESTION, data)):
            return
        self._start(lambda: analysis.ai_suggestions(cfg, data), lambda r: self._set_sugs(inv, r), self.sug_status)

    def _selected(self):
        return [int(i) for i in self.sug_tree.selection()]

    def add_selection(self):
        idx = self._selected()
        if not idx or not self.sug_inv or not self.app.db.get(self.sug_inv):
            return
        # figé avant le dialogue modal : une opération qui se termine pendant ce dialogue remplace self.sugs
        inv, chosen = self.sug_inv, [self.sugs[i] for i in idx]
        name = self.app.db.get(inv)['name']
        if not messagebox.askyesno('Graphe', f"Ajouter {len(idx)} élément(s) au graphe de « {name} » ?"):
            return
        n = analysis.apply(self.app.db, inv, chosen)
        self.app.db.event(inv, 'analyse', 'suggestions', f'{n} élément(s) ajouté(s) au graphe')
        if self.sug_inv == inv:
            self._set_sugs(inv, [s for s in self.sugs if not any(s is c for c in chosen)])
        self.sug_status.configure(text=f'{n} ajouté(s) au graphe · {len(self.sugs)} restante(s)')

    def ignore(self):
        idx = self._selected()
        if idx:
            self._set_sugs(self.sug_inv, [s for i, s in enumerate(self.sugs) if i not in idx])

    # --- onglet Analyse par lots
    def run_batch(self):
        ids = list(self.inv_tree.selection())
        if not ids or self.busy:
            return
        cfg, sent = None, {}
        if self.summary.get():
            cfg = settings.ai_config()
            if not assistant.enabled(cfg):
                messagebox.showinfo('Assistant IA', "Assistant désactivé : décochez la synthèse IA.")
                return
            secrets = self.app.secrets()
            if assistant.is_external(cfg):  # une seule confirmation pour tout le lot
                parts = []
                for i in ids:
                    d = sent[i] = security.redact_all(self.app.db.export(i), secrets)  # envoyé tel que montré
                    parts.append(f"=== {d['investigation'].get('name', i)} ===\n"
                                 + assistant.payload_preview(cfg, analysis.SUMMARY_QUESTION, d))
                if not self._confirm_external(cfg, '\n\n'.join(parts),
                                              f"Les {len(ids)} investigation(s) ci-dessous seront envoyées"):
                    return
        secrets = self.app.secrets()
        self.cancel.clear()
        self.bar.configure(maximum=len(ids), value=0)
        self.res_tree.delete(*self.res_tree.get_children())
        self.batch_rows = {}

        def progress(i, n, name):
            self.app.ui(self._progress, i, n, name)
        self._start(lambda: analysis.batch(self.app.db, ids, cfg, progress, self.cancel,
                                           redact=lambda d: security.redact_all(d, secrets), sent=sent),
                    self._batch_done, self.batch_status)

    def _progress(self, i, n, name):
        if _alive(self):
            self.bar.configure(value=i)
            self.batch_status.configure(text=f'{i}/{n} : {name}')

    def _batch_done(self, rows):
        secrets = self.app.secrets()
        for r in rows:
            r['summary'] = security.redact(r['summary'], secrets) if r['summary'] else r['summary']
            self.batch_rows[r['inv_id']] = r
            state = security.redact(r['error'], secrets) if r['error'] else ('terminé' + (' + synthèse' if r['summary'] else ''))
            self.res_tree.insert('', 'end', iid=r['inv_id'], values=(r['name'], len(r['suggestions']), state))
        self.batch_status.configure(text='annulé' if self.cancel.is_set() else 'terminé')

    def _show_row(self):
        sel = self.res_tree.selection()
        r = self.batch_rows.get(sel[0]) if sel else None
        txt = ''
        if r:
            txt = r['error'] or (f"{len(r['suggestions'])} suggestion(s).\n\n" + (r['summary'] or '(pas de synthèse)'))
        self.res_out.configure(state='normal')
        self.res_out.delete('1.0', 'end')
        self.res_out.insert('1.0', txt)
        self.res_out.configure(state='disabled')

    def to_suggestions(self):
        sel = self.res_tree.selection()
        r = self.batch_rows.get(sel[0]) if sel else None
        if r and self.app.db.get(r['inv_id']):
            self._set_sugs(r['inv_id'], r['suggestions'])
            self.nb.select(self.t_sug)
