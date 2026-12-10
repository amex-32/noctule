"""Pages Enrichissement passif, Gestionnaire d'outils et Assistant IA."""
import datetime
import json
import os
import shutil
import subprocess
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk
from urllib.parse import urlparse

import agent
import analysis
import assistant
import enrich
import fileinfo
import local_ai
import mdview
import plugins
import security
import settings
import theme
from i18n import tr

ROOT_KIND = {'email': 'email', 'ip': 'ip', 'domain': 'domaine', 'url': 'url', 'address': 'adresse',
             'username': 'pseudo', 'phone': 'téléphone', 'crypto': 'crypto'}
NOCONSOLE = 0x08000000 if os.name == 'nt' else 0


def _alive(w):
    try:
        return bool(w.winfo_exists())
    except tk.TclError:
        return False


class EnrichPage(ttk.Frame):
    COLS = (('module', tr('Module'), 120), ('type', tr('Type'), 90), ('valeur', tr('Valeur'), 240),
            ('relation', tr('Relation'), 150), ('confiance', tr('Confiance'), 80), ('source', tr('Source'), 130),
            ('detail', tr('Détail'), 220))

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.target = None      # cible analysée
        self._inv_id = None     # investigation dont la cible est préremplie
        self.mods = {}          # module -> BooleanVar
        self.running = False
        ttk.Label(self, text=tr('Enrichissement passif'), style='Title.TLabel').pack(anchor='w', padx=16, pady=(16, 4))
        ttk.Label(self, style='Muted.TLabel', wraplength=800, justify='left',
                  text=tr("Interroge des services publics (DNS, registres, archives, certificats). "
                       "Aucun scan : seule la cible est envoyée au service choisi, après votre confirmation.")
                  ).pack(anchor='w', padx=16)
        row = ttk.Frame(self)
        row.pack(fill='x', padx=16, pady=8)
        self.var = tk.StringVar()
        self.entry = ttk.Entry(row, textvariable=self.var)
        self.entry.pack(side='left', fill='x', expand=True)
        self.entry.bind('<Return>', lambda e: self.analyse())
        theme.hint(self.entry, tr("Cible à analyser, ex. : exemple.com, 93.184.216.34, jean@exemple.com, "
                                  "https://exemple.com/page, jdoe42"))
        ttk.Button(row, text=tr('Analyser'), command=self.analyse).pack(side='left', padx=(8, 0))
        self.box = ttk.Frame(self)
        self.box.pack(fill='x', padx=16)
        bar = ttk.Frame(self)
        bar.pack(fill='x', padx=16, pady=8)
        self.run_btn = ttk.Button(bar, text=tr('Lancer'), style='Accent.TButton', command=self.launch, state='disabled')
        self.run_btn.pack(side='left')
        self.status = ttk.Label(bar, text='', style='Muted.TLabel')
        self.status.pack(side='left', padx=12)
        self.graph_btn = ttk.Button(bar, text=tr('Voir le graphe'), command=lambda: app.show('graph'))
        self.pivot_box = ttk.Frame(self)  # « Chercher aussi » : valeurs trouvées à relancer en un clic
        self.pivot_box.pack(fill='x', padx=16)
        frame, self.tree = theme.scrolled(self, ttk.Treeview, columns=[c[0] for c in self.COLS],
                                          show='headings', height=10)
        for cid, label, w in self.COLS:
            self.tree.heading(cid, text=label, anchor='w')
            self.tree.column(cid, width=w, anchor='w')
        for conf, col in theme.CONF.items():
            self.tree.tag_configure(conf, foreground=col)
        self.tree.tag_configure('vide', foreground=theme.C['muted'])
        self.tree.tag_configure('erreur', foreground=theme.C['danger'])
        self.tree.bind('<Double-1>', self.open_row)
        theme.copyable(self.tree, 'valeur')
        frame.pack(fill='both', expand=True, padx=16, pady=(0, 4))
        # mentions exigées par les conditions des services (HIBP : CC BY 4.0 avec lien ; OSM ; ipinfo)
        ttk.Label(self, text=tr("Sources : Have I Been Pwned (haveibeenpwned.com, CC BY 4.0) · Shodan · ipinfo.io · © les contributeurs d'OpenStreetMap · crt.sh · Internet Archive · URLScan · AlienVault OTX"), style='Muted.TLabel', wraplength=800,
                  justify='left').pack(anchor='w', padx=16, pady=(0, 12))

    def refresh(self):
        inv = self.app.db.get(self.app.active) if self.app.active else None
        inv_id = inv['id'] if inv else None
        if inv and (inv_id != self._inv_id or not self.var.get().strip()):  # autre investigation : sa cible
            self.var.set(inv.get('target', ''))
        self._inv_id = inv_id

    def analyse(self):
        for w in self.box.winfo_children():
            w.destroy()
        self.mods = {}
        self.run_btn.configure(state='disabled')
        t = self.var.get().strip()
        mods = enrich.modules_for(t) if t else []
        if not mods:
            ttk.Label(self.box, style='Muted.TLabel',
                      text=tr('Cible invalide ou aucun module applicable.')).pack(anchor='w')
            return
        self.target = t
        ttk.Label(self.box, style='Muted.TLabel', text=tr('Type détecté : {v}', v=enrich.kind_label(enrich.kind_of(t)))).pack(anchor='w')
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
                      text=tr('  → {v}', v=enrich.service_of(m, t)) + (tr('  (clé requise, absente)') if missing else '')
                      ).pack(side='left')
            if missing:
                ttk.Button(r, text=tr('Ajouter la clé dans Paramètres'),
                           command=lambda k=info['key']: self.open_key_settings(k)).pack(side='left', padx=8)
        if not self.running:
            self.run_btn.configure(state='normal')

    def open_key_settings(self, key):
        """Page Paramètres ; section Avancé dépliée si la clé n'est pas dans l'Essentiel."""
        self.app.show('settings')
        page = self.app.pages.get('settings')
        if page is not None and key not in page.ESSENTIAL:
            page.show_advanced()

    def launch(self):
        if self.running or not self.target:
            return
        chosen = [m for m, v in self.mods.items() if v.get()]
        if not chosen:
            messagebox.showinfo(tr('Enrichissement'), tr('Cochez au moins un module.'))
            return
        target = self.target
        services = '\n'.join(f"- {enrich.service_of(m, target)}" for m in chosen)
        text = tr("Services qui seront contactés :\n{services}\n\nDonnée envoyée : {target}\n\nEn lançant, vous acceptez les conditions d'utilisation de ces services (liens dans Paramètres et docs/LEGAL.md).", services=services, target=target)
        new = self.app.db.by_target(target) is None  # investigation à créer : cadre légal et envoi, une seule question
        if new:
            text = self.app.L.CONSENT.format(target) + '\n\n' + text
        if not messagebox.askyesno(tr('Cadre légal et envoi') if new else tr("Confirmer l'envoi"), text):
            return
        inv = self.app.ensure_investigation(target, 'Enrichissement', confirmed=new)
        if inv is None:
            return
        self.running = True
        self.run_btn.configure(state='disabled')
        self.graph_btn.pack_forget()
        for w in self.pivot_box.winfo_children():
            w.destroy()
        self.tree.delete(*self.tree.get_children())
        threading.Thread(target=self._work, args=(inv, target, chosen), daemon=True).start()

    def _work(self, inv, target, chosen):
        app, total, added, allf = self.app, len(chosen), 0, []
        root_kind = ROOT_KIND.get(enrich.kind_of(target), 'adresse')
        keys = {m: settings.get(*enrich.MODULES[m]['key']) for m in chosen if enrich.MODULES[m]['key']}
        cache = os.path.join(os.path.dirname(app.db.path), 'enrich_cache.db')
        app.ui(self._set_status, tr('0/{total} modules…', total=total))
        # modules en parallèle ; la base n'est écrite que depuis ce thread, l'interface via app.ui
        for i, (m, found, cached, err) in enumerate(enrich.run_many(chosen, target, keys, cache=cache), 1):
            info = enrich.MODULES[m]
            app.ui(self._set_status, tr('{i}/{total} modules…', i=i, total=total))
            label = info['label']
            try:
                if err is not None:
                    raise enrich.EnrichError(err)
                app.ui(self._rows, label, found)
                app.db.add_findings(inv, root_kind, target, found)
                note = f'{len(found)} résultat(s)' if found else 'rien trouvé'
                app.db.event(inv, 'enrichissement', label, note + (' (cache)' if cached else ''))
                state = tr('{n} résultat(s)', n=len(found)) if found else tr('Rien trouvé')
                app.ui(self._status_row, label, state + (tr(' (cache, moins de 24 h)') if cached else ''),
                       'trouvé' if found else 'vide')
                added += len(found)
                allf += found
            except Exception as e:  # EnrichError ou autre : on continue avec le module suivant
                msg = security.redact(str(e), app.secrets())
                app.ui(self._status_row, label, msg, 'erreur')
                try:
                    app.db.event(inv, 'erreur', label, f'{label} : {msg}')
                except Exception:
                    pass
        extra = []
        try:  # liens évidents entre catégories (email -> domaine, url -> hôte)
            extra = enrich.derive(allf, target)
            if extra:
                app.ui(self._rows, tr('Liens dérivés'), extra)
                app.db.add_findings(inv, root_kind, target, extra)
                added += len(extra)
        except Exception:
            pass
        app.ui(self._done, added, enrich.pivots(extra + allf, target))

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

    def _status_row(self, label, text, kind):
        """Une ligne d'état par module (trouvé, rien trouvé, erreur ou délai dépassé), comme le « status » d'OSINT Industries."""
        if _alive(self):
            self.tree.insert('', 'end', tags=(kind,), values=(label, tr('état'), text, '', '', '', ''))

    def _done(self, added, more=()):
        self.running = False
        if not _alive(self):
            return
        self.status.configure(text=tr('Terminé : {added} résultat(s) ajoutés au graphe', added=added))
        getattr(self.app, 'notify', lambda *a: None)(tr('Enrichissement terminé : {added} résultat(s)', added=added), 'ok')
        self.run_btn.configure(state='normal' if self.mods else 'disabled')
        self.graph_btn.pack(side='left')
        if more:
            ttk.Label(self.pivot_box, text=tr('Chercher aussi :'), style='Muted.TLabel').pack(side='left')
            for v in more:
                ttk.Button(self.pivot_box, text=v, command=lambda v=v: self.pivot(v)).pack(side='left', padx=(6, 0))

    def pivot(self, value):
        """Prépare une nouvelle analyse sur la valeur ; rien n'est envoyé avant « Lancer » et la confirmation."""
        self.var.set(value)
        self.analyse()

    def open_row(self, _e=None):
        sel = self.tree.selection()
        if sel:
            v = str(self.tree.set(sel[0], 'valeur'))
            if v.lower().startswith(('http://', 'https://')):
                webbrowser.open(v)


