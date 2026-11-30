"""Page « IA locale » : installation guidée d'Ollama, choix et téléchargement d'un modèle (rien d'automatique)."""
import os
import re
import subprocess
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

import hardware
import local_ai
import model_catalog
import settings
import theme

STEPS = ('Matériel analysé', 'Ollama installé', 'Service démarré', 'Modèle choisi', 'Téléchargé', 'Testé', 'Activé')
IMPORTED = 'Importés depuis Ollama'
GB = 1024 ** 3
KEEP_ALIVE = r'0|\d{1,4}[smh]'  # Ollama refuse une durée sans unité (sauf 0)


def _alive(w):
    try:
        return bool(w.winfo_exists())
    except tk.TclError:
        return False


def _has(names, tag):
    return tag in names or tag + ':latest' in names


class LocalAIPage(ttk.Frame):
    COLS = (('model', 'Modèle', 170), ('pub', 'Éditeur', 110), ('params', 'Params', 60), ('dl', 'Téléch. (Go)', 80),
            ('ram', 'RAM est.', 70), ('ctx', 'Contexte', 65), ('lic', 'Licence', 150), ('use', 'Usage', 230),
            ('state', 'État', 150))

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.busy = False
        self.cancel = None
        self.hw_started = False
        self.hw_info = None
        self.rec = None
        self.state = {'bin': None, 'ver': None, 'installed': [], 'running': [], 'err': ''}
        self.base = local_ai.DEFAULT_BASE
        self.tested = False
        self._last_ui = 0.0
        ttk.Label(self, text='IA locale', style='Title.TLabel').pack(anchor='w', padx=16, pady=(14, 4))
        self.steps = ttk.Frame(self)
        self.steps.pack(fill='x', padx=16)
        self.step_lbl = []
        for i, s in enumerate(STEPS):
            lb = tk.Label(self.steps, text=f'{i + 1} {s}', bg=theme.C['panel'], fg=theme.C['muted'], padx=6, pady=3,
                          font=app.fonts['base'])
            lb.pack(side='left', padx=(0, 3))
            self.step_lbl.append(lb)
        hw = ttk.LabelFrame(self, text='Matériel (estimation)')
        hw.pack(fill='x', padx=16, pady=(8, 0))
        self.hw_txt = ttk.Label(hw, text='Analyse au premier affichage…', justify='left', wraplength=980)
        self.hw_txt.pack(anchor='w', padx=8, pady=4)
        ol = ttk.LabelFrame(self, text='Ollama')
        ol.pack(fill='x', padx=16, pady=(8, 0))
        self.ol_txt = ttk.Label(ol, text='', style='Muted.TLabel')
        self.ol_txt.pack(anchor='w', padx=8, pady=(4, 0))
        ob = ttk.Frame(ol)
        ob.pack(fill='x', padx=8, pady=4)
        self.install_btn = ttk.Button(ob, text='Installer Ollama', command=self.install)
        self.install_btn.pack(side='left')
        self.start_btn = ttk.Button(ob, text='Démarrer le service', command=self.start_service)
        self.start_btn.pack(side='left', padx=6)
        self.refresh_btn = ttk.Button(ob, text='Actualiser', command=self.refresh)
        self.refresh_btn.pack(side='left')
        lk = ttk.Label(ob, text='Page officielle', style='Link.TLabel', cursor='hand2')
        lk.pack(side='left', padx=10)
        lk.bind('<Button-1>', lambda e: webbrowser.open(local_ai.DOWNLOAD_PAGE))
        frame, self.tree = theme.scrolled(self, ttk.Treeview, columns=[c[0] for c in self.COLS],
                                          show='tree headings', height=9)
        self.tree.heading('#0', text='')
        self.tree.column('#0', width=24, stretch=False)
        for cid, label, w in self.COLS:
            self.tree.heading(cid, text=label)
            self.tree.column(cid, width=w, anchor='w')
        self.tree.bind('<Double-1>', lambda e: self.open_license())
        self.tree.bind('<<TreeviewSelect>>', lambda e: self._buttons())
        frame.pack(fill='both', expand=True, padx=16, pady=8)
        bar = ttk.Frame(self)
        bar.pack(fill='x', padx=16)
        self.btn = {}
        for key, text, cmd in (('pull', 'Télécharger', self.pull), ('cancel', 'Annuler', self.cancel_op),
                               ('del', 'Supprimer', self.remove), ('use', 'Utiliser', self.use),
                               ('test', 'Tester', self.test), ('unload', 'Libérer la mémoire', self.unload),
                               ('lic', 'Licence', self.open_license)):
            self.btn[key] = ttk.Button(bar, text=text, command=cmd,
                                       style='Accent.TButton' if key == 'pull' else 'TButton')
            self.btn[key].pack(side='left', padx=(0, 6))
        self.bar = ttk.Progressbar(self, mode='determinate', maximum=100)
        self.bar.pack(fill='x', padx=16, pady=(8, 0))
        self.status = ttk.Label(self, text='', style='Muted.TLabel', wraplength=980, justify='left')
        self.status.pack(anchor='w', padx=16, pady=(2, 4))
        ka = ttk.Frame(self)
        ka.pack(fill='x', padx=16, pady=(0, 14))
        ttk.Label(ka, text='Garder le modèle en mémoire :').pack(side='left')
        self.ka = tk.StringVar(value=settings.get('ai', 'keep_alive') or '5m')
        ttk.Entry(ka, textvariable=self.ka, width=6).pack(side='left', padx=6)
        ttk.Button(ka, text='Enregistrer', command=self.save_keep).pack(side='left')
        self.eco = tk.BooleanVar(value=self.ka.get() == '0')
        ttk.Checkbutton(ka, text='Mode économie (libère la mémoire tout de suite)', variable=self.eco,
                        command=self.toggle_eco).pack(side='left', padx=12)
        md = ttk.Frame(self)
        md.pack(fill='x', padx=16, pady=(0, 14))
        self.mdir = settings.get('ai', 'models_dir')
        self.restart_needed = False  # dossier changé alors qu'Ollama tournait déjà
        ttk.Label(md, text='Dossier des modèles :').pack(side='left')
        self.mdir_txt = ttk.Label(md, text=self._models(), style='Muted.TLabel')
        self.mdir_txt.pack(side='left', padx=6)
        ttk.Button(md, text='Choisir…', command=self.choose_models).pack(side='left')
        self._buttons()

    def _models(self):
        return local_ai.models_dir(self.mdir)

    # --- données
    def refresh(self):
        if not self.hw_started:  # détection une seule fois, au premier affichage
            self.hw_started = True
            threading.Thread(target=self._hw_work, daemon=True).start()
        threading.Thread(target=self._state_work, daemon=True).start()

    def _hw_work(self):
        try:
            info = hardware.detect(self._models())
        except Exception:
            self.app.log.exception('détection du matériel')
            info = None
        self.app.ui(self._hw_done, info)

    def _hw_done(self, info):
        if not _alive(self):
            return
        self.hw_info = info
        if not info:
            self.hw_txt.configure(text='Matériel non détecté : choisissez un modèle léger.')
        else:
            self.rec, why = hardware.recommend(info, model_catalog.CATALOG)
            gpus = ', '.join(f"{x['name']} ({local_ai.human(x['vram'])} VRAM)" if x['vram']
                             else f"{x['name']} (VRAM inconnue)" for x in info['gpus']) or 'aucun détecté (VRAM inconnue)'

            def h(v):
                return local_ai.human(v) if v else 'inconnue'
            self.hw_txt.configure(text=(
                f"{info['os']} {info['arch']} · CPU : {info['cpu']} ({info['cores']} cœurs)\n"
                f"RAM : {h(info['ram_total'])} au total, {h(info['ram_free'])} libre · GPU : {gpus}\n"
                f"Disque libre ({self._models()}) :{h(info['disk_free'])}\n{why}"))
        self._fill()
        self._steps()

    def _state_work(self):
        st = {'bin': None, 'ver': None, 'installed': [], 'running': [], 'err': ''}
        cfg = settings.ai_config()
        try:
            base = local_ai.base_url(cfg['endpoint']) if cfg['provider'] == 'local' else local_ai.DEFAULT_BASE
        except local_ai.OllamaError:
            base = local_ai.DEFAULT_BASE
        try:
            st['bin'] = local_ai.find_binary()
            st['ver'] = local_ai.version(base)
            if st['ver']:
                st['installed'] = local_ai.installed(base)
                st['running'] = local_ai.running(base)
        except local_ai.OllamaError as e:
            st['err'] = str(e)
        except Exception:
            self.app.log.exception('état Ollama')
            st['err'] = "Impossible de lire l'état d'Ollama."
        self.app.ui(self._state_done, base, st)

    def _state_done(self, base, st):
        if not _alive(self):
            return
        self.base, self.state = base, st
        b, v = st['bin'], st['ver']
        if not v:
            self.restart_needed = False  # service arrêté : le prochain démarrage prendra le bon dossier
        self.ol_txt.configure(text=f"Programme : {b or 'non trouvé'} · Service : "
                                   f"{('version ' + v) if v else 'arrêté'} · {base}"
                                   + (f"\n{st['err']}" if st['err'] else ''))
        self._fill()
        self._steps()
        self._buttons()

    # --- affichage
    def _fill(self):
        t = self.tree
        names = {m['name'] for m in self.state['installed']}
        run = {m['name'] for m in self.state['running']}
        keep = t.selection()
        t.delete(*t.get_children())
        budget = hardware.budget_gb(self.hw_info) if self.hw_info else None
        for tier in model_catalog.TIERS:
            g = t.insert('', 'end', iid='g:' + tier, open=True,
                         values=(f'{tier.title()} — {model_catalog.TIER_TEXT[tier]}',) + ('',) * 8)
            for m in (x for x in model_catalog.CATALOG if x['tier'] == tier):
                if _has(run, m['tag']):
                    s = 'Chargé en mémoire'
                elif _has(names, m['tag']):
                    s = 'Installé'
                elif budget is not None and m['ram_gb'] > budget:
                    s = 'Trop lourd pour ce PC'
                else:
                    s = 'Non installé'
                star = self.rec and self.rec['tag'] == m['tag']
                t.insert(g, 'end', iid=m['tag'], values=(
                    ('★ ' if star else '') + m['tag'] + (' conseillé' if star else ''), m['publisher'], m['params'],
                    f"{m['download_gb']:.1f}", f"{m['ram_gb']} Go", m['ctx'], m['license'], m['use'], s))
        extra = [m for m in self.state['installed']
                 if not any(_has({m['name']}, c['tag']) for c in model_catalog.CATALOG)]
        if extra:
            g = t.insert('', 'end', iid='g:imp', open=True, values=(IMPORTED,) + ('',) * 8)
            for m in extra:
                t.insert(g, 'end', iid=m['name'], values=(
                    m['name'], '', '', f"{m['size'] / GB:.1f}", '', '', '', '',
                    'Chargé en mémoire' if m['name'] in run else 'Installé'))
        for k in keep:
            if t.exists(k):
                t.selection_set(k)

    def _steps(self):
        cfg, st = settings.ai_config(), self.state
        names = {m['name'] for m in st['installed']}
        local = cfg['provider'] == 'local' and cfg['model']
        ready = bool(local and _has(names, cfg['model']))
        done = [bool(self.hw_info), bool(st['bin']), bool(st['ver']), bool(local or self._sel()),
                ready, self.tested, ready]
        cur = next((i for i, d in enumerate(done) if not d), len(done))
        for i, lb in enumerate(self.step_lbl):
            if i == cur:
                lb.configure(bg=theme.C['accent2'], fg='#ffffff')
            else:
                lb.configure(bg=theme.C['panel'], fg=theme.C['fg'] if done[i] else theme.C['muted'])

    def _sel(self):
        s = self.tree.selection()
        return s[0] if s and not s[0].startswith('g:') else None

    def _buttons(self):
        tag, st = self._sel(), self.state
        names = {m['name'] for m in st['installed']}
        have = bool(tag) and _has(names, tag)
        free = not self.busy

        def on(c):
            return 'normal' if c else 'disabled'
        self.btn['pull'].configure(state=on(free and st['ver'] and not have and model_catalog.by_tag(tag or '')))
        self.btn['cancel'].configure(state=on(self.busy and self.cancel))
        for k in ('del', 'use', 'test'):
            self.btn[k].configure(state=on(free and have))
        self.btn['unload'].configure(state=on(free and have and st['ver']))
        self.btn['lic'].configure(state=on(model_catalog.by_tag(tag or '')))
        self.install_btn.configure(state=on(free and not st['bin']))
        self.start_btn.configure(state=on(free and st['bin'] and not st['ver']))
        self.refresh_btn.configure(state=on(free))

    def _say(self, msg):
        if _alive(self):
            self.status.configure(text=msg)

    # --- opérations longues
    def _run(self, work, done, cancel=None):
        """work() tourne dans un thread ; done(résultat, erreur) revient sur le fil Tk."""
        self.busy, self.cancel = True, cancel
        self._buttons()

        def go():
            try:
                res, err = work(), None
            except local_ai.Cancelled:
                res, err = None, "Opération annulée. Relancer le téléchargement le reprendra là où il s'est arrêté."
            except local_ai.OllamaError as e:
                res, err = None, str(e)
            except Exception:
                self.app.log.exception('IA locale')
                res, err = None, 'Erreur inattendue (détails dans le journal).'
            self.app.ui(self._finish, done, res, err)
        threading.Thread(target=go, daemon=True).start()

    def _finish(self, done, res, err):
        self.busy, self.cancel = False, None
        if not _alive(self):
            return
        self.bar.configure(value=0)
        try:
            done(res, err)
        finally:
            self._buttons()
            self.refresh()

    def _progress(self, p):
        now = time.monotonic()
        if now - self._last_ui < 0.25:  # ≤ 4 mises à jour par seconde
            return
        self._last_ui = now
        self.app.ui(self._show_progress, p)

    def _show_progress(self, p):
        if not _alive(self) or not self.busy:
            return
        done, total, sp = p.get('completed') or 0, p.get('total') or 0, p.get('speed') or 0
        if total:
            self.bar.configure(value=100 * done / total)
            eta = f" — reste ~{max(1, round((total - done) / sp / 60))} min" if sp > 0 else ''
            self._say(f"{local_ai.human(done)} / {local_ai.human(total)} — {local_ai.human(sp)}/s{eta}")
        else:
            self._say(p.get('status') or '…')

    def cancel_op(self):
        if self.cancel:
            self.cancel.set()
            self._say('Annulation en cours…')

    # --- Ollama
    def install(self):
        if local_ai.find_binary():
            return self.refresh()  # jamais d'installation par-dessus l'existant
        plan = local_ai.install_plan()
        extra = f"\n\nCommande : {plan['command']}" if plan.get('command') else ''
        if not messagebox.askyesno('Installer Ollama', f"{plan['text']}\n\nSource : {plan['url']}{extra}\n\nContinuer ?"):
            return
        if plan['kind'] == 'script':
            try:
                self.app.L.open_console(['sh', '-c', plan['command']], os.path.expanduser('~'))
                self._say("Terminal ouvert. Quand c'est fini, cliquez sur « Actualiser ».")
            except Exception as e:
                self.app.log.error('terminal : %s', e)
                messagebox.showerror('IA locale', f"Impossible d'ouvrir un terminal. Lancez à la main : {plan['command']}")
            return
        self._say("Téléchargement de l'installateur officiel…")
        ev = threading.Event()
        self._run(lambda: local_ai.install(self._progress, ev), lambda r, e: self._say(e or r), ev)

    def start_service(self):
        b = self.state['bin']
        if not b:
            return
        self._say('Démarrage du service…')

        def work():
            local_ai.start(b, self.mdir)
            for _ in range(20):  # attend jusqu'à ~10 s
                if local_ai.version(self.base):
                    return 'Service démarré.'
                time.sleep(0.5)
            raise local_ai.OllamaError("Le service ne répond pas encore : cliquez sur « Actualiser » dans un instant.")
        self._run(work, lambda r, e: self._say(e or r))

    # --- modèles
    def open_license(self):
        m = model_catalog.by_tag(self._sel() or '')
        if m:
            webbrowser.open(m['license_url'])

    def pull(self):
        tag = self._sel()
        m = model_catalog.by_tag(tag or '')
        if not m or not self.state['ver'] or self.busy:
            return
        if self.restart_needed:
            messagebox.showwarning('Dossier des modèles', (
                "Ollama tourne encore avec l'ancien dossier. Quittez Ollama (icône près de l'horloge), "
                "puis cliquez sur « Démarrer le service » avant de télécharger."))
            return
        free = local_ai.free_disk(self._models())
        need = m['download_gb'] * GB
        if free is not None and free < need * 1.2:
            messagebox.showwarning('Espace disque', f"Espace insuffisant : {local_ai.human(free)} libres, "
                                   f"{local_ai.human(need * 1.2)} nécessaires (marge comprise).")
            return
        if not messagebox.askyesno('Télécharger un modèle', (
                f"Modèle : {tag}\nTaille : environ {m['download_gb']:.1f} Go\nLicence : {m['license']}\n"
                f"Lien : {m['license_url']}\nDossier : {self._models()}\nEspace libre :{local_ai.human(free) if free is not None else 'inconnu'}\n\n"
                "Le téléchargement peut être long ; s'il est interrompu, le relancer le reprend. Continuer ?")):
            return
        self._say('Téléchargement démarré…')
        ev = threading.Event()
        self._run(lambda: local_ai.pull(self.base, tag, self._progress, ev),
                  lambda r, e: self._say(e or f'{tag} téléchargé. Vous pouvez le tester.'), ev)

    def remove(self):
        tag = self._sel()
        if tag and messagebox.askyesno('Supprimer', f'Supprimer {tag} de cet ordinateur ? Il faudra le retélécharger.'):
            self._run(lambda: local_ai.delete(self.base, tag), lambda r, e: self._say(e or f'{tag} supprimé.'))

    def use(self):
        tag = self._sel()
        if not tag:
            return
        try:
            settings.put('ai', 'provider', 'local')
            settings.put('ai', 'model', tag)
        except (ValueError, OSError) as e:
            self.app.log.error('réglages : %s', e)
            return messagebox.showerror('IA locale', "Impossible d'enregistrer le réglage.")
        self._say(f'Assistant IA activé avec {tag} (local, rien ne quitte ce PC).')
        self._steps()

    def test(self):
        tag = self._sel()
        if not tag:
            return
        ka = settings.ai_config()['keep_alive'] or '5m'
        self._say(f'Test de {tag}… (le premier chargement peut prendre du temps)')

        def done(r, e):
            if e:
                return self._say(e)
            self.tested = True
            self._say(f"Réponse : « {r[0][:120] or '(vide)'} » en {r[1]} s. Le modèle fonctionne.")
        self._run(lambda: local_ai.test(self.base, tag, ka), done)

    def unload(self):
        tag = self._sel()
        if tag:
            self._run(lambda: local_ai.unload(self.base, tag), lambda r, e: self._say(e or 'Mémoire libérée.'))

    # --- dossier des modèles
    def choose_models(self):
        if self.busy:
            return
        path = filedialog.askdirectory(parent=self, title='Dossier des modèles', initialdir=self._models(),
                                       mustexist=False)
        if path:
            self.set_models(path)

    def set_models(self, path):
        try:
            path = local_ai.check_models_dir(path)
            settings.put('ai', 'models_dir', path)
        except local_ai.OllamaError as e:
            return messagebox.showerror('Dossier des modèles', str(e))
        except (ValueError, OSError) as e:
            self.app.log.error('models_dir : %s', e)
            return messagebox.showerror('Dossier des modèles', "Impossible d'enregistrer le réglage.")
        self.mdir = path
        self.mdir_txt.configure(text=path)
        msg = f'Dossier des modèles : {path}. Les modèles déjà téléchargés restent dans l’ancien dossier.'
        if local_ai.WIN and messagebox.askyesno('Dossier des modèles', (
                "Enregistrer aussi ce dossier dans la variable Windows OLLAMA_MODELS de votre compte ?\n"
                "Ollama l'utilisera même lancé hors de Sonar (au démarrage de Windows). Pas besoin des droits "
                "administrateur.")):
            try:
                local_ai.remember_models_dir(path)
                msg += ' Variable OLLAMA_MODELS enregistrée.'
            except (local_ai.OllamaError, OSError, subprocess.SubprocessError) as e:
                msg += f' {e}'
        if self.state['ver']:
            self.restart_needed = True
            msg += ' Ollama tourne déjà : quittez-le puis cliquez sur « Démarrer le service ».'
        self._say(msg)
        self.hw_started = False  # espace disque du nouveau dossier
        self.refresh()

    # --- keep_alive
    def save_keep(self):
        v = self.ka.get().strip() or '5m'
        if not re.fullmatch(KEEP_ALIVE, v):
            return messagebox.showwarning('Durée', 'Durée invalide : exemples 5m, 30s, 1h, ou 0.')
        try:
            settings.put('ai', 'keep_alive', v)
        except (ValueError, OSError) as e:
            self.app.log.error('keep_alive : %s', e)
            return messagebox.showerror('IA locale', "Impossible d'enregistrer le réglage.")
        self.eco.set(v == '0')
        self._say(f'Durée en mémoire enregistrée : {v}.')

    def toggle_eco(self):
        self.ka.set('0' if self.eco.get() else '5m')
        self.save_keep()
