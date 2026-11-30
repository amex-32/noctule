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
        self.busy = False
        self.asked_inv = None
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
        ttk.Label(self.choices, text='Ou continuez sans IA : le reste de Sonar fonctionne normalement.',
                  style='Muted.TLabel').pack(anchor='w')
        self.q = tk.Text(self, height=5, wrap='word', font=app.fonts['base'])
        self.q.pack(fill='x', padx=16, pady=8)
        self.attach = tk.BooleanVar(value=True)
        self.chk = ttk.Checkbutton(self, text="Joindre les données de l'investigation active", variable=self.attach)
        self.chk.pack(anchor='w', padx=16)
        bar = ttk.Frame(self)
        bar.pack(fill='x', padx=16, pady=6)
        self.send_btn = ttk.Button(bar, text='Envoyer', style='Accent.TButton', command=self.send)
        self.send_btn.pack(side='left')
        ttk.Button(bar, text='Effacer', command=self.clear).pack(side='left', padx=6)
        self.notes_btn = ttk.Button(bar, text='Ajouter aux notes', command=self.to_notes, state='disabled')
        self.notes_btn.pack(side='left')
        self.status = ttk.Label(bar, text='', style='Muted.TLabel')
        self.status.pack(side='left', padx=10)
        frame, self.out = theme.scrolled(self, tk.Text, wrap='word', height=12, state='disabled',
                                         font=app.fonts['base'])
        frame.pack(fill='both', expand=True, padx=16, pady=(0, 14))

    def refresh(self):
        cfg = settings.ai_config()
        if not assistant.enabled(cfg):
            self.info.configure(text="Assistant désactivé. Choisissez comment l'utiliser :")
            self.choices.pack(fill='x', padx=16, pady=(6, 0), before=self.q)
        else:
            label, _, default = assistant.PROVIDERS[cfg['provider']]
            where = 'externe' if assistant.is_external(cfg) else 'local'
            self.info.configure(text=f"Fournisseur : {label} · modèle {cfg['model'] or default} · {where}")
            self.choices.pack_forget()
        has = bool(self.app.active and self.app.db.get(self.app.active))
        self.chk.configure(state='normal' if has else 'disabled')

    def clear(self):
        self.q.delete('1.0', 'end')
        self._show('')
        self.answer = ''
        self.notes_btn.configure(state='disabled')
        self.status.configure(text='')

    def _show(self, text):
        self.out.configure(state='normal')
        self.out.delete('1.0', 'end')
        self.out.insert('1.0', text)
        self.out.configure(state='disabled')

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
        if assistant.is_external(cfg):
            ep = (cfg.get('endpoint') or '').strip() or assistant.PROVIDERS[cfg['provider']][1]
            host = urlparse(ep).hostname or ep
            preview = security.redact(assistant.payload_preview(cfg, question, data), secrets)
            if not theme.text_dialog(app, 'Envoi vers un service externe',
                                     f"Le texte ci-dessous sera envoyé à {host}. "
                                     "Les secrets de config.ini sont masqués. Continuer ?", preview):
                return
        self.busy = True
        self.asked_inv = active
        self.send_btn.configure(state='disabled')
        self.notes_btn.configure(state='disabled')
        self.status.configure(text='Analyse en cours…')
        threading.Thread(target=self._work, args=(cfg, question, data, active), daemon=True).start()

    def _work(self, cfg, question, data, active):
        app = self.app
        try:
            res = assistant.ask(cfg, question, data)
            app.ui(self._ok, cfg, question, res, active)
        except assistant.AssistantError as e:
            app.ui(self._fail, security.redact(str(e), app.secrets()))
        except Exception as e:
            app.ui(self._fail, security.redact(f'Erreur inattendue : {e}', app.secrets()))

    def _end(self):
        self.busy = False
        if _alive(self):
            self.send_btn.configure(state='normal')
            self.status.configure(text='')

    def _ok(self, cfg, question, res, active):
        self._end()
        if not _alive(self):
            return
        self.answer = security.redact(res, self.app.secrets())
        self._show(f'{self.BANNER}\n\n{self.answer}')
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