class FilePage(ttk.Frame):
    """Métadonnées d'un fichier local (fileinfo) ; liens vers des sites d'analyse où l'utilisateur dépose lui-même."""
    COLS = EnrichPage.COLS[1:]
    # (libellé, adresse) : pages d'envoi ; Noctule n'y transmet rien, l'utilisateur dépose le fichier s'il le veut
    SITES = (('Aperisolve', 'https://www.aperisolve.com/'), ('compress-or-die', 'https://compress-or-die.com/analyze'),
             ('isGenAI', 'https://isgenai.com/ai-image-detector'), ('Google Lens', 'https://lens.google.com/'),
             ('Yandex Images', 'https://yandex.com/images/'), ('Bing Visual Search', 'https://www.bing.com/visualsearch'),
             ('TinEye', 'https://tineye.com/'))

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.path, self.found = None, []
        ttk.Label(self, text=tr('Fichier / image'), style='Title.TLabel').pack(anchor='w', padx=16, pady=(16, 4))
        ttk.Label(self, style='Muted.TLabel', wraplength=800, justify='left',
                  text=tr("Lit les métadonnées d'un fichier de votre ordinateur : photo (appareil, date, position GPS, "
                          "image générée par IA), PDF, Word, Excel, PowerPoint, OpenDocument. Rien n'est envoyé.")
                  ).pack(anchor='w', padx=16)
        row = ttk.Frame(self)
        row.pack(fill='x', padx=16, pady=8)
        ttk.Button(row, text=tr('Choisir un fichier…'), style='Accent.TButton', command=self.choose).pack(side='left')
        self.name = ttk.Label(row, text='', style='Muted.TLabel')
        self.name.pack(side='left', padx=12)
        bar = ttk.Frame(self)
        bar.pack(fill='x', padx=16, pady=(0, 8))
        self.add_btn = ttk.Button(bar, text=tr("Ajouter à l'investigation"), command=self.add, state='disabled')
        self.add_btn.pack(side='left')
        self.map_btn = ttk.Button(bar, text=tr('Voir sur la carte'), command=self.open_map)
        self.geo_btn = ttk.Button(bar, text=tr('Cartes et satellites'), command=self.open_geo)
        self.status = ttk.Label(bar, text='', style='Muted.TLabel')
        self.status.pack(side='right')
        frame, self.tree = theme.scrolled(self, ttk.Treeview, columns=[c[0] for c in self.COLS],
                                          show='headings', height=10)
        for cid, label, w in self.COLS:
            self.tree.heading(cid, text=label, anchor='w')
            self.tree.column(cid, width=w, anchor='w')
        for conf, col in theme.CONF.items():
            self.tree.tag_configure(conf, foreground=col)
        theme.copyable(self.tree, 'valeur')
        frame.pack(fill='both', expand=True, padx=16, pady=(0, 4))
        ttk.Label(self, text=tr('Analyse en ligne'), style='H2.TLabel').pack(anchor='w', padx=16, pady=(8, 0))
        ttk.Label(self, style='Muted.TLabel', wraplength=800, justify='left',
                  text=tr("Ces sites reçoivent le fichier que vous y déposez vous-même : à éviter pour un fichier sensible.")
                  ).pack(anchor='w', padx=16)
        links = ttk.Frame(self)
        links.pack(anchor='w', padx=16, pady=(4, 12))
        for label, url in self.SITES:
            ttk.Button(links, text=label, command=lambda u=url: webbrowser.open(u)).pack(side='left', padx=(0, 6))

    def choose(self):
        path = filedialog.askopenfilename(title=tr('Choisir un fichier'), filetypes=[
            (tr('Images, PDF, documents'), ' '.join('*' + e for e in fileinfo.IMAGE_EXT + ('.pdf',) + fileinfo.OFFICE_EXT)),
            (tr('Tous les fichiers'), '*')])
        if path:
            self.load(path)

    def load(self, path):
        self.path, self.found = path, []
        self.name.configure(text=os.path.basename(path))
        self.tree.delete(*self.tree.get_children())
        self.add_btn.configure(state='disabled')
        self.map_btn.pack_forget()
        self.geo_btn.pack_forget()
        self.status.configure(text=tr('Lecture…'))
        threading.Thread(target=self._work, args=(path,), daemon=True).start()  # empreinte d'un gros fichier : pas sur le fil Tk

    def _work(self, path):
        try:
            found, err = fileinfo.analyse(path), None
        except Exception as e:  # quoi qu'il arrive, _done réaffiche la page (sinon « Lecture… » sans fin)
            found, err = [], str(e) if isinstance(e, (OSError, ValueError)) else f'Fichier illisible ({type(e).__name__})'
        self.app.ui(self._done, path, found, err)

    def _done(self, path, found, err):
        if not _alive(self) or path != self.path:
            return
        if err:
            self.status.configure(text=tr('Erreur : {e}', e=err))
            return
        self.found = found
        for f in found:
            self.tree.insert('', 'end', tags=(f['confidence'],), values=(f['kind'], f['value'], f['relation'],
                                                                         f['confidence'], f['source'], f['detail']))
        meta = len(found) - 2  # empreinte et format sont toujours là
        self.status.configure(text=tr('{n} métadonnée(s) trouvée(s)', n=meta) if meta > 0
                              else tr('Aucune métadonnée (fichier nettoyé ?)'))
        self.add_btn.configure(state='normal')
        if fileinfo.coords(found):
            self.map_btn.pack(side='left', padx=(8, 0))
            self.geo_btn.pack(side='left', padx=(8, 0))

    def open_geo(self):
        """Page Enrichissement sur les coordonnées : Street View, Google Earth, satellites (module « liens »)."""
        c = fileinfo.coords(self.found)
        if c:
            self.app.show('enrich')
            page = self.app.pages['enrich']
            page.var.set(f'{c[0]:.6f}, {c[1]:.6f}')
            page.analyse()

    def open_map(self):
        c = fileinfo.coords(self.found)
        if c:
            webbrowser.open(f'https://www.openstreetmap.org/?mlat={c[0]}&mlon={c[1]}#map=16/{c[0]}/{c[1]}')

    def add(self):
        """Résultats dans l'investigation active (sinon une investigation au nom du fichier, après confirmation)."""
        if not self.found:
            return
        name = os.path.basename(self.path)  # seul le nom est gardé, jamais le chemin complet
        inv = self.app.active or self.app.ensure_investigation(name, 'Fichier')
        if inv is None:
            return
        self.app.db.add_findings(inv, 'fichier', name, self.found)
        self.app.db.event(inv, 'fichier', 'Métadonnées', f'{len(self.found)} résultat(s) : {name}')
        self.add_btn.configure(state='disabled')
        getattr(self.app, 'notify', lambda *a: None)(tr("Ajouté à l'investigation : {n} résultat(s)", n=len(self.found)), 'ok')


