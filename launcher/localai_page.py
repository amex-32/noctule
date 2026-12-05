"""Page « IA locale » : installation guidée d'Ollama, choix et téléchargement d'un modèle (rien d'automatique)."""
import os
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, simpledialog, ttk

import hardware
import heretic
import local_ai
import model_catalog
import settings
import theme
from i18n import tr

STEPS = (tr('Matériel analysé'), tr('Ollama installé'), tr('Service démarré'), tr('Modèle choisi'), tr('Téléchargé'), tr('Testé'), tr('Activé'))
IMPORTED = tr('Importés depuis Ollama')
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
    COLS = (('model', tr('Modèle'), 170), ('pub', tr('Éditeur'), 110), ('params', tr('Params'), 60), ('dl', tr('Téléch. (Go)'), 80),
            ('ram', tr('RAM est.'), 70), ('ctx', tr('Contexte'), 65), ('lic', tr('Licence'), 150), ('use', tr('Usage'), 230),
            ('state', tr('État'), 150))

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
        ttk.Label(self, text=tr('IA locale'), style='Title.TLabel').pack(anchor='w', padx=16, pady=(16, 4))
        self.steps = ttk.Frame(self)
        self.steps.pack(fill='x', padx=16)
        self.step_lbl = []
        for i, s in enumerate(STEPS):
            lb = tk.Label(self.steps, text=tr('{v} {s}', v=i + 1, s=s), bg=theme.C['panel'], fg=theme.C['muted'], padx=8, pady=3,
                          font=app.fonts['base'])
            lb.pack(side='left', padx=(0, 3))
            self.step_lbl.append(lb)
        hw = ttk.LabelFrame(self, text=tr('Matériel (estimation)'))
        hw.pack(fill='x', padx=16, pady=(8, 0))
        self.hw_txt = ttk.Label(hw, text=tr('Analyse au premier affichage…'), justify='left', wraplength=640)
        self.hw_txt.pack(anchor='w', padx=8, pady=4)
        ol = ttk.LabelFrame(self, text=tr('Ollama'))
        ol.pack(fill='x', padx=16, pady=(8, 0))
        self.ol_txt = ttk.Label(ol, text='', style='Muted.TLabel')
        self.ol_txt.pack(anchor='w', padx=8, pady=(4, 0))
        ob = ttk.Frame(ol)
        ob.pack(fill='x', padx=8, pady=4)
        self.install_btn = ttk.Button(ob, text=tr('Installer Ollama'), command=self.install)
        self.install_btn.pack(side='left')
        self.start_btn = ttk.Button(ob, text=tr('Démarrer le service'), command=self.start_service)
        self.start_btn.pack(side='left', padx=8)
        self.refresh_btn = ttk.Button(ob, text=tr('Actualiser'), command=self.refresh)
        self.refresh_btn.pack(side='left')
        lk = ttk.Label(ob, text=tr('Page officielle'), style='Link.TLabel', cursor='hand2')
        lk.pack(side='left', padx=12)
        lk.bind('<Button-1>', lambda e: webbrowser.open(local_ai.DOWNLOAD_PAGE))
        self.eng_bar = ttk.Frame(self)
        self.eng_bar.pack(fill='x', padx=16, pady=(8, 0))
        ttk.Label(self.eng_bar, text=tr('Moteur :')).pack(side='left')
        self.engine = tk.StringVar(value=heretic.engine(settings.ai_config()))
        for val, txt in (('ollama', tr('Ollama seul')), ('both', tr('Ollama + Heretic')), ('heretic', tr('Heretic seul'))):
            ttk.Radiobutton(self.eng_bar, text=txt, value=val, variable=self.engine,
                            command=self.set_engine).pack(side='left', padx=8)
        self.her = ttk.LabelFrame(self, text=tr('Heretic (préparation de modèles, optionnel)'))
        self.her_txt = ttk.Label(self.her, text='', style='Muted.TLabel', wraplength=640, justify='left')
        self.her_txt.pack(anchor='w', padx=8, pady=(4, 0))
        hb = ttk.Frame(self.her)
        hb.pack(fill='x', padx=8, pady=4)
        for text, cmd in ((tr('Vérifier'), self.heretic_check), (tr('Installer Heretic'), self.heretic_install),
                          (tr('Préparer un modèle…'), self.heretic_prepare), (tr('Importer dans Ollama…'), self.heretic_import)):
            ttk.Button(hb, text=text, command=cmd).pack(side='left', padx=(0, 8))
        hl = ttk.Label(hb, text=tr('Page officielle'), style='Link.TLabel', cursor='hand2')
        hl.pack(side='left', padx=12)
        hl.bind('<Button-1>', lambda e: webbrowser.open(heretic.PAGE))
        self._engine_view()
        frame, self.tree = theme.scrolled(self, ttk.Treeview, columns=[c[0] for c in self.COLS],
                                          show='tree headings', height=9)
        self.tree.heading('#0', text='', anchor='w')
        self.tree.column('#0', width=24, stretch=False)
        for cid, label, w in self.COLS:
            self.tree.heading(cid, text=label, anchor='w')
            self.tree.column(cid, width=w, anchor='w')
        self.tree.bind('<Double-1>', lambda e: self.open_license())
        self.tree.bind('<<TreeviewSelect>>', lambda e: self._buttons())
        frame.pack(fill='both', expand=True, padx=16, pady=8)
        bar = ttk.Frame(self)
        bar.pack(fill='x', padx=16)
        self.btn = {}
        for key, text, cmd in (('pull', tr('Télécharger'), self.pull), ('cancel', tr('Annuler'), self.cancel_op),
                               ('del', tr('Supprimer'), self.remove), ('use', tr('Utiliser'), self.use),
                               ('plan', tr('Pour la planification'), self.use_plan),
                               ('test', tr('Tester'), self.test), ('unload', tr('Libérer la mémoire'), self.unload),
                               ('lic', tr('Licence'), self.open_license)):
            self.btn[key] = ttk.Button(bar, text=text, command=cmd,
                                       style='Accent.TButton' if key == 'pull' else 'TButton')
            self.btn[key].pack(side='left', padx=(0, 8))
        self.bar = ttk.Progressbar(self, mode='determinate', maximum=100)
        self.bar.pack(fill='x', padx=16, pady=(8, 0))
        self.status = ttk.Label(self, text='', style='Muted.TLabel', wraplength=640, justify='left')
        self.status.pack(anchor='w', padx=16, pady=(2, 4))
        ka = ttk.Frame(self)
        ka.pack(fill='x', padx=16, pady=(0, 16))
        ttk.Label(ka, text=tr('Garder le modèle en mémoire :')).pack(side='left')
        self.ka = tk.StringVar(value=settings.get('ai', 'keep_alive') or '5m')
        ttk.Entry(ka, textvariable=self.ka, width=6).pack(side='left', padx=8)
        ttk.Button(ka, text=tr('Enregistrer'), command=self.save_keep).pack(side='left')
        self.eco = tk.BooleanVar(value=self.ka.get() == '0')
        ttk.Checkbutton(ka, text=tr('Mode économie (libère la mémoire tout de suite)'), variable=self.eco,
                        command=self.toggle_eco).pack(side='left', padx=12)
        hm = ttk.Frame(self)
        hm.pack(fill='x', padx=16, pady=(0, 4))
        self.home = settings.get('ai', 'home')
        self.prev = []  # anciens dossiers de modèles de cette session (source possible d'un déplacement)
        ttk.Label(hm, text=tr("Dossier de l'IA locale :")).pack(side='left')
        self.home_txt = ttk.Label(hm, text=self.home or tr('(non choisi)'), style='Muted.TLabel')
        self.home_txt.pack(side='left', padx=8)
        ttk.Button(hm, text=tr('Choisir…'), command=self.choose_home).pack(side='left')
        self.move_btn = ttk.Button(hm, text=tr('Déplacer les modèles ici'), command=self.move_here)
        self.move_btn.pack(side='left', padx=8)
        if not local_ai.WIN:
            ttk.Label(hm, text=tr("Sur ce système, l'emplacement du programme Ollama n'est pas modifiable (seuls les modèles le sont)."),
                      style='Muted.TLabel').pack(side='left', padx=8)
        md = ttk.Frame(self)
        md.pack(fill='x', padx=16, pady=(0, 16))
        self.mdir = settings.get('ai', 'models_dir')
        self.restart_needed = False  # dossier changé alors qu'Ollama tournait déjà
        ttk.Label(md, text=tr('Dossier des modèles :')).pack(side='left')
        self.mdir_txt = ttk.Label(md, text=self._models(), style='Muted.TLabel')
        self.mdir_txt.pack(side='left', padx=8)
        ttk.Button(md, text=tr('Choisir…'), command=self.choose_models).pack(side='left')
        self.app_warn = ttk.Label(self, text='', foreground=theme.C['danger'], wraplength=640, justify='left')
        self._buttons()

    def _models(self):
        return local_ai.models_dir(self.mdir, self.home)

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
            self.hw_txt.configure(text=tr('Matériel non détecté : choisissez un modèle léger.'))
        else:
            self.rec, why = hardware.recommend(info, model_catalog.CATALOG)
            gpus = ', '.join(f"{x['name']} ({local_ai.human(x['vram'])} VRAM)" if x['vram']
                             else tr('{v} (VRAM inconnue)', v=x['name']) for x in info['gpus']) or tr('aucun détecté (VRAM inconnue)')

            def h(v):
                return local_ai.human(v) if v else 'inconnue'
            self.hw_txt.configure(text=(
                tr('{v} {v2} · CPU : {v3} ({v4} cœurs)\nRAM : {v5} au total, {v6} libre · GPU : {gpus}\nDisque libre ({v7}) :{v8}\n{why}', v=info['os'], v2=info['arch'], v3=info['cpu'], v4=info['cores'], v5=h(info['ram_total']), v6=h(info['ram_free']), gpus=gpus, v7=self._models(), v8=h(info['disk_free']), why=why)))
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
            st['bin'] = local_ai.find_binary(self.home)
            st['ver'] = local_ai.version(base)
            if st['ver']:
                st['installed'] = local_ai.installed(base)
                st['running'] = local_ai.running(base)
        except local_ai.OllamaError as e:
            st['err'] = str(e)
        except Exception:
            self.app.log.exception('état Ollama')
            st['err'] = tr("Impossible de lire l'état d'Ollama.")
        st['app_dir'] = local_ai.app_models_dir() if local_ai.WIN else ''
        self.app.ui(self._state_done, base, st)

    def _state_done(self, base, st):
        if not _alive(self):
            return
        self.base, self.state = base, st
        self._app_dir_warning(st.get('app_dir', ''))
        b, v = st['bin'], st['ver']
        if not v:
            self.restart_needed = False  # service arrêté : le prochain démarrage prendra le bon dossier
        self.ol_txt.configure(text=tr('Programme : {v} · Service : {v2} · {base}', v=b or 'non trouvé', v2=('version ' + v) if v else 'arrêté', base=base)
                                   + (tr('\n{v}', v=st['err']) if st['err'] else ''))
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
                         values=(f'{tier.title()} — {tr(model_catalog.TIER_TEXT[tier])}',) + ('',) * 8)
            for m in (x for x in model_catalog.CATALOG if x['tier'] == tier):
                if _has(run, m['tag']):
                    s = tr('Chargé en mémoire')
                elif _has(names, m['tag']):
                    s = tr('Installé')
                elif budget is not None and m['ram_gb'] > budget:
                    s = tr('Trop lourd pour ce PC')
                else:
                    s = tr('Non installé')
                star = self.rec and self.rec['tag'] == m['tag']
                t.insert(g, 'end', iid=m['tag'], values=(
                    ('★ ' if star else '') + m['tag'] + (tr(' conseillé') if star else ''), m['publisher'], m['params'],
                    f"{m['download_gb']:.1f}", tr('{v} Go', v=m['ram_gb']), m['ctx'], m['license'], tr(m['use']), s))
        extra = [m for m in self.state['installed']
                 if not any(_has({m['name']}, c['tag']) for c in model_catalog.CATALOG)]
        if extra:
            g = t.insert('', 'end', iid='g:imp', open=True, values=(IMPORTED,) + ('',) * 8)
            for m in extra:
                t.insert(g, 'end', iid=m['name'], values=(
                    m['name'], '', '', f"{m['size'] / GB:.1f}", '', '', '', '',
                    tr('Chargé en mémoire') if m['name'] in run else tr('Installé')))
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
                lb.configure(bg=theme.C['accent2'], fg=theme.C['on_accent'])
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
        for k in ('del', 'use', 'plan', 'test'):
            self.btn[k].configure(state=on(free and have))
        self.btn['unload'].configure(state=on(free and have and st['ver']))
        self.btn['lic'].configure(state=on(model_catalog.by_tag(tag or '')))
        self.install_btn.configure(state=on(free and not st['bin']))
        self.start_btn.configure(state=on(free and st['bin'] and not st['ver']))
        self.refresh_btn.configure(state=on(free))
        self.move_btn.configure(state=on(free and local_ai.migration_source(self._models(), self.prev)))

    def _app_dir_warning(self, app_dir):
        """L'application Ollama a son propre dossier des modèles, qui passe avant OLLAMA_MODELS : un écart donne un 404."""
        if app_dir and not local_ai.same_dir(app_dir, self._models()):
            self.app_warn.configure(text=tr("Attention : l'application Ollama lit ses modèles dans {v}, pas dans {v2}. Dans Ollama : Settings → Model location → choisissez {v2}, puis redémarrez Ollama.", v=app_dir, v2=self._models()))
            self.app_warn.pack(fill='x', padx=16, pady=(0, 12), after=self.mdir_txt.master)
        else:
            self.app_warn.pack_forget()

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
                res, err = None, tr("Opération annulée. Relancer le téléchargement le reprendra là où il s'est arrêté.")
            except local_ai.OllamaError as e:
                res, err = None, str(e)
            except Exception:
                self.app.log.exception('IA locale')
                res, err = None, tr('Erreur inattendue (détails dans le journal).')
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
            eta = tr(' — reste ~{v} min', v=max(1, round((total - done) / sp / 60))) if sp > 0 else ''
            self._say(f"{local_ai.human(done)} / {local_ai.human(total)} — {local_ai.human(sp)}/s{eta}")
        else:
            self._say(p.get('status') or '…')

    def cancel_op(self):
        if self.cancel:
            self.cancel.set()
            self._say(tr('Annulation en cours…'))

    # --- Ollama
    def install(self):
        found = local_ai.find_binary(self.home)
        if found:  # jamais d'installation par-dessus l'existant
            self._say(tr("Ollama est déjà installé : {v}. Rien n'est réinstallé.", v=found))
            return self.refresh()
        plan = local_ai.install_plan()
        extra = tr('\n\nCommande : {v}', v=plan['command']) if plan.get('command') else ''
        if plan['kind'] == 'installer' and self.home:
            extra += tr("\n\nDossier d'installation : {v}", v=os.path.join(self.home, 'Ollama'))
        if not messagebox.askyesno(tr('Installer Ollama'), tr('{v}\n\nSource : {v2}{extra}\n\nContinuer ?', v=plan['text'], v2=plan['url'], extra=extra)):
            return
        if plan['kind'] == 'script':
            try:
                self.app.L.open_console(['sh', '-c', plan['command']], os.path.expanduser('~'))
                self._say(tr("Terminal ouvert. Quand c'est fini, cliquez sur « Actualiser »."))
            except Exception as e:
                self.app.log.error('terminal : %s', e)
                messagebox.showerror(tr('IA locale'), tr("Impossible d'ouvrir un terminal. Lancez à la main : {v}", v=plan['command']))
            return
        self._say(tr("Téléchargement de l'installateur officiel…"))
        ev = threading.Event()
        self._run(lambda: local_ai.install(self._progress, ev, self.home), lambda r, e: self._say(e or r), ev)

    def start_service(self):
        b = self.state['bin']
        if not b:
            return
        self._say(tr('Démarrage du service…'))

        def work():
            local_ai.start(b, self._models() if self.mdir or self.home else '')
            for _ in range(20):  # attend jusqu'à ~10 s
                if local_ai.version(self.base):
                    return tr('Service démarré.')
                time.sleep(0.5)
            raise local_ai.OllamaError(tr("Le service ne répond pas encore : cliquez sur « Actualiser » dans un instant."))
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
            messagebox.showwarning(tr('Dossier des modèles'), (
                tr("Ollama tourne encore avec l'ancien dossier. Quittez Ollama (icône près de l'horloge), "
                "puis cliquez sur « Démarrer le service » avant de télécharger.")))
            return
        free = local_ai.free_disk(self._models())
        need = m['download_gb'] * GB
        if free is not None and free < need * 1.2:
            messagebox.showwarning(tr('Espace disque'), tr('Espace insuffisant : {v} libres, {v2} nécessaires (marge comprise).', v=local_ai.human(free), v2=local_ai.human(need * 1.2)))
            return
        warn = tr("SANS RESTRICTION : ce modèle a ses filtres de refus retirés. Il peut produire du contenu "
                  "dangereux ou faux sans prévenir ; vous restez responsable de son usage.") + '\n\n' if m.get('uncensored') else ''
        if not messagebox.askyesno(tr('Télécharger un modèle'), warn + (
                tr("Modèle : {tag}\nTaille : environ {v:.1f} Go\nLicence : {v2}\nLien : {v3}\nDossier : {v4}\nEspace libre :{v5}\n\nLe téléchargement peut être long ; s'il est interrompu, le relancer le reprend. Continuer ?", tag=tag, v=m['download_gb'], v2=m['license'], v3=m['license_url'], v4=self._models(), v5=local_ai.human(free) if free is not None else 'inconnu'))):
            return
        self._say(tr('Téléchargement démarré…'))
        ev = threading.Event()
        self._run(lambda: local_ai.pull(self.base, tag, self._progress, ev),
                  lambda r, e: self._say(e or tr('{tag} téléchargé. Vous pouvez le tester.', tag=tag)), ev)

    def remove(self):
        tag = self._sel()
        if tag and messagebox.askyesno(tr('Supprimer'), tr('Supprimer {tag} de cet ordinateur ? Il faudra le retélécharger.', tag=tag)):
            self._run(lambda: local_ai.delete(self.base, tag), lambda r, e: self._say(e or tr('{tag} supprimé.', tag=tag)))

    def use(self):
        tag = self._sel()
        if not tag:
            return
        try:
            settings.put('ai', 'provider', 'local')
            settings.put('ai', 'model', tag)
        except (ValueError, OSError) as e:
            self.app.log.error('réglages : %s', e)
            return messagebox.showerror(tr('IA locale'), tr("Impossible d'enregistrer le réglage."))
        self._say(tr('Assistant IA activé avec {tag} (local, rien ne quitte ce PC).', tag=tag))
        self._steps()

    def test(self):
        tag = self._sel()
        if not tag:
            return
        ka = settings.ai_config()['keep_alive'] or '5m'
        self._say(tr('Test de {tag}… (le premier chargement peut prendre du temps)', tag=tag))

        def done(r, e):
            if e:
                return self._say(e)
            self.tested = True
            self._say(tr('Réponse : « {v} » en {v2} s. Le modèle fonctionne.', v=r[0][:120] or '(vide)', v2=r[1]))
        self._run(lambda: local_ai.test(self.base, tag, ka), done)

    def unload(self):
        tag = self._sel()
        if tag:
            self._run(lambda: local_ai.unload(self.base, tag), lambda r, e: self._say(e or tr('Mémoire libérée.')))

    def use_plan(self):
        """Modèle léger pour les tours de l'agent (choix des recherches) ; le modèle principal garde l'analyse."""
        tag = self._sel()
        if not tag:
            return
        same = tag == settings.ai_config()['model']
        try:
            settings.put('ai', 'plan_model', '' if same else tag)
        except (ValueError, OSError) as e:
            self.app.log.error('réglages : %s', e)
            return messagebox.showerror(tr('IA locale'), tr("Impossible d'enregistrer le réglage."))
        self._say(tr('Planification : même modèle que l’analyse.') if same else
                  tr("Planification de l'agent confiée à {tag} ; l'analyse finale reste au modèle principal.", tag=tag))

    # --- Heretic (optionnel, jamais lancé sans clic)
    def set_engine(self):
        try:
            settings.put('ai', 'engine', self.engine.get())
        except (ValueError, OSError) as e:
            self.app.log.error('réglages : %s', e)
            return messagebox.showerror(tr('IA locale'), tr("Impossible d'enregistrer le réglage."))
        self._engine_view()

    def _engine_view(self):
        e = self.engine.get()
        if e == 'ollama':
            return self.her.pack_forget()
        self.her.pack(fill='x', padx=16, pady=(8, 0), after=self.eng_bar)
        note = tr("Heretic ne répond pas aux questions : il retire les refus d'un modèle Hugging Face et l'enregistre "
                  "dans un dossier. Noctule l'utilise ensuite via « Importer dans Ollama… ».")
        if e == 'heretic':
            note += ' ' + tr("Sans Ollama, servez ce dossier avec un serveur local compatible OpenAI et réglez l'assistant "
                             "sur le fournisseur openai avec une adresse http://localhost:…")
        self.her_txt.configure(text=note)

    def heretic_check(self):
        self._say(tr('Vérification de Heretic…'))
        self._run(heretic.detect, lambda r, e: self._say(e or self._her_state(r)))

    def _her_state(self, r):
        out = [tr('Heretic installé : {v}.', v=r['bin']) if r['bin'] else tr('Heretic non installé.')]
        if 'python' in r['problems']:
            out.append(tr('Python {v} ou plus requis (actuel : {v2}).', v='.'.join(map(str, heretic.MIN_PY)),
                          v2='.'.join(map(str, sys.version_info[:2]))))
        if 'torch' in r['problems']:
            out.append(tr('PyTorch absent (installé avec Heretic).'))
        elif 'gpu' in r['problems']:
            out.append(tr('PyTorch {v} sans GPU (CUDA ou Metal) : la préparation prendra des heures.', v=r['torch']))
        else:
            out.append(tr('PyTorch {v}, accélération {v2}.', v=r['torch'], v2=r['gpu']))
        return ' '.join(out)

    def _console(self, args, cwd, msg):
        try:
            self.app.L.open_console(args, cwd)
            self._say(msg)
        except Exception as e:
            self.app.log.error('terminal : %s', e)
            messagebox.showerror(tr('IA locale'), tr("Impossible d'ouvrir un terminal. Lancez à la main : {v}", v=' '.join(args)))

    def heretic_install(self):
        if heretic.find():
            return self._say(tr("Heretic est déjà installé. Rien n'est réinstallé."))
        args = heretic.install_args()
        if not messagebox.askyesno(tr('Installer Heretic'), tr(
                "Heretic sera installé avec pip dans ce Python ({v}). Il télécharge PyTorch et d'autres paquets "
                "(plusieurs Go). Licence AGPL-3.0 ; le dépôt est archivé (plus de mises à jour).\n\n"
                "Commande : {v2}\n\nContinuer ?", v=sys.executable, v2=' '.join(args))):
            return
        self._console(args, os.path.expanduser('~'), tr("Terminal ouvert. Quand c'est fini, cliquez sur « Vérifier »."))

    def heretic_prepare(self):
        exe = heretic.find()
        if not exe:
            return messagebox.showinfo(tr('Heretic'), tr("Heretic n'est pas installé : cliquez sur « Installer Heretic »."))
        mid = simpledialog.askstring(tr('Préparer un modèle'), tr(
            'Modèle Hugging Face à préparer (ex. Qwen/Qwen3-4B-Instruct-2507) :'), parent=self)
        if not mid:
            return
        try:
            args = heretic.prepare_args(mid, exe)
        except ValueError:
            return messagebox.showerror(tr('Heretic'), tr('Identifiant invalide : attendu « éditeur/modèle ».'))
        if not messagebox.askyesno(tr('Préparer un modèle'), tr(
                "Heretic va télécharger {v} depuis Hugging Face puis le modifier (retrait des refus). Le modèle "
                "obtenu peut produire du contenu dangereux ou faux ; vous restez responsable de son usage. "
                "Compter de 30 min (GPU) à plusieurs heures (CPU).\n\nÀ la fin, choisissez « Save the model to a "
                "local folder », puis utilisez « Importer dans Ollama… ».\n\nContinuer ?", v=mid)):
            return
        self._console(args, self.home or os.path.expanduser('~'), tr('Heretic tourne dans le terminal (questions en anglais).'))

    def heretic_import(self):
        ollama = local_ai.find_binary(self.home)
        if not ollama or not self.state['ver']:
            return messagebox.showinfo(tr('Heretic'), tr("Ollama doit être installé et démarré pour importer un modèle."))
        folder = filedialog.askdirectory(title=tr('Dossier du modèle enregistré par Heretic'), parent=self)
        if not folder:
            return
        arch, err = heretic.check_folder(folder)
        if err:
            return messagebox.showerror(tr('Heretic'), {
                'config': tr('config.json introuvable : ce dossier ne contient pas de modèle.'),
                'weights': tr('Aucun fichier .safetensors : fusionnez et enregistrez le modèle complet dans Heretic.'),
                'arch': tr("Architecture {v} non importable par Ollama : servez-la avec un serveur compatible OpenAI.", v=arch),
            }[err])
        name = simpledialog.askstring(tr('Importer dans Ollama'), tr('Nom du modèle dans Ollama (ex. qwen3-heretic:4b) :'),
                                      parent=self)
        if not name:
            return
        try:
            args, _ = heretic.import_args(folder, name.strip().lower(), ollama)
        except ValueError:
            return messagebox.showerror(tr('Heretic'), tr('Nom invalide (lettres minuscules, chiffres, . _ - et :).'))
        if messagebox.askyesno(tr('Importer dans Ollama'), tr(
                "Ollama va convertir {v} ({v2}) en {v3}, quantifié en q4_K_M (plusieurs Go sur le disque).\n\n"
                "Commande : {v4}\n\nContinuer ?", v=folder, v2=arch, v3=name, v4=' '.join(args))):
            self._console(args, os.path.expanduser('~'), tr("Import en cours dans le terminal. Ensuite, cliquez sur « Actualiser »."))

    # --- dossier des modèles
    def choose_models(self):
        if self.busy:
            return
        path = filedialog.askdirectory(parent=self, title=tr('Dossier des modèles'), initialdir=self._models(),
                                       mustexist=False)
        if path:
            self.set_models(path)

    def set_models(self, path):
        try:
            path = local_ai.check_models_dir(path)
            settings.put('ai', 'models_dir', path)
        except local_ai.OllamaError as e:
            return messagebox.showerror(tr('Dossier des modèles'), str(e))
        except (ValueError, OSError) as e:
            self.app.log.error('models_dir : %s', e)
            return messagebox.showerror(tr('Dossier des modèles'), tr("Impossible d'enregistrer le réglage."))
        self.prev.append(self._models())
        self.mdir = path
        self._applied(tr('Dossier des modèles : {path}. Les modèles déjà téléchargés restent dans l’ancien dossier.', path=path))

    def choose_home(self):
        if self.busy:
            return
        path = filedialog.askdirectory(parent=self, title=tr("Dossier de l'IA locale"),
                                       initialdir=self.home or os.path.dirname(self._models()), mustexist=False)
        if path:
            self.set_home(path)

    def set_home(self, path):
        try:
            path = local_ai.check_models_dir(path)
            # models_dir explicite : gardé s'il contient déjà des modèles (ou si le dossier choisi en contient directement),
            # sinon vidé pour que les modèles aillent dans <dossier>/models
            keep = next((d for d in (self.mdir, path) if local_ai.has_models(d)), '')
            settings.put('ai', 'home', path)
            settings.put('ai', 'models_dir', keep)
        except local_ai.OllamaError as e:
            return messagebox.showerror(tr("Dossier de l'IA locale"), str(e))
        except (ValueError, OSError) as e:
            self.app.log.error('home : %s', e)
            return messagebox.showerror(tr("Dossier de l'IA locale"), tr("Impossible d'enregistrer le réglage."))
        self.prev.append(self._models())
        self.home, self.mdir = path, keep
        self.home_txt.configure(text=path)
        msg = tr("Dossier de l'IA locale : {path}. Modèles dans {v}.", path=path, v=self._models())
        if local_ai.migration_source(self._models(), self.prev):
            msg += tr(' Des modèles existent ailleurs : « Déplacer les modèles ici » les rapatrie.')
        self._applied(msg)

    def move_here(self):
        dst = self._models()
        src = local_ai.migration_source(dst, self.prev)
        if self.busy or not src:
            return
        if local_ai.version(self.base):
            return messagebox.showwarning(tr('Déplacer les modèles'), tr("Ollama tourne : quittez-le (icône près de l'horloge), puis réessayez."))
        size = sum(s for _, s in local_ai.model_files(src))
        if not messagebox.askyesno(tr('Déplacer les modèles'), tr("Source : {v}\nDestination : {v2}\nTaille : {v3}\n\nLes fichiers sont déplacés, jamais écrasés. Sur un autre disque, chaque fichier est copié et vérifié avant d'être supprimé de la source. Continuer ?", v=src, v2=dst, v3=local_ai.human(size))):
            return
        self._say(tr('Déplacement des modèles…'))
        ev = threading.Event()

        def done(r, e):
            self._say(e or tr('{n} fichier(s) déplacé(s) vers {v}. Cliquez sur « Démarrer le service ».', n=r['moved'], v=dst))
        self._run(lambda: local_ai.move_models(src, dst, self._progress, ev), done, ev)

    def _applied(self, msg):
        path = self._models()
        self.mdir_txt.configure(text=path)
        self._app_dir_warning(self.state.get('app_dir', ''))
        if local_ai.WIN and messagebox.askyesno(tr('Dossier des modèles'), (
                tr("Enregistrer aussi ce dossier dans la variable Windows OLLAMA_MODELS de votre compte ?\n"
                "Ollama l'utilisera même lancé hors de Noctule (au démarrage de Windows). Pas besoin des droits "
                "administrateur."))):
            try:
                local_ai.remember_models_dir(path)
                msg += tr(' Variable OLLAMA_MODELS enregistrée.')
            except (local_ai.OllamaError, OSError, subprocess.SubprocessError) as e:
                msg += f' {e}'
        if self.state['ver']:
            self.restart_needed = True
            msg += tr(' Ollama tourne déjà : quittez-le puis cliquez sur « Démarrer le service ».')
        self._say(msg)
        self.hw_started = False  # espace disque du nouveau dossier
        self.refresh()

    # --- keep_alive
    def save_keep(self):
        v = self.ka.get().strip() or '5m'
        if not re.fullmatch(KEEP_ALIVE, v):
            return messagebox.showwarning(tr('Durée'), tr('Durée invalide : exemples 5m, 30s, 1h, ou 0.'))
        try:
            settings.put('ai', 'keep_alive', v)
        except (ValueError, OSError) as e:
            self.app.log.error('keep_alive : %s', e)
            return messagebox.showerror(tr('IA locale'), tr("Impossible d'enregistrer le réglage."))
        self.eco.set(v == '0')
        self._say(tr('Durée en mémoire enregistrée : {v}.', v=v))

    def toggle_eco(self):
        self.ka.set('0' if self.eco.get() else '5m')
        self.save_keep()
