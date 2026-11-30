"""Test léger de AssistantPage : faux app, base temporaire, aucun réseau, config.ini non lue."""
import logging
import os
import queue
import tempfile
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox

import intel
import settings
import store
import theme

root = tk.Tk()
root.withdraw()
tmp = tempfile.TemporaryDirectory()
db = store.Store(os.path.join(tmp.name, 't.db'))
inv = db.create('E1', 'jdoe', scope='public')
db.add_entity(inv, 'pseudo', 'john.doe')
db.add_entity(inv, 'pseudo', 'john_doe42')
db.add_entity(inv, 'email', 'a@corp.fr')


class FakeApp:
    log = logging.getLogger('test')
    active = inv
    q = queue.Queue()

    def __init__(self):
        self.db = db
        self.fonts = {k: tkfont.Font(root=root, size=10) for k in ('base', 'title', 'h2', 'mono', 'big')}

    def ui(self, f, *a):
        self.q.put((f, a))

    def pump(self):
        while not self.q.empty():
            f, a = self.q.get()
            f(*a)

    def secrets(self):
        return []

    def show(self, name):
        pass


app = FakeApp()
root.fonts = app.fonts
theme.apply(root)
settings.ai_config = lambda: {'provider': ''}  # assistant désactivé
messagebox.askyesno = lambda *a, **k: True
messagebox.showinfo = lambda *a, **k: None


def wait():
    import time
    end = time.time() + 10
    while time.time() < end and page.busy:
        app.pump()
        root.update()
        time.sleep(0.02)
    app.pump()


page = intel.AssistantPage(root, app)
page.pack()
page.refresh()
assert [page.nb.tab(t, 'text') for t in page.nb.tabs()] == ['Discussion', 'Suggestions', 'Analyse par lots']
assert page.choices.winfo_manager() == 'pack'  # écran des 3 choix conservé
page.correlations()  # marche sans IA
wait()
assert len(page.sug_tree.get_children()) == 2, page.sugs  # domaine, lien pseudo proche
page.sug_tree.selection_set(page.sug_tree.get_children())
page.add_selection()
assert len(page.sug_tree.get_children()) == 0
assert len(db.links(inv)) == 1 and any(e['value'] == 'corp.fr' for e in db.entities(inv))
page.ai_suggest()  # désactivé : rien n'est lancé
assert not page.busy
page.inv_tree.selection_set(inv)
page.run_batch()
wait()
assert page.res_tree.get_children() == (inv,)
page.res_tree.selection_set(inv)
page.to_suggestions()
assert page.sug_inv == inv
page.sug_tree.selection_set(page.sug_tree.get_children()[:0])
page.new_chat()
assert page.history == []
# une opération qui se termine pendant la confirmation ne change pas ce qui est ajouté
page._set_sugs(inv, [{'type': 'entity', 'kind': 'pseudo', 'value': 'choisi', 'confidence': 'hypothèse',
                      'reason': 'r', 'source': 's'}])
page.sug_tree.selection_set(page.sug_tree.get_children())
other = [{'type': 'entity', 'kind': 'pseudo', 'value': 'injecté', 'confidence': 'hypothèse', 'reason': 'r',
          'source': 's'}]
messagebox.askyesno = lambda *a, **k: (page._set_sugs(inv, other), True)[1]
page.add_selection()
vals = {e['value'] for e in db.entities(inv)}
assert 'choisi' in vals and 'injecté' not in vals and page.sugs == other
messagebox.askyesno = lambda *a, **k: True
# historique re-masqué avec les secrets actuels avant envoi
captured, real_ask = [], intel.assistant.ask
intel.assistant.ask = lambda cfg, q, data=None, history=None, **k: captured.append((q, history)) or 'ok'
settings.ai_config = lambda: {'provider': 'local'}
app.secrets = lambda: ['S3CRET-KEY']
page.history = [{'role': 'user', 'content': 'clé S3CRET-KEY'}, {'role': 'assistant', 'content': 'ok'}]
page.q.insert('1.0', 'suite')
page.send()
wait()
assert captured and 'S3CRET-KEY' not in str(captured), captured
intel.assistant.ask, settings.ai_config = real_ask, (lambda: {'provider': ''})
page.destroy()
root.destroy()
tmp.cleanup()
print('test_assistant_page OK')