class ToolsPage(ttk.Frame):
    """Outils intégrés et plugins (manifestes JSON dans noctule/plugins, voir docs/plugins.md)."""
    STATES = ['Tous', 'installé', 'absent', 'système', 'non trouvé', 'désactivé', 'non approuvé', 'invalide']

    def __init__(self, master, app, plugins_dir=None, tools_dir=None):
        super().__init__(master)
        self.app = app
        self.pdir, self.tdir = plugins_dir, tools_dir  # None = dossiers de l'application (tests : dossiers temporaires)
        self.rows = {}  # iid -> ligne {key, name, cat, tool, rec}
        self.versions = {}  # iid -> version trouvée
        self.versions_started = False
        self.proc = None  # installation / mise à jour en cours
        self.cat_entries = []  # catalogue affiché : [{'manifest', 'example'}]
        ttk.Label(self, text=tr("Gestionnaire d'outils"), style='Title.TLabel').pack(anchor='w', padx=16, pady=(16, 4))
        row = ttk.Frame(self)
        row.pack(fill='x', padx=16, pady=8)
        self.cat = tk.StringVar(value=tr('Toutes'))
        self.state = tk.StringVar(value=tr('Tous'))
        ttk.Combobox(row, textvariable=self.cat, state='readonly', width=18,
                     values=[tr('Toutes')] + [tr(c) for c in app.L.CATEGORIES]).pack(side='left')
        ttk.Combobox(row, textvariable=self.state, state='readonly', width=12,
                     values=[tr(x) for x in self.STATES]).pack(side='left', padx=8)
        self.summary = ttk.Label(row, text='', style='Muted.TLabel')
        self.summary.pack(side='left', padx=12)
        for v in (self.cat, self.state):
            v.trace_add('write', lambda *a: self.fill())
        cols = ('outil', 'cat', 'source', 'etat', 'version', 'lancement', 'derniere')
        frame, self.tree = theme.scrolled(self, ttk.Treeview, columns=cols, show='headings', height=12)
        for c, label, w in zip(cols, (tr('Outil'), tr('Catégorie'), tr('Source'), tr('État'), tr('Version'), tr('Lancement'), tr('Dernière exécution')),
                               (170, 110, 70, 100, 110, 90, 150)):
            self.tree.heading(c, text=label, anchor='w')
            self.tree.column(c, width=w, anchor='w')
        frame.pack(fill='both', expand=True, padx=16)
        self.tree.bind('<<TreeviewSelect>>', lambda e: self._buttons())
        bar = ttk.Frame(self)
        bar.pack(fill='x', padx=16, pady=(8, 0))
        self.btn = {}
        for key, label, cmd in (('install', tr('Installer'), self.install), ('update', tr('Mettre à jour'), self.update),
                                ('check', tr('Vérifier'), self.check), ('toggle', tr('Désactiver'), self.toggle),
                                ('approve', tr('Approuver'), self.approve), ('last', tr('Dernière exécution'), self.last_run)):
            self.btn[key] = ttk.Button(bar, text=label, command=cmd)
            self.btn[key].pack(side='left', padx=(0, 8))
        bar2 = ttk.Frame(self)
        bar2.pack(fill='x', padx=16, pady=4)
        for label, cmd in ((tr('Ajouter depuis GitHub…'), self.add_github), (tr('Ajouter un plugin…'), self.add_plugin),
                           (tr('Tutoriel'), self.open_tutorial), (tr('Catalogue…'), self.open_catalog),
                           (tr('Ouvrir le dossier'), self.open_folder), (tr('Utiliser'), self.use)):
            ttk.Button(bar2, text=label, command=cmd).pack(side='left', padx=(0, 8))
        self.cancel_btn = ttk.Button(bar2, text=tr('Annuler'), command=self.cancel, state='disabled')
        self.cancel_btn.pack(side='left')
        frame, self.out = theme.scrolled(self, tk.Text, height=6, wrap='none', font=app.fonts['mono'], state='disabled')
        frame.pack(fill='x', padx=16, pady=4)
        ttk.Label(self, style='Muted.TLabel', wraplength=800, justify='left',
                  text=tr("Un plugin n'est lançable qu'après approbation (manifeste lu et accepté) et s'il est activé. "
                       "Noctule ne lance jamais un outil sans votre clic.")).pack(anchor='w', padx=16, pady=(0, 12))

    # --- données
    def _rows(self):
        L = self.app.L
        rows = [{'key': t['name'], 'name': t['name'], 'cat': t.get('cat', ''), 'tool': t, 'rec': None}
                for t in L.TOOLS if not t.get('all') and not t.get('plugin')]
        builtin = {r['key'] for r in rows}
        for rec in plugins.load_all(L.INPUTS, self.pdir, reserved=builtin):
            m = rec['manifest']  # id d'un outil intégré : ligne distincte, marquée invalide
            rows.append({'key': 'plugin:' + rec['id'] if rec['id'] in builtin else rec['id'], 'name': m['name'] if m else rec['id'], 'cat': m['category'] if m else '',
                         'tool': plugins.to_tool(m) if m else None, 'rec': rec})
        return rows

    def _folder(self, r):
        if r['rec']:
            return plugins.tool_dir(r['rec']['manifest'], self.tdir) if r['rec']['manifest'] else None
        t = r['tool']
        return self.app.L.tool_folder(t) if t.get('folder') else None

    def _state(self, r, st):
        """Texte de la colonne État."""
        rec = r['rec']
        if rec and not rec['manifest']:
            return 'invalide'
        if not plugins.is_enabled(st, r['key']):
            return 'désactivé'
        if rec:
            if not plugins.is_approved(st, rec):
                return 'non approuvé'
            return 'installé' if plugins.check(rec['manifest'], self.tdir)['installed'] else 'absent'
        t = r['tool']
        folder = self._folder(r)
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
            todo = [(iid, self._folder(r)) for iid, r in self.rows.items()
                    if r['tool'] and self._folder(r) and os.path.isdir(self._folder(r))]
            threading.Thread(target=self._versions, args=(todo,), daemon=True).start()

    def fill(self):
        sel = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        self.rows = {}
        # listes déroulantes affichées traduites ; la logique garde les valeurs françaises
        cat = {tr(c): c for c in self.app.L.CATEGORIES}.get(self.cat.get(), self.cat.get())
        want = {tr(x): x for x in self.STATES}.get(self.state.get(), self.state.get())
        installed, st, total = 0, plugins.load_state(self.pdir), 0
        for r in self._rows():
            state = self._state(r, st)
            total += 1
            installed += state == 'installé'
            if cat not in ('Toutes', tr('Toutes'), r['cat']) or want not in ('Tous', state):
                continue
            t, rec = r['tool'], r['rec']
            mode = '' if not t else tr('automatique') if t.get('input') else tr('console') if t.get('console') else tr('manuel')
            last = st.get(r['key'], {}).get('last_run')
            last = tr('{v} (code {v2})', v=str(last.get('date', ''))[:16].replace('T', ' '), v2=last.get('rc')) if isinstance(last, dict) else ''
            version = self.versions.get(r['key']) or (rec['manifest']['version'] if rec and rec['manifest'] else '')
            self.rows[r['key']] = r
            self.tree.insert('', 'end', iid=r['key'], values=(r['name'], tr(r['cat']), tr('plugin') if rec else tr('intégré'),
                                                               tr(state), version, mode, last))
        self.summary.configure(text=tr('{installed} installés / {total}', installed=installed, total=total))
        keep = [i for i in sel if i in self.rows]
        if keep:
            self.tree.selection_set(keep)
        self._buttons()

    def _versions(self, todo):
        for iid, folder in todo:
            v = '?'
            if os.path.isdir(os.path.join(folder, '.git')):
                try:
                    r = subprocess.run(['git', '-C', folder, 'log', '-1', '--format=%h %cs'], capture_output=True,
                                       text=True, timeout=10, creationflags=NOCONSOLE)
                    v = r.stdout.strip() or '?'
                except Exception:
                    pass
            self.app.ui(self._set_version, iid, v)

    def _set_version(self, iid, v):
        self.versions[iid] = v
        if _alive(self) and self.tree.exists(iid):
            self.tree.set(iid, 'version', v)

    def _selected(self, quiet=False):
        sel = self.tree.selection()
        if not sel or sel[0] not in self.rows:
            if not quiet:
                messagebox.showinfo(tr('Outils'), tr('Choisissez un outil dans la liste.'))
            return None
        return self.rows[sel[0]]

    def _buttons(self):
        """Active les boutons selon la ligne choisie (et l'absence d'installation en cours)."""
        r = self._selected(quiet=True)
        rec, busy = (r['rec'] if r else None), self.proc is not None
        ok = bool(rec and rec['manifest'])
        st = plugins.load_state(self.pdir)
        approved = ok and plugins.is_approved(st, rec)
        builtin_install = bool(r and not rec and self.app.L.install_command(r['tool']))

        def on(cond):
            return ['!disabled'] if cond else ['disabled']
        self.btn['install'].state(on(not busy and (approved or builtin_install)))
        self.btn['update'].state(on(approved and not busy))
        self.btn['check'].state(on(ok))
        self.btn['approve'].state(on(ok))
        self.btn['toggle'].state(on(r))
        self.btn['toggle'].configure(text=tr('Activer') if r and not plugins.is_enabled(st, r['key']) else tr('Désactiver'))
        self.btn['last'].state(on(r))
        self.cancel_btn.state(on(busy))

    def _dialog(self, title, intro, text, ok=None, cancel=tr('Fermer')):
        return theme.text_dialog(self.winfo_toplevel(), title, intro, text, ok=ok, cancel=cancel)

    def _changed(self):
        """État modifié : recharge les plugins actifs du lanceur et la liste de recherche."""
        if self.pdir is None:
            self.app.L.reload_plugin_tools()
            refresh = getattr(self.app, 'refresh_tools', None)
            if refresh:
                refresh()
        self.fill()

    # --- actions sur un outil
    def toggle(self):
        r = self._selected()
        if r:
            enabled = plugins.is_enabled(plugins.load_state(self.pdir), r['key'])
            plugins.update_state(r['key'], self.pdir, enabled=not enabled)
            self._changed()

    def approve(self):
        r = self._selected()
        if not r or not r['rec'] or not r['rec']['manifest']:
            return
        rec = r['rec']
        m = rec['manifest']
        text = (tr("{v}\n\nCommande lancée (dossier de travail : Tools/{v2}) :\n  {v3}\n\nConditions d'utilisation :\n{v4}\n\nEmpreinte sha256 du manifeste : {v5}", v=json.dumps(m, ensure_ascii=False, indent=2), v2=m.get('folder', ''), v3=' '.join(m['cmd']), v4=m.get('terms') or '(aucune indiquée)', v5=rec['sha256']))
        if self._dialog(tr('Approuver « {v} »', v=m['name']),
                        tr("Lisez le manifeste : une fois approuvé, ce plugin lance cette commande sur votre machine. "
                        "Toute modification du fichier demandera une nouvelle approbation."),
                        text, ok='Approuver', cancel='Annuler'):
            plugins.approve(rec, self.pdir)
            self._changed()

    def check(self):
        r = self._selected()
        if not r or not r['rec'] or not r['rec']['manifest']:
            return
        c = plugins.check(r['rec']['manifest'], self.tdir)
        lines = [tr('Installé : {v}', v='oui' if c['installed'] else 'non'),
                 tr('Modules Python manquants : ') + (', '.join(c['missing_python']) or 'aucun'),
                 tr('Programmes manquants : ') + (', '.join(c['missing_binaries']) or 'aucun')]
        messagebox.showinfo(tr('Vérifier'), '\n'.join(lines))

    def last_run(self):
        r = self._selected()
        if not r:
            return
        e = plugins.load_state(self.pdir).get(r['key'], {})
        last = e.get('last_run') if isinstance(e.get('last_run'), dict) else {}
        text = (tr('Date : {v}\nCode retour : {v2}\nRapport : {v3}\n\nDernière erreur :\n{v4}', v=last.get('date', '-'), v2=last.get('rc', '-'), v3=last.get('report') or '-', v4=e.get('last_error') or '(aucune)'))
        if r['rec'] and r['rec']['errors']:
            text += tr('\n\nErreurs du manifeste :\n') + '\n'.join(r['rec']['errors'])
        self._dialog(r['name'], tr('Dernière exécution'), text)

    def install(self):
        r = self._selected()
        if not r:
            return
        if not r['rec']:  # outil intégré : comportement d'origine (console)
            cmd = self.app.L.install_command(r['tool'])
            if not cmd:
                messagebox.showinfo(tr('Installer'), tr('Rien à installer automatiquement : voir README / install.ps1'))
                return
            try:
                self.app.L.open_console(*cmd)
            except OSError as e:
                messagebox.showerror(tr('Installer'), str(e))
            return
        self._plan(tr('Installer'), r, plugins.install_plan)

    def update(self):
        r = self._selected()
        if r and r['rec']:
            self._plan(tr('Mettre à jour'), r, plugins.update_plan)

    def _plan(self, title, r, planner):
        if self.proc is not None or not r['rec']['manifest']:
            return
        m = r['rec']['manifest']
        if not plugins.is_approved(plugins.load_state(self.pdir), r['rec']):
            messagebox.showinfo(title, tr("Approuvez d'abord le plugin."))
            return
        try:
            args, cwd = planner(m, self.tdir, self.app.L.PYTHON)
        except ValueError as e:
            messagebox.showinfo(title, str(e))
            return
        if not messagebox.askyesno(title, tr('Lancer cette commande ?\n\n{v}\n\nDossier de travail : {cwd}', v=subprocess.list2cmdline(args), cwd=cwd)):
            return
        self._append(None)
        self._append(f'$ {subprocess.list2cmdline(args)}')
        self.proc = 'starting'
        self._buttons()
        threading.Thread(target=self._exec, args=(args, cwd), daemon=True).start()

    def _exec(self, args, cwd):
        secrets, rc = [], -1
        try:
            secrets = self.app.secrets()
            os.makedirs(cwd, exist_ok=True)
            p = subprocess.Popen(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                 text=True, encoding='utf-8', errors='replace', **security.popen_group_kwargs())
            self.proc = p
            for line in p.stdout:
                self.app.ui(self._append, security.redact(line.rstrip('\r\n'), secrets))
            rc = p.wait()
        except Exception as e:  # toujours rendre la main à l'interface (sinon boutons bloqués)
            self.app.ui(self._append, security.redact(tr('Impossible de lancer {v} : {e}', v=args[0], e=e), secrets))
        self.app.ui(self._exec_done, rc)

    def _exec_done(self, rc):
        self.proc = None
        if _alive(self):
            self._append(tr('Terminé (code {rc}).', rc=rc))
            self.fill()

    def cancel(self):
        if self.proc not in (None, 'starting'):
            security.kill_tree(self.proc, grace=1)

    def _append(self, line):
        """Ajoute une ligne à la zone de sortie ; None efface."""
        if not _alive(self):
            return
        self.out.configure(state='normal')
        if line is None:
            self.out.delete('1.0', 'end')
        else:
            self.out.insert('end', line + '\n')
            self.out.see('end')
        self.out.configure(state='disabled')

    def open_folder(self):
        r = self._selected()
        if not r:
            return
        folder = self._folder(r)
        if folder and os.path.isdir(folder):
            self.app.L.open_path(folder)
        else:
            messagebox.showinfo(tr('Dossier'), tr("Cet outil n'a pas de dossier installé."))

    def use(self):
        r = self._selected()
        if r and r['cat']:
            self.app.search_category(r['cat'])

    # --- ajout et catalogue
    def add_plugin(self):
        path = filedialog.askopenfilename(title=tr('Manifeste de plugin'), filetypes=[('Manifeste JSON', '*.json')])
        if path:
            self.add_file(path)

    def add_file(self, path):
        try:
            try:
                rec = plugins.add_from_file(path, self.app.L.INPUTS, self.pdir)
            except ValueError as e:
                if 'existe déjà' not in str(e) or not messagebox.askyesno(
                        tr('Ajouter'), tr('{e}\nLe remplacer ? Il devra être approuvé de nouveau.', e=e)):
                    raise
                rec = plugins.add_from_file(path, self.app.L.INPUTS, self.pdir, overwrite=True)
        except ValueError as e:
            messagebox.showerror(tr('Ajouter un plugin'), str(e))
            return
        messagebox.showinfo(tr('Ajouter un plugin'), tr("« {v} » ajouté, non approuvé : approuvez-le pour l'utiliser.", v=rec['id']))
        self._changed()

    def add_github(self):
        """Formulaire : dépôt, nom, section, type de saisie, commande -> manifeste « git » non approuvé.
        Rien n'est téléchargé ici : « Installer » clone le dépôt après approbation et confirmation."""
        L = self.app.L
        top = tk.Toplevel(self.winfo_toplevel())
        top.title(tr('Ajouter un outil depuis GitHub'))
        top.transient(self.winfo_toplevel())
        top.configure(bg=theme.C['bg'])
        body = ttk.Frame(top, padding=16)
        body.pack(fill='both', expand=True)
        body.columnconfigure(1, weight=1)
        cats = {tr(c): c for c in L.CATEGORIES}  # libellé affiché -> catégorie enregistrée
        kinds = {L.INPUTS[k][0]: k for k in L.INPUTS}
        v = {k: tk.StringVar(value=d) for k, d in (('url', ''), ('name', ''), ('cat', tr('Pseudo')),
                                                    ('kind', L.INPUTS['pseudo'][0]), ('cmd', 'python main.py {target}'),
                                                    ('desc', ''))}
        rows = ((tr('Adresse du dépôt'), ttk.Entry(body, textvariable=v['url'], width=56), 'https://github.com/propriétaire/projet'),
                (tr('Nom affiché'), ttk.Entry(body, textvariable=v['name']), tr('vide = nom du dépôt')),
                (tr('Section'), ttk.Combobox(body, textvariable=v['cat'], values=list(cats)), tr('une section existante ou un nouveau nom')),
                (tr('Type de saisie'), ttk.Combobox(body, textvariable=v['kind'], values=list(kinds), state='readonly'), ''),
                (tr('Commande'), ttk.Entry(body, textvariable=v['cmd'], font=self.app.fonts['mono']),
                 tr('{target} = la cible saisie ; {outdir} = dossier du rapport. Chemins avec « / ».')),
                (tr('Description'), ttk.Entry(body, textvariable=v['desc']), tr('facultatif')))
        for r, (label, widget, help_) in enumerate(rows):
            ttk.Label(body, text=label).grid(row=2 * r, column=0, sticky='w', padx=(0, 12), pady=(8, 0))
            widget.grid(row=2 * r, column=1, sticky='ew', pady=(8, 0))
            if help_:
                ttk.Label(body, text=help_, style='Muted.TLabel').grid(row=2 * r + 1, column=1, sticky='w')
        ttk.Label(body, style='Muted.TLabel', wraplength=520, justify='left',
                  text=tr("L'outil est ajouté non approuvé : rien n'est téléchargé ni lancé. Ensuite, dans la liste : "
                          "Approuver, puis Installer (clone du dépôt dans Tools/).")).grid(
            row=2 * len(rows), column=0, columnspan=2, sticky='w', pady=(12, 0))
        bar = ttk.Frame(body)
        bar.grid(row=2 * len(rows) + 1, column=0, columnspan=2, sticky='e', pady=(12, 0))

        def submit():
            cat = v['cat'].get().strip()
            try:
                m = plugins.manifest_from_repo(v['url'].get(), v['name'].get(), cats.get(cat, cat),
                                               kinds.get(v['kind'].get(), ''), v['cmd'].get(), L.INPUTS, v['desc'].get())
            except ValueError as e:
                messagebox.showerror(tr('Ajouter un outil'), str(e), parent=top)
                return
            top.destroy()
            self.add_entry({'manifest': m}, title=tr('Ajouter un outil'))

        ttk.Button(bar, text=tr('Tutoriel'), command=self.open_tutorial).pack(side='left', padx=(0, 8))
        ttk.Button(bar, text=tr('Annuler'), command=top.destroy).pack(side='left', padx=(0, 8))
        ttk.Button(bar, text=tr('Ajouter'), style='Accent.TButton', command=submit).pack(side='left')
        rows[0][1].focus_set()
        top.fields, top.submit = v, submit  # pour les tests
        return top

    def open_tutorial(self):
        """Affiche docs/ajouter-un-outil.md (anglais : docs/en/add-a-tool.md) dans une fenêtre."""
        from i18n import language
        docs = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs')
        path = os.path.join(docs, 'en', 'add-a-tool.md') if language() == 'en' else os.path.join(docs, 'ajouter-un-outil.md')
        try:
            with open(path, encoding='utf-8') as f:
                text = f.read()
        except OSError as e:
            messagebox.showerror(tr('Tutoriel'), str(e))
            return None
        top = tk.Toplevel(self.winfo_toplevel())
        top.title(tr('Tutoriel : ajouter un outil'))
        top.geometry('760x600')
        frame, out = theme.scrolled(top, tk.Text, wrap='word', state='disabled', font=self.app.fonts['base'],
                                    padx=12, pady=8)
        mdview.setup(out, self.app.fonts, theme.C)
        mdview.render(out, text)
        frame.pack(fill='both', expand=True)
        return top

    def add_entry(self, entry, title=None):
        """Écrit un manifeste (catalogue ou formulaire GitHub) dans plugins/ (non approuvé)."""
        title = title or tr('Catalogue')
        m = entry['manifest']
        try:
            try:
                plugins.write_manifest(m, self.pdir)
            except ValueError as e:
                if not messagebox.askyesno(title, tr('{e}\nLe remplacer ? Il devra être approuvé de nouveau.', e=e)):
                    return
                plugins.write_manifest(m, self.pdir, overwrite=True)
        except OSError as e:
            messagebox.showerror(title, str(e))
            return
        messagebox.showinfo(title, tr("« {v} » ajouté, non approuvé : approuvez-le pour l'utiliser.", v=m['id']))
        self._changed()

    def open_catalog(self):
        self.cat_entries = plugins.local_catalog(self.app.L.INPUTS, self.pdir)
        top = tk.Toplevel(self.winfo_toplevel())
        top.title(tr('Catalogue de plugins'))
        top.geometry('700x420')
        top.transient(self.winfo_toplevel())
        ttk.Label(top, wraplength=660, justify='left', style='Muted.TLabel',
                  text=tr("Ajouter écrit seulement le manifeste, non approuvé. Rien n'est téléchargé ni lancé.")).pack(
            anchor='w', padx=12, pady=8)
        frame, tree = theme.scrolled(top, ttk.Treeview, columns=('n', 'v', 'c', 'd'), show='headings', height=10)
        for c, label, w in zip('nvcd', (tr('Plugin'), tr('Version'), tr('Catégorie'), tr('Description')), (170, 70, 100, 330)):
            tree.heading(c, text=label, anchor='w')
            tree.column(c, width=w, anchor='w')
        frame.pack(fill='both', expand=True, padx=12)
        status = ttk.Label(top, style='Muted.TLabel')
        status.pack(anchor='w', padx=12, pady=4)

        def show():
            tree.delete(*tree.get_children())
            for i, e in enumerate(self.cat_entries):
                m = e['manifest']
                tree.insert('', 'end', iid=str(i), values=(m['name'] + (tr(' [exemple]') if e['example'] else ''),
                                                           m['version'], m['category'], m.get('description', '')))

        def add():
            if tree.selection():
                self.add_entry(self.cat_entries[int(tree.selection()[0])])

        def remote():
            url = settings.get('plugins', 'catalog_url')
            if not url:
                messagebox.showinfo(tr('Catalogue'), tr("Aucune adresse : renseignez-la dans Paramètres "
                                                 "(Plugins : adresse du catalogue)."))
            elif messagebox.askyesno(tr('Catalogue'), tr('Télécharger le catalogue depuis cette adresse ?\n\n{url}', url=url)):
                status.configure(text=tr('Téléchargement...'))
                threading.Thread(target=self._fetch, args=(url, show, status), daemon=True).start()
        bar = ttk.Frame(top)
        bar.pack(anchor='e', padx=12, pady=8)
        ttk.Button(bar, text=tr('Fermer'), command=top.destroy).pack(side='right', padx=4)
        ttk.Button(bar, text=tr('Télécharger le catalogue distant…'), command=remote).pack(side='right', padx=4)
        ttk.Button(bar, text=tr('Ajouter (non approuvé)'), style='Accent.TButton', command=add).pack(side='right', padx=4)
        show()
        return top

    def _fetch(self, url, show, status):
        try:
            entries = plugins.fetch_catalog(url, self.app.L.INPUTS)
        except ValueError as e:
            self.app.ui(self._fetched, None, str(e), show, status)
        else:
            self.app.ui(self._fetched, entries, '', show, status)

    def _fetched(self, entries, error, show, status):
        try:
            if entries is None:
                status.configure(text=error)
            else:
                self.cat_entries = entries
                show()
                status.configure(text=tr('{v} plugin(s) valides dans le catalogue distant.', v=len(entries)))
        except tk.TclError:  # fenêtre fermée pendant le téléchargement
            pass


