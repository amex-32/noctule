import os
import tempfile
import time
import tkinter as tk

import graph
import store
import theme

# --- layout
ids = list(range(10))
edges = [(i, i + 1) for i in range(5)]
a, b = graph.layout(ids, edges, 800, 600), graph.layout(ids, edges, 800, 600)
assert a == b, 'layout non déterministe'
assert all(40 <= x <= 760 and 40 <= y <= 560 for x, y in a.values()), 'hors boîte'
assert graph.layout([], [], 800, 600) == {}
assert list(graph.layout([7], [], 800, 600)) == [7]
t0 = time.time()
big = graph.layout(range(300), [(i, (i * 7) % 300) for i in range(300)], 1000, 800)
assert time.time() - t0 < 2, f'trop lent : {time.time() - t0:.2f}s'
assert all(40 <= x <= 960 and 40 <= y <= 760 for x, y in big.values())


# --- GUI
class FakeApp:
    def __init__(self, root, db, inv):
        self.db, self.active, self.fonts, self.L, self.log = db, inv, root.fonts, None, None
        self.shown = []

    def set_active(self, i):
        pass

    def show(self, name):
        self.shown.append(name)

    def ui(self, fn, *a):
        fn(*a)

    def secrets(self):
        return []


class Ev:
    def __init__(self, x, y, delta=0, num=0, state=0):
        self.x, self.y, self.delta, self.num, self.state = x, y, delta, num, state


root = tk.Tk()
root.withdraw()
theme.apply(root)
root.geometry('1100x700')
with tempfile.TemporaryDirectory() as d:
    db = store.Store(os.path.join(d, 't.db'))
    inv = db.create('test', 'cible-x')
    e1 = db.add_entity(inv, 'cible', 'cible-x', 'vérifié', 'saisie')
    e2 = db.add_entity(inv, 'pseudo', 'alice', 'possible')
    e3 = db.add_entity(inv, 'nom', 'Alice Martin', 'hypothèse')
    db.link(inv, e1, e2, 'utilise', 'possible')
    db.link(inv, e1, e3, 'nommé', 'hypothèse')
    db.add_results(inv, 'sherlock', ['https://exemple.org/alice'])
    app = FakeApp(root, db, inv)
    page = graph.GraphPage(root, app)
    page.pack(fill='both', expand=True)
    page.refresh()
    root.update()
    assert set(page.node_r) == {e1, e2, e3}
    page.add_profiles()
    prof = [e for e in db.entities(inv) if e['kind'] == 'profil']
    assert prof and prof[0]['confidence'] == 'possible'
    assert len(page.node_r) == 4
    page.fc['hypothèse'].set(False)
    page.redraw()
    assert e3 not in page.node_r and e1 in page.node_r, 'filtre hypothèse inactif'
    assert all(page.lnks[ln]['dst'] != e3 for ln in page.edge_items), 'lien hypothèse affiché'
    page.fc['hypothèse'].set(True)
    page.redraw()
    z, p = page.zoom, dict(page.pos)
    page._wheel(Ev(300, 300, delta=120))
    assert page.zoom > z and page.pos != p
    page._press(Ev(*map(int, (page.canvas.canvasx(0) * 0 + page.pos[e2][0] - page.canvas.canvasx(0),
                             page.pos[e2][1] - page.canvas.canvasy(0)))))
    assert page.sel == e2
    page.fit()
    page.relayout()
    page.app.active = None
    page.refresh()
    root.update()
    page.destroy()
root.destroy()
print('OK - graphe')
