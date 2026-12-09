"""Test léger de FilePage : faux app, base temporaire, aucun réseau, aucun navigateur ouvert."""
import logging
import os
import queue
import tempfile
import time
import tkinter as tk
import tkinter.font as tkfont

from PIL import Image

import intel
import store
import theme

root = tk.Tk()
root.withdraw()
tmp = tempfile.TemporaryDirectory()
db = store.Store(os.path.join(tmp.name, 't.db'))
OPENED = []
intel.webbrowser.open = OPENED.append


class FakeApp:
    log = logging.getLogger('test')
    active = None
    q = queue.Queue()

    def __init__(self):
        self.db = db
        self.fonts = {k: tkfont.Font(root=root, size=10) for k in ('base', 'title', 'h2', 'mono', 'big')}
        self.asked = []

    def ui(self, f, *a):
        self.q.put((f, a))

    def pump(self):
        while not self.q.empty():
            f, a = self.q.get()
            f(*a)

    def ensure_investigation(self, target, categories=''):
        self.asked.append(target)
        self.active = db.create(target, target, categories=categories, scope='test')
        return self.active

    def notify(self, *a):
        pass


app = FakeApp()
root.fonts = app.fonts
theme.apply(root)
page = intel.FilePage(root, app)


def load(path):
    page.load(path)
    end = time.time() + 10
    while time.time() < end and page.status.cget('text') == intel.tr('Lecture…'):
        app.pump()
        root.update()
        time.sleep(0.02)


# photo avec GPS : lignes, carte, ajout à une nouvelle investigation (nom du fichier, jamais le chemin)
img = Image.new('RGB', (10, 10))
ex = Image.Exif()
ex[0x0110] = 'Pixel 9'
g = ex.get_ifd(0x8825)
g[1], g[2], g[3], g[4] = 'N', (48.0, 51.0, 30.0), 'E', (2.0, 17.0, 40.0)
photo = os.path.join(tmp.name, 'vacances.jpg')
img.save(photo, exif=ex)
load(photo)
rows = [page.tree.set(i, 'valeur') for i in page.tree.get_children()]
assert 'Pixel 9' in rows and '48.858333,2.294444' in rows, rows
assert '2' in page.status.cget('text') and page.map_btn.winfo_manager() == 'pack'
page.open_map()
assert OPENED[-1].startswith('https://www.openstreetmap.org/?mlat=48.858333&mlon=2.294444'), OPENED
# « Cartes et satellites » : page Enrichissement lancée sur les coordonnées (module liens, sans requête)
assert page.geo_btn.winfo_manager() == 'pack'
shown, enr = [], type('E', (), {'analysed': 0})()
enr.var = __import__('tkinter').StringVar(root)
enr.analyse = lambda: setattr(enr, 'analysed', enr.analysed + 1)
app.show, app.pages = shown.append, {'enrich': enr}
page.open_geo()
assert shown == ['enrich'] and enr.var.get() == '48.858333, 2.294444' and enr.analysed == 1
page.add()
inv = app.active
assert app.asked == ['vacances.jpg'] and str(page.add_btn.cget('state')) == 'disabled'
ents = {(e['kind'], e['value']) for e in db.entities(inv)}
assert ('fichier', 'vacances.jpg') in ents and ('appareil', 'Pixel 9') in ents, ents
assert not any(tmp.name in e['value'] for e in db.entities(inv))
assert any(e['kind'] == 'fichier' for e in db.events(inv))

# 2e fichier : investigation active réutilisée ; fichier sans métadonnées ; fichier illisible
clean = os.path.join(tmp.name, 'propre.png')
Image.new('RGB', (4, 4)).save(clean)
load(clean)
assert page.map_btn.winfo_manager() == page.geo_btn.winfo_manager() == '' and 'Aucune' in page.status.cget('text')
page.add()
assert app.asked == ['vacances.jpg'] and ('fichier', 'propre.png') in {(e['kind'], e['value']) for e in db.entities(inv)}
bad = os.path.join(tmp.name, 'casse.jpg')
open(bad, 'wb').write(b'nope')
load(bad)
assert 'illisible' in page.status.cget('text') and str(page.add_btn.cget('state')) == 'disabled'

# liens d'analyse en ligne : ouverts seulement au clic
assert len(OPENED) == 1
root.destroy()
print('OK - page Fichier / image')
