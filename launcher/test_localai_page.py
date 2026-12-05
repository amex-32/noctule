"""Test de la page IA locale : faux app, aucun réseau, aucun écrit dans config.ini."""
import logging
import os
import queue
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

import hardware
import local_ai
import localai_page as lp
import model_catalog as mc
import theme

root = tk.Tk()
root.withdraw()


class FakeApp:
    log = logging.getLogger('test')
    L = None

    def __init__(self):
        self.fonts = {k: tkfont.Font(root=root, size=10) for k in ('base', 'title', 'h2', 'mono', 'big')}

    q = queue.Queue()

    def ui(self, f, *a):  # comme l'app : le fil Tk exécute, les threads déposent
        self.q.put((f, a))

    def pump(self):
        while not self.q.empty():
            f, a = self.q.get()
            f(*a)

    def show(self, name):
        pass


app = FakeApp()
root.fonts = app.fonts
theme.apply(root)

INFO = {'os': 'Windows', 'arch': 'AMD64', 'cpu': 'Test CPU', 'cores': 8, 'ram_total': 32 * 1024 ** 3,
        'ram_free': 16 * 1024 ** 3, 'gpus': [{'name': 'GPU test', 'vram': None, 'kind': 'other'}],
        'disk_free': 500 * 1024 ** 3}
hardware.detect = lambda *a, **k: INFO
local_ai.version = lambda *a, **k: '0.0-test'
local_ai.find_binary = lambda *a: 'C:/ollama/ollama.exe'
local_ai.installed = lambda *a, **k: [
    {'name': 'qwen3:8b', 'size': 5 * 1024 ** 3, 'modified': '', 'details': {}},
    {'name': 'monmodele:1b', 'size': 1024 ** 3, 'modified': '', 'details': {}}]
local_ai.running = lambda *a, **k: [{'name': 'qwen3:8b', 'size': 1, 'size_vram': 0, 'expires': ''}]

page = lp.LocalAIPage(root, app)
page.pack()
page.refresh()
end = time.time() + 10
while time.time() < end and not (page.hw_info and page.state['ver']):
    app.pump()
    root.update()
    time.sleep(0.02)
app.pump()
root.update()
assert page.hw_info and page.state['ver'] == '0.0-test'
items = set(page.tree.get_children('g:LITE') + page.tree.get_children('g:STANDARD') + page.tree.get_children('g:ADVANCED'))
assert items == {m['tag'] for m in mc.CATALOG}, items
assert page.tree.get_children('g:imp') == ('monmodele:1b',)
assert page.tree.set('qwen3:8b', 'state') == 'Chargé en mémoire'
assert 'Installé' == page.tree.set('monmodele:1b', 'state')
assert str(page.install_btn['state']) == 'disabled'  # déjà installé : pas de réinstallation
assert str(page.start_btn['state']) == 'disabled'  # service déjà démarré
page.tree.selection_set('llama3.2:3b')
root.update()
assert str(page.btn['pull']['state']) == 'normal' and str(page.btn['del']['state']) == 'disabled'
import re
assert all(re.fullmatch(lp.KEEP_ALIVE, v) for v in ('0', '5m', '30s', '1h'))
assert not any(re.fullmatch(lp.KEEP_ALIVE, v) for v in ('30', '-1', '5m;x', '5 m'))  # sans unité : refusé par Ollama
# dossier des modèles : validé, enregistré, Ollama à relancer s'il tournait (rien dans config.ini)
import tempfile
from tkinter import messagebox
saved = {}
lp.settings.put = lambda s, k, v: saved.__setitem__((s, k), v)
messagebox.askyesno = lambda *a, **k: False  # ne touche pas à la variable Windows
messagebox.showerror = lambda *a, **k: saved.__setitem__('err', a[1])
with tempfile.TemporaryDirectory() as d:
    target = os.path.join(d, 'modeles')
    page.set_models(target)
    assert saved[('ai', 'models_dir')] == target and os.path.isdir(target)
    assert page._models() == target and page.mdir_txt['text'] == target and page.restart_needed
    f = os.path.join(d, 'fichier')
    open(f, 'w').close()
    page.set_models(f)
    assert 'dossier' in saved['err'] and page.mdir == target
# dossier de l'IA locale : models_dir vidé s'il est vide, <dossier>/models utilisé ; models_dir avec modèles gardé
with tempfile.TemporaryDirectory() as d:
    saved.clear()
    page.mdir = os.path.join(d, 'vide')
    os.makedirs(page.mdir)
    home = os.path.join(d, 'ia')
    page.set_home(home)
    assert saved[('ai', 'home')] == home and saved[('ai', 'models_dir')] == ''
    assert page._models() == os.path.join(home, 'models') and page.home_txt['text'] == home
    old = os.path.join(d, 'ancien')
    os.makedirs(os.path.join(old, 'manifests', 'x'))
    open(os.path.join(old, 'manifests', 'x', 'm'), 'w').close()
    page.mdir = old
    page.set_home(home)
    assert saved[('ai', 'models_dir')] == old and page._models() == old  # compatibilité : modèles existants gardés
# avertissement : dossier de l'application Ollama différent du dossier de Noctule
page._app_dir_warning(os.path.join(page._models(), 'ailleurs'))
assert page.app_warn.winfo_manager() and 'Model location' in page.app_warn.cget('text')
page._app_dir_warning(page._models())
assert not page.app_warn.winfo_manager()
page._app_dir_warning('')
assert not page.app_warn.winfo_manager()
page.destroy()
root.destroy()
print('test_localai_page OK')