class AssistantPage(ttk.Frame):
    BANNER = tr('Réponse générée automatiquement : les hypothèses doivent être vérifiées avant toute conclusion.')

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
        ttk.Label(self, text=tr('Assistant IA'), style='Title.TLabel').pack(anchor='w', padx=16, pady=(16, 4))
        top = ttk.Frame(self)
        top.pack(fill='x', padx=16)
        self.info = ttk.Label(top, style='Muted.TLabel')
        self.info.pack(side='left')
        self.choices = ttk.Frame(self)  # affiché seulement quand l'assistant est désactivé
        ttk.Button(self.choices, text=tr('IA locale (recommandé, rien ne quitte ce PC)'), style='Accent.TButton',
                   command=lambda: app.show('localai')).pack(anchor='w')
        ext = ttk.Frame(self.choices)
        ext.pack(anchor='w', pady=8)
        ttk.Button(ext, text=tr('IA externe (Anthropic / OpenAI)'), command=lambda: app.show('settings')).pack(side='left')
        ttk.Label(ext, text=tr("  Attention : vos questions et les données jointes sont envoyées à un service tiers."),
                  style='Muted.TLabel').pack(side='left')
        ttk.Label(self.choices, text=tr('Ou continuez sans IA : les corrélations (onglet Suggestions) fonctionnent '
                                     'sans assistant, le reste de Noctule aussi.'), style='Muted.TLabel').pack(anchor='w')
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill='both', expand=True, padx=16, pady=(8, 16))
        self.t_chat, self.t_sug, self.t_batch = (ttk.Frame(self.nb) for _ in range(3))
        self.nb.add(self.t_chat, text=tr('Discussion'))
        self.nb.add(self.t_sug, text=tr('Suggestions'))
        self.nb.add(self.t_batch, text=tr('Analyse par lots'))
        self._build_chat(self.t_chat)
        self._build_sug(self.t_sug)
        self._build_batch(self.t_batch)

    # --- construction
    def _build_chat(self, p):
        sel = ttk.Frame(p)
        sel.pack(fill='x', pady=(8, 0))
        ttk.Label(sel, text=tr('Investigation')).pack(side='left')
        self.inv_var, self.inv_ids = tk.StringVar(), {}
        self.inv_cb = ttk.Combobox(sel, textvariable=self.inv_var, state='readonly', width=34)
        self.inv_cb.pack(side='left', padx=(8, 16))
        self.inv_cb.bind('<<ComboboxSelected>>', lambda e: self._pick_inv())
        ttk.Label(sel, text=tr('Modèle')).pack(side='left')
        self.model_var = tk.StringVar()
        self.model_cb = ttk.Combobox(sel, textvariable=self.model_var, width=28)
        self.model_cb.pack(side='left', padx=8)
        self.model_cb.bind('<<ComboboxSelected>>', lambda e: self._save_model())
        self.model_cb.bind('<Return>', lambda e: self._save_model())
        self.model_cb.bind('<FocusOut>', lambda e: self._save_model())  # nom tapé à la main : gardé sans Entrée
        self.model_note = ttk.Label(p, text='', style='Muted.TLabel', wraplength=760, justify='left')
        self.model_note.pack(anchor='w')
        self.need_inv = ttk.Label(p, text=tr('Sélectionnez une investigation pour lancer la discussion'),
                                  foreground=theme.C['danger'])
        self.q = tk.Text(p, height=5, wrap='word', font=self.app.fonts['base'])
        self.q.pack(fill='x', pady=8)
        theme.hint(self.q, tr("Posez une question sur l'investigation sélectionnée, ex. : quels comptes semblent "
                              "liés à cet e-mail ?"))
        self.attach = tk.BooleanVar(value=True)
        self.chk = ttk.Checkbutton(p, text=tr("Joindre les données de l'investigation active"), variable=self.attach)
        self.chk.pack(anchor='w')
        self.use_tools = tk.BooleanVar(value=True)
        self.tools_chk = ttk.Checkbutton(p, variable=self.use_tools, text=tr(
            "Laisser l'IA lancer les outils installés pour vérifier (recherches passives, IA locale uniquement)"))
        self.tools_chk.pack(anchor='w')
        if hasattr(self.app, 'L') and not os.path.isfile(self.app.L.find_tor()):  # sans Tor, recherches et pages de l'IA en accès direct
            def tor_install():
                try:
                    self.status.configure(text=self.app.L.install_tor())
                except OSError as e:
                    self.status.configure(text=str(e))
            ttk.Button(p, text=tr('Installer Tor (recherches web anonymes)'), command=tor_install).pack(anchor='w', pady=(4, 0))
        self._ex_frame = ttk.Frame(p)
        self._ex_frame.pack(fill='x', pady=(8, 0))
        for ex in self._examples():
            lab = tk.Label(self._ex_frame, text='• ' + ex, cursor='hand2', bg=theme.C['bg'],
                           fg=theme.C['link'], font=self.app.fonts['base'])
            lab.pack(anchor='w')
            lab.bind('<Button-1>', lambda _e, t=ex: self._fill(t))
        bar = ttk.Frame(p)
        bar.pack(fill='x', pady=8)
        self.send_btn = ttk.Button(bar, text=tr('Envoyer'), style='Accent.TButton', command=self.send)
        self.send_btn.pack(side='left')
        ttk.Button(bar, text=tr('Effacer'), command=self.clear).pack(side='left', padx=8)
        ttk.Button(bar, text=tr('Nouvelle discussion'), command=self.new_chat).pack(side='left')
        self.stop_btn = ttk.Button(bar, text=tr('Arrêter'), command=self.cancel.set, state='disabled')
        self.stop_btn.pack(side='left', padx=(8, 0))
        self.notes_btn = ttk.Button(bar, text=tr('Ajouter aux notes'), command=self.to_notes, state='disabled')
        self.notes_btn.pack(side='left', padx=8)
        self.prog = ttk.Progressbar(bar, mode='indeterminate', length=110)  # visible seulement pendant l'attente
        self.status = ttk.Label(bar, text='', style='Muted.TLabel')
        self.status.pack(side='left', padx=12)
        frame, self.out = theme.scrolled(p, tk.Text, wrap='word', height=12, state='disabled',
                                         font=self.app.fonts['base'])
        mdview.setup(self.out, self.app.fonts, theme.C)
        frame.pack(fill='both', expand=True)

    def _build_sug(self, p):
        ttk.Label(p, text=tr("Les suggestions ne sont ajoutées au graphe qu'après votre validation."),
                  style='Muted.TLabel').pack(anchor='w', pady=(8, 4))
        bar = ttk.Frame(p)
        bar.pack(fill='x', pady=4)
        self.corr_btn = ttk.Button(bar, text=tr('Corrélations'), style='Accent.TButton', command=self.correlations)
        self.corr_btn.pack(side='left')
        self.ai_btn = ttk.Button(bar, text=tr('Suggestions par IA'), command=self.ai_suggest)
        self.ai_btn.pack(side='left', padx=8)
        self.add_btn = ttk.Button(bar, text=tr('Ajouter la sélection au graphe'), command=self.add_selection)
        self.add_btn.pack(side='left')
        ttk.Button(bar, text=tr('Ignorer'), command=self.ignore).pack(side='left', padx=8)
        self.sug_status = ttk.Label(bar, text='', style='Muted.TLabel')
        self.sug_status.pack(side='left', padx=12)
        cols = (('type', tr('Type'), 70), ('element', tr('Élément'), 300), ('confiance', tr('Confiance'), 80),
                ('raison', tr('Raison'), 330), ('source', tr('Source'), 110))
        frame, self.sug_tree = theme.scrolled(p, ttk.Treeview, columns=[c[0] for c in cols], show='headings',
                                              selectmode='extended', height=12)
        for c, label, w in cols:
            self.sug_tree.heading(c, text=label, anchor='w')
            self.sug_tree.column(c, width=w, anchor='w')
        for c, color in theme.CONF.items():
            self.sug_tree.tag_configure(c, foreground=color)
        frame.pack(fill='both', expand=True, pady=(4, 0))

    def _build_batch(self, p):
        ttk.Label(p, text=tr('Investigations à analyser (sélection multiple) :'), style='Muted.TLabel').pack(
            anchor='w', pady=(8, 4))
        frame, self.inv_tree = theme.scrolled(p, ttk.Treeview, columns=('name', 'target'), show='headings',
                                              selectmode='extended', height=5)
        for c, label, w in (('name', 'Investigation', 320), ('target', 'Cible', 260)):
            self.inv_tree.heading(c, text=label, anchor='w')
            self.inv_tree.column(c, width=w, anchor='w')
        frame.pack(fill='x')
        bar = ttk.Frame(p)
        bar.pack(fill='x', pady=8)
        self.summary = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text=tr('Inclure une synthèse IA'), variable=self.summary).pack(side='left')
        self.run_btn = ttk.Button(bar, text=tr('Lancer'), style='Accent.TButton', command=self.run_batch)
        self.run_btn.pack(side='left', padx=8)
        ttk.Button(bar, text=tr('Annuler'), command=self.cancel.set).pack(side='left')
        self.bar = ttk.Progressbar(bar, length=180, mode='determinate')
        self.bar.pack(side='left', padx=12)
        self.batch_status = ttk.Label(bar, text='', style='Muted.TLabel')
        self.batch_status.pack(side='left')
        frame, self.res_tree = theme.scrolled(p, ttk.Treeview, columns=('name', 'n', 'state'), show='headings',
                                              selectmode='browse', height=5)
        for c, label, w in (('name', 'Investigation', 320), ('n', 'Suggestions', 90), ('state', 'État', 200)):
            self.res_tree.heading(c, text=label, anchor='w')
            self.res_tree.column(c, width=w, anchor='w')
        frame.pack(fill='x', pady=(4, 0))
        self.res_tree.bind('<<TreeviewSelect>>', lambda e: self._show_row())
        bar2 = ttk.Frame(p)
        bar2.pack(fill='x', pady=4)
        self.send_sug_btn = ttk.Button(bar2, text=tr('Envoyer vers Suggestions'), command=self.to_suggestions)
        self.send_sug_btn.pack(side='left')
        frame, self.res_out = theme.scrolled(p, tk.Text, wrap='word', height=8, state='disabled',
                                             font=self.app.fonts['base'])
        frame.pack(fill='both', expand=True)

    def refresh(self):
        cfg = settings.ai_config()
        if not assistant.enabled(cfg):
            self.info.configure(text=tr("Assistant désactivé. Choisissez comment l'utiliser :"))
            self.choices.pack(fill='x', padx=16, pady=(8, 0), before=self.nb)
        else:
            self._info(cfg)
            self.choices.pack_forget()
        rows = self.app.db.search('')
        self.inv_ids = {}
        for r in rows:  # noms en double : la cible les distingue
            label = r['name'] if r['name'] not in self.inv_ids else f"{r['name']} ({r['target']})"
            self.inv_ids[label] = r['id']
        self.inv_cb.configure(values=list(self.inv_ids))
        cur = self.app.active if self.app.active and self.app.db.get(self.app.active) else None
        self.inv_var.set(next((k for k, v in self.inv_ids.items() if v == cur), ''))
        self.inv_tree.delete(*self.inv_tree.get_children())
        for r in rows:
            self.inv_tree.insert('', 'end', iid=r['id'], values=(r['name'], r['target']))
        self._sync()
        self._load_models(cfg)

    def _info(self, cfg):
        label, _, default = assistant.PROVIDERS[cfg['provider']]
        where = 'externe' if assistant.is_external(cfg) else 'local'
        self.info.configure(text=tr('Fournisseur : {label} · modèle {v} · {where}', label=label, v=cfg['model'] or default, where=where))

    def _has_inv(self):
        return bool(self.app.active and self.app.db.get(self.app.active))

    def _sync(self):
        """Investigation choisie : active envoi et analyses ; sinon message explicite."""
        has = self._has_inv()
        self.chk.configure(state='normal' if has else 'disabled')
        self.stop_btn.configure(state='normal' if self.busy else 'disabled')
        for b in (self.send_btn, self.corr_btn, self.ai_btn):
            b.configure(state='normal' if has and not self.busy else 'disabled')
        if has:
            self.need_inv.pack_forget()
        else:
            self.need_inv.pack(anchor='w', before=self.q)

    def _pick_inv(self):
        inv = self.inv_ids.get(self.inv_var.get())
        if inv:
            self.app.set_active(inv)  # même mécanisme que le reste de l'application
            self._sync()  # set_active ne rafraîchit que la page affichée

    # --- choix du modèle
    ABSENT = tr(' (absent)')

    def _load_models(self, cfg):
        """Liste des modèles : installés (Ollama, en thread) pour le fournisseur local, défaut + configuré sinon."""
        if not assistant.enabled(cfg):
            self.model_cb.configure(state='disabled', values=[])
            self.model_var.set('')
            self.model_note.configure(text='')
            return
        default = assistant.PROVIDERS[cfg['provider']][2]
        cur = cfg['model'] or default
        self.model_cb.configure(state='normal')
        self.model_var.set(cur)
        if cfg['provider'] != 'local':  # API : modèles connus du fournisseur ; tout autre nom reste saisissable
            self.model_cb.configure(values=list(dict.fromkeys([cur, default] + assistant.MODELS.get(cfg['provider'], []))))
            self.model_note.configure(text='')
            return
        self.model_cb.configure(values=[cur])
        self.model_note.configure(text=tr('Recherche des modèles installés…'))

        def work():
            try:
                base = local_ai.base_url(cfg.get('endpoint', ''))
                names = [m['name'] for m in local_ai.installed(base)]
                self.app.ui(self._models_ready, cur, names, '')
            except Exception as e:
                self.app.ui(self._models_ready, cur, None, security.redact(str(e), self.app.secrets()))
        threading.Thread(target=work, daemon=True).start()

    def _models_ready(self, cur, names, err):
        if not _alive(self):
            return
        if names is None:  # Ollama injoignable : on garde la valeur courante
            self.model_note.configure(text=tr('Ollama injoignable : {v}', v=err))
            return
        absent = cur not in names
        self.model_cb.configure(values=names + ([cur + self.ABSENT] if absent else []))
        if absent:
            self.model_var.set(cur + self.ABSENT)
            self.model_note.configure(text=tr("Modèle absent d'Ollama : téléchargez-le dans la page IA locale."))
        else:
            self.model_note.configure(text='')

    def _save_model(self):
        model = self.model_var.get().strip()
        if model.endswith(self.ABSENT):
            model = model[:-len(self.ABSENT)].strip()
        cfg = settings.ai_config()
        if not model or not assistant.enabled(cfg) or model == cfg['model']:
            return
        try:
            settings.put('ai', 'model', model)
        except ValueError as exc:
            messagebox.showerror(tr('Paramètres'), str(exc))
            return
        self._info(dict(cfg, model=model))
        self.status.configure(text=tr('Modèle enregistré'))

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

    def _examples(self):
        return [tr('Quels comptes semblent liés à cet e-mail ?'),
                tr('Trouve les points communs entre les sources.'),
                tr('Existe-t-il une contradiction entre les sources ?'),
                tr('Résume ce que nous savons de la cible.')]

    def _fill(self, text):
        self.q.delete('1.0', 'end')
        self.q.insert('1.0', text)
        self.q.focus_set()

    def _show(self, text):
        mdview.render(self.out, text)

    def _confirm_external(self, cfg, preview, intro=None):
        """Montre le texte exact et demande confirmation si le service est externe ; True si on peut envoyer."""
        if not assistant.is_external(cfg):
            return True
        ep = (cfg.get('endpoint') or '').strip() or assistant.PROVIDERS[cfg['provider']][1]
        host = urlparse(ep).hostname or ep
        preview = security.redact(preview, self.app.secrets())
        return theme.text_dialog(self.app, tr('Envoi vers un service externe'),
                                 tr('{v} à {host}. Les secrets de config.ini sont masqués. Continuer ?', v=intro or 'Le texte ci-dessous sera envoyé', host=host), preview)

    def send(self):
        if self.busy:
            return
        question = self.q.get('1.0', 'end').strip()
        if not question or not self._has_inv():
            return
        cfg = settings.ai_config()
        if not assistant.enabled(cfg):
            messagebox.showinfo(tr('Assistant IA'), tr('Assistant désactivé : configurez un fournisseur dans Paramètres.'))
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
        tools = self._agent_tools(cfg) if data is not None else []
        self.cancel.clear()
        self.busy = True
        self.direct_web = False  # vrai si une recherche ou une lecture est partie sans Tor
        self.stop_btn.configure(state='normal')
        self.asked_inv = active
        self.send_btn.configure(state='disabled')
        self.notes_btn.configure(state='disabled')
        self.t0, self.model_name = time.monotonic(), assistant._model(cfg)
        self.prog.pack(side='left', padx=(12, 0), before=self.status)
        self.prog.start(15)
        n = len(data.get('entities', [])) + len(data.get('results', [])) if isinstance(data, dict) else 0
        self._show(tr('Question : {q}\n\n1. Données jointes : {v}\n2. Envoi au modèle {m}… réponse en attente (elle s\'affichera ici d\'un bloc).',
                      q=question, v=tr('{n} élément(s)', n=n) if data else tr('aucune'), m=self.model_name)
                   + (tr('\n3. En local, le premier appel charge le modèle en mémoire : de 30 s à plusieurs minutes (arrêt après {v} min).', v=assistant.LOCAL_TIMEOUT // 60) if cfg.get('provider') == 'local' else ''))
        self._tick()
        threading.Thread(target=self._work, args=(cfg, question, data, active, hist, tools), daemon=True).start()

    def _agent_tools(self, cfg):
        """Outils que l'IA peut lancer : IA locale seulement (rien n'est envoyé ailleurs sans relecture)."""
        if not self.use_tools.get() or assistant.is_external(cfg):
            return []
        L, state = self.app.L, plugins.load_state()
        return agent.usable(L.TOOLS, lambda t: plugins.is_enabled(state, t['name'])
                            and (not t.get('folder') or os.path.isdir(L.tool_folder(t))))

    def _event(self, inv_id, kind, name, detail):
        try:
            self.app.db.event(inv_id, kind, name, detail)
        except Exception:
            self.app.log.exception('Base de données : événement %s', name)

    def _run_tool(self, tool, target, inv_id):
        """Lance un outil comme la page Outils (rapport, résultats, chronologie). Retourne (code, liens)."""
        db = self.app.db
        try:
            db.event(inv_id, 'lancement', tool['name'], f'Cible : {target} (assistant)')
            rc, path, links = self.app.L.execute(tool, [target], cancel=self.cancel)
        except Exception:
            self.app.log.exception('Assistant : %s', tool['name'])
            return -1, []
        try:
            db.event(inv_id, 'fin', tool['name'], f'Code {rc}, {len(links)} lien(s)')
            db.add_results(inv_id, tool['name'], links)
            if path:
                db.add_report(inv_id, tool['name'], path)
        except Exception:
            self.app.log.exception('Base de données : résultats de %s', tool['name'])
        return rc, links

    def _work(self, cfg, question, data, active, hist, tools=()):
        app = self.app
        try:
            extra = agent.prompt(tools) if tools else ''
            # modèle léger pour choisir les actions (tours rapides), modèle principal pour l'analyse finale
            plan = (dict(cfg, model=cfg['plan_model']) if tools and active and cfg.get('plan_model')
                    and cfg.get('provider') == 'local' else cfg)
            res, ran = assistant.ask(plan, question, data, history=hist, extra_system=extra), []
            if tools and active:
                conv = hist + [{'role': 'user', 'content': assistant._user_text(question, data)}]
                known, done, tor = question + '\n' + assistant.context_text(data, max_chars=10 ** 7), set(), None
                seen, fails, bad, stalled = set(), {}, set(), 0
                for rnd in range(agent.MAX_ROUNDS):
                    todo, refused = agent.parse(res, tools, app.L.normalize_target, known, done, bad)
                    auto = rnd == 0 and not todo and not refused
                    if auto:  # le modèle n'a rien demandé (petits modèles) : Noctule cherche la cible et lit les profils trouvés
                        target = str(((data or {}).get('investigation') or {}).get('target') or '').strip()
                        todo = ([(agent.SEARCH, f'"{target}"')] if target else []) + [
                            (agent.READ, u) for u in agent.auto_reads(data, done)]
                    if (not todo and not refused) or self.cancel.is_set():  # refus : le modèle corrige
                        break
                    runs = []
                    for tool, target in todo:
                        if self.cancel.is_set():
                            break
                        if tool in (agent.READ, agent.SEARCH) and tor is None:  # web : via Tor, IP masquée
                            tor = app.L.ensure_tor(lambda line: app.ui(self._step, line))
                            agent.TOR = ('127.0.0.1', app.L.TOR_PORT) if tor else None
                            if not tor:
                                self.direct_web = True
                                app.ui(self._step, tr('Tor indisponible : recherches et pages en accès direct (IP visible).'))
                        if tool == agent.READ:
                            app.ui(self._step, tr("L'IA lit {u}…", u=target))
                            rc, text = agent.read_page(target)
                            self._event(active, 'lecture', agent.READ, target if rc == 0 else f'{target} : {text}')
                            done.add((agent.READ, target))
                            runs.append((agent.READ, target, rc, [], text))
                            continue
                        if tool == agent.SEARCH:  # requête envoyée au moteur de recherche (DuckDuckGo), sans Tor
                            app.ui(self._step, tr("L'IA cherche {q} sur le web…", q=target))
                            rc, hits = agent.search(target)
                            text = hits if rc else agent.hits_text(hits)
                            urls = [] if rc else [u for _, u, _ in hits]
                            self._event(active, 'recherche', agent.SEARCH,
                                        f'{target} : ' + (text if rc else tr('{n} résultat(s)', n=len(urls))))
                            done.add((agent.SEARCH, target))
                            runs.append((agent.SEARCH, target, rc, urls, text))
                            continue
                        app.ui(self._step, tr("L'IA lance {t} sur {v}…", t=tool['name'], v=target))
                        rc, links = self._run_tool(tool, target, active)
                        done.add((tool['name'], target))
                        runs.append((tool['name'], target, rc, links))
                    # profondeur adaptative : on continue tant que les tours apportent du neuf
                    stalled = 0 if agent.novelty(runs, seen) else stalled + 1
                    bad = agent.bad_hosts(runs, fails)
                    last = rnd == agent.MAX_ROUNDS - 1 or stalled > agent.STALL
                    msg = security.redact(agent.report(runs, refused, tools, last, auto, agent.journal(done),
                                                       stalled >= agent.STALL), app.secrets())
                    known += '\n' + msg  # une trouvaille peut être approfondie au tour suivant
                    conv += [{'role': 'assistant', 'content': res}]
                    app.ui(self._step, tr("Le modèle {m} analyse les résultats des outils…", m=assistant._model(plan)))
                    res = assistant.ask(plan, msg, None, history=conv, extra_system=extra)
                    conv += [{'role': 'user', 'content': msg}]
                    ran += [r[:3] + ((agent.verdict(r[2], r[4]),) if r[0] == agent.READ else r[3:4])
                            + ((r[4] if r[2] and len(r) > 4 else ''),) for r in runs]  # + raison de l'échec
                    if last:
                        break
                if ran and not self.cancel.is_set():  # relecture critique par le modèle principal avant la réponse
                    app.ui(self._step, tr("Le modèle {m} relit et vérifie sa conclusion…", m=self.model_name))
                    conv += [{'role': 'assistant', 'content': agent.strip(res)}]
                    try:  # relecture en bonus : un échec garde la réponse déjà obtenue
                        res = assistant.ask(cfg, agent.REVIEW, None, history=conv) or res
                    except Exception as e:
                        app.log.warning('relecture IA : %s', e)
                    if assistant.LAST_STATS.get('tok_s'):
                        app.ui(self._step, tr('Vitesse du modèle : {v} jetons/s.', v=assistant.LAST_STATS['tok_s']))
            final = agent.strip(res) or tr("L'IA n'a pas donné de conclusion après les outils.")
            app.ui(self._ok, cfg, question, final, active, data, ran)
        except assistant.AssistantError as e:
            app.ui(self._fail, security.redact(str(e), app.secrets()))
        except Exception as e:
            app.log.exception('Assistant : erreur inattendue')
            app.ui(self._fail, security.redact(tr('Erreur inattendue : {e}', e=e), app.secrets()))

    def _tick(self):
        """Suivi pendant l'attente : temps écoulé."""
        if not self.busy or not _alive(self) or not self.prog.winfo_manager():
            return
        s = int(time.monotonic() - self.t0)
        self.status.configure(text=tr('Le modèle {m} réfléchit… {s} s', m=self.model_name, s=s))
        self.after(1000, self._tick)

    def _end(self):
        self.busy = False
        if _alive(self):
            self.prog.stop()
            self.prog.pack_forget()
            self._sync()
            self.status.configure(text='')

    def _step(self, text):
        if _alive(self):
            self.out.configure(state='normal')
            self.out.insert('end', '\n' + text)
            self.out.see('end')
            self.out.configure(state='disabled')

    def _ok(self, cfg, question, res, active, data=None, ran=()):
        self._end()
        if not _alive(self):
            return
        self.answer = security.redact(res, self.app.secrets())
        if ran:
            pages = {'absent': tr("compte absent : faux positif de l'outil"), 'bloqué': tr('accès refusé ou anti-robot, non vérifié'),
                     'vide': tr('page en JavaScript, non vérifiée'), 'lu': tr('profil lu')}
            v = [l for n, _, _, l, _ in ran if n == agent.READ]
            bilan = tr("Pages lues : {a} profil(s) lu(s), {b} compte(s) absent(s), {c} non vérifiable(s).\n",
                       a=v.count('lu'), b=v.count('absent'), c=len(v) - v.count('lu') - v.count('absent')) if v else ''
            if getattr(self, 'direct_web', False):  # gardé dans la réponse finale : l'utilisateur doit le voir
                bilan = tr('Tor indisponible : recherches et pages en accès direct (IP visible).') + '\n' + bilan
            self.answer += tr("\n\n---\nActions de l'IA (résultats ajoutés à l'investigation) :\n") + bilan + '\n'.join(
                f'- {n} : {t} ({pages[l]}' + (f' : {why}' if why else '') + ')' if n == agent.READ else
                f'- {n} : {t} (' + tr('{n} résultat(s)', n=len(l)) + ')' if n == agent.SEARCH and rc == 0
                else f'- {n} : {t} ({len(l)} lien(s))' if rc == 0
                else f'- {n} : {t} ({why or f"code {rc}"})' for n, t, rc, l, why in ran)
        self.history += [{'role': 'user', 'content': question}, {'role': 'assistant', 'content': self.answer}]
        self.history = self.history[-assistant.HISTORY_MAX:]
        text = f'{self.BANNER}\n\n{self.answer}'
        _, sources = analysis.cite(self.answer, data)
        if sources:
            text += tr('\n\nSources citées :\n') + '\n'.join(
                tr('- [E{i}] {k} : {v} (source : {s})', i=i, k=k, v=v, s=s) if k else tr('- [E{i}] source inconnue', i=i) for i, k, v, s in sources)
        self._show(text)
        self.status.configure(text=tr('Réponse reçue en {s} s', s=int(time.monotonic() - self.t0)))
        self.notes_btn.configure(state='normal' if active else 'disabled')
        if active:
            try:
                self.app.db.event(active, 'assistant', cfg['provider'], 'Question : ' + question[:120])
            except Exception:
                pass

    def _fail(self, msg):
        self._end()
        if _alive(self):
            self._show(tr('Échec : {msg}', msg=msg))
            messagebox.showerror(tr('Assistant IA'), msg)

    def to_notes(self):
        inv = self.asked_inv
        row = self.app.db.get(inv) if inv else None
        if not row or not self.answer:
            return
        if not messagebox.askyesno(tr('Notes'), tr("Ajouter cette réponse aux notes de l'investigation ?")):
            return
        stamp = datetime.date.today().isoformat()
        notes = (row.get('notes') or '').rstrip()
        self.app.db.update(inv, notes=(notes + '\n\n' if notes else '') + f'[Assistant {stamp}]\n{self.answer}')

    # --- opérations longues en thread (une à la fois)
    def _start(self, fn, done, status):
        if self.busy:
            messagebox.showinfo(tr('Assistant IA'), tr('Une opération est déjà en cours.'))
            return
        self.busy = True
        status.configure(text=tr('En cours…'))

        def run():
            try:
                res = fn()
            except (assistant.AssistantError, analysis.AnalysisError) as e:
                self.app.ui(self._op_fail, security.redact(str(e), self.app.secrets()), status)
            except Exception as e:
                self.app.log.exception('Assistant : erreur inattendue')
                self.app.ui(self._op_fail, security.redact(tr('Erreur inattendue : {e}', e=e), self.app.secrets()), status)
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
            messagebox.showerror(tr('Assistant IA'), msg)

    # --- onglet Suggestions
    def _active(self):
        inv = self.app.active
        if not (inv and self.app.db.get(inv)):
            messagebox.showinfo(tr('Suggestions'), tr("Choisissez d'abord une investigation active."))
            return None
        return inv

    def _set_sugs(self, inv, sugs):
        self.sug_inv, self.sugs = inv, list(sugs)
        self.sug_tree.delete(*self.sug_tree.get_children())
        for i, s in enumerate(self.sugs):
            el = (f"{s['kind']} : {s['value']}" if s['type'] == 'entity'
                  else f"{s['src_value']} --{s['relation']}--> {s['dst_value']}")
            self.sug_tree.insert('', 'end', iid=str(i), tags=(s['confidence'],), values=(
                tr('entité') if s['type'] == 'entity' else 'lien', el, s['confidence'], s['reason'], s['source']))
        self.sug_status.configure(text=tr('{v} suggestion(s)', v=len(self.sugs)))

    def correlations(self):
        inv = self._active()
        if inv:  # calcul local : aucune donnée n'est envoyée, l'IA n'est pas requise
            self._start(lambda: analysis.correlate(self.app.db.export(inv)),
                        lambda r: self._set_sugs(inv, r), self.sug_status)

    def ai_suggest(self):
        cfg = settings.ai_config()
        if not assistant.enabled(cfg):
            messagebox.showinfo(tr('Assistant IA'), tr("Assistant désactivé : seules les corrélations sont disponibles."))
            return
        inv = self._active()
        if not inv or self.busy:
            return
        data = security.redact_all(self.app.db.export(inv), self.app.secrets())
        if not self._confirm_external(cfg, assistant.payload_preview(cfg, analysis.AI_QUESTION, data)):
            return
        self._start(lambda: analysis.ai_suggestions(cfg, data), lambda r: self._set_sugs(inv, r), self.sug_status)

    def ai_reorg(self, status, done):
        """Propositions de réorganisation du graphe (page Graphe) : même confirmation d'envoi que les suggestions ;
        done(inv, propositions) est appelé dans le fil Tk, rien n'est appliqué ici."""
        cfg = settings.ai_config()
        if not assistant.enabled(cfg):
            messagebox.showinfo(tr('Assistant IA'), tr('Assistant désactivé : configurez un fournisseur dans Paramètres.'))
            return
        inv = self._active()
        if not inv or self.busy:
            return
        data = security.redact_all(self.app.db.export(inv), self.app.secrets())
        if not self._confirm_external(cfg, assistant.payload_preview(cfg, analysis.REORG_QUESTION, data)):
            return
        self._start(lambda: analysis.reorg_proposals(cfg, data), lambda r: done(inv, r), status)

    def _selected(self):
        return [int(i) for i in self.sug_tree.selection()]

    def add_selection(self):
        idx = self._selected()
        if not self.sugs or not self.sug_inv or not self.app.db.get(self.sug_inv):
            self.sug_status.configure(text=tr("Aucune suggestion : lancez d'abord Corrélations ou Suggestions par IA."))
            return
        if not idx:
            self.sug_status.configure(text=tr('Sélectionnez au moins une ligne (Ctrl ou Maj pour plusieurs).'))
            return
        # figé avant le dialogue modal : une opération qui se termine pendant ce dialogue remplace self.sugs
        inv, chosen = self.sug_inv, [self.sugs[i] for i in idx]
        name = self.app.db.get(inv)['name']
        if not messagebox.askyesno(tr('Graphe'), tr('Ajouter {v} élément(s) au graphe de « {name} » ?', v=len(idx), name=name)):
            return
        n = analysis.apply(self.app.db, inv, chosen)
        self.app.db.event(inv, 'analyse', 'suggestions', f'{n} élément(s) ajouté(s) au graphe')
        if self.sug_inv == inv:
            self._set_sugs(inv, [s for s in self.sugs if not any(s is c for c in chosen)])
        self.sug_status.configure(text=tr('{n} ajouté(s) au graphe · {v} restante(s)', n=n, v=len(self.sugs)))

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
                messagebox.showinfo(tr('Assistant IA'), tr("Assistant désactivé : décochez la synthèse IA."))
                return
            secrets = self.app.secrets()
            if assistant.is_external(cfg):  # une seule confirmation pour tout le lot
                parts = []
                for i in ids:
                    d = sent[i] = security.redact_all(self.app.db.export(i), secrets)  # envoyé tel que montré
                    parts.append(f"=== {d['investigation'].get('name', i)} ===\n"
                                 + assistant.payload_preview(cfg, analysis.SUMMARY_QUESTION, d))
                if not self._confirm_external(cfg, '\n\n'.join(parts),
                                              tr('Les {v} investigation(s) ci-dessous seront envoyées', v=len(ids))):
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
            self.batch_status.configure(text=tr('{i}/{n} : {name}', i=i, n=n, name=name))

    def _batch_done(self, rows):
        secrets = self.app.secrets()
        for r in rows:
            r['summary'] = security.redact(r['summary'], secrets) if r['summary'] else r['summary']
            self.batch_rows[r['inv_id']] = r
            state = security.redact(r['error'], secrets) if r['error'] else (tr('terminé') + (tr(' + synthèse') if r['summary'] else ''))
            self.res_tree.insert('', 'end', iid=r['inv_id'], values=(r['name'], len(r['suggestions']), state))
        self.batch_status.configure(text=tr('annulé') if self.cancel.is_set() else tr('terminé'))

    def _show_row(self):
        sel = self.res_tree.selection()
        r = self.batch_rows.get(sel[0]) if sel else None
        txt = ''
        if r:
            txt = r['error'] or (tr('{v} suggestion(s).\n\n', v=len(r['suggestions'])) + (r['summary'] or tr('(pas de synthèse)')))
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
