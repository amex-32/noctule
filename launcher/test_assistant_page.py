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

    def set_active(self, inv_id):
        self.active = inv_id

    def show(self, name):
        pass


app = FakeApp()
root.fonts = app.fonts
theme.apply(root)
settings.ai_config = lambda: {'provider': ''}  # assistant désactivé
intel.local_ai.installed = lambda base='': (_ for _ in ()).throw(OSError('hors ligne'))  # jamais de réseau
settings.put = lambda *a, **k: PUT.append(a)
PUT = []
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
# l'IA lance un outil installé sur une cible connue, reçoit le résultat, puis conclut
class FakeL:
    TOOLS = [{'name': 'Sherlock', 'input': 'pseudo', 'folder': 'sherlock'}]
    runs = []
    tool_folder = staticmethod(lambda t: tmp.name)
    normalize_target = staticmethod(lambda kind, raw: raw.strip())
    TOR_PORT = 9050
    ensure_tor = staticmethod(lambda on_line: False)  # pas de Tor dans le test : accès direct signalé

    @staticmethod
    def execute(tool, raws, cancel=None):
        FakeL.runs.append((tool['name'], raws))
        return 0, None, ['https://github.com/john.doe']


app.L = FakeL
intel.agent.search = lambda q, **k: (0, [])  # mode auto : pas de vraie requête réseau dans le test
intel.agent.read_page = lambda u, **k: (-1, 'HTTP 404')
# historique re-masqué avec les secrets actuels avant envoi
captured, real_ask = [], intel.assistant.ask
intel.assistant.ask = lambda cfg, q, data=None, history=None, **k: captured.append((q, history)) or 'ok'
settings.ai_config = lambda: {'provider': 'local'}
app.secrets = lambda: ['S3CRET-KEY']
page.history = [{'role': 'user', 'content': 'clé S3CRET-KEY'}, {'role': 'assistant', 'content': 'ok'}]
page.q.insert('1.0', 'suite')
page.send()
assert page.prog.winfo_manager() and 'Question : suite' in page.out.get('1.0', 'end')  # suivi visible tout de suite
wait()
assert captured and 'S3CRET-KEY' not in str(captured), captured
# suivi : barre visible pendant l'attente, puis durée affichée et barre masquée
root.update()
assert not page.prog.winfo_manager() and page.status.cget('text').startswith('Réponse reçue en'), page.status.cget('text')
answers = iter(['Je vérifie.\n```run\n[{"tool": "Sherlock", "target": "john.doe"}, '
                '{"tool": "Sherlock", "target": "inconnu"}]\n```', 'Profil probable.', 'Profil GitHub confirmé.'])
captured.clear()
intel.assistant.ask = lambda cfg, q, data=None, history=None, **k: captured.append((q, k)) or next(answers)
page.history = []
page.q.delete('1.0', 'end')
page.q.insert('1.0', 'approfondis')
page.send()
wait()
root.update()
assert FakeL.runs == [('Sherlock', ['john.doe'])], FakeL.runs  # « inconnu » absent des données : refusé
assert '```run' in captured[0][1]['extra_system'] and 'github.com/john.doe' in captured[1][0]
assert 'refusé' in captured[1][0]
assert captured[-1][0] == intel.agent.REVIEW  # relecture critique avant la réponse finale
out = page.out.get('1.0', 'end')
assert 'Profil GitHub confirmé.' in out and 'Sherlock : john.doe (1 lien(s))' in out and '```' not in out, out
assert 'https://github.com/john.doe' in {r['value'] for r in db.results(inv)}
page.use_tools.set(False)
captured.clear()
answers = iter(['```run\n[{"tool": "Sherlock", "target": "john.doe"}]\n```'])
page.q.insert('1.0', 'encore')
page.send()
wait()
assert captured[0][1]['extra_system'] == '' and len(FakeL.runs) == 1  # case décochée : aucun outil
intel.assistant.ask, settings.ai_config = real_ask, (lambda: {'provider': ''})
# aide grisée : la valeur reste vide, l'étiquette suit le contenu et le focus
sv = tk.StringVar()
ent = tk.Frame(root)
e = __import__('tkinter.ttk', fromlist=['ttk']).Entry(ent, textvariable=sv)
e.pack()
txt = tk.Text(ent, height=3)
txt.pack()
ent.pack()
theme.hint(e, 'ex. : exemple.com')
theme.hint(txt, 'Posez une question')
root.update()
shown = lambda w: bool(w._hint.place_info())
assert shown(e) and shown(txt) and e.get() == '' and txt.get('1.0', 'end-1c') == ''
sv.set('abc')
txt.insert('1.0', 'x')
root.update()
assert not shown(e) and not shown(txt) and e.get() == 'abc'
sv.set('')
txt.delete('1.0', 'end')
root.update()
assert shown(e) and shown(txt) and e.get() == ''
e.event_generate('<FocusIn>')
assert not shown(e)
e.event_generate('<FocusOut>')
assert shown(e) and e.get() == ''
ent.destroy()
# la question de l'assistant porte une aide
page.q.delete('1.0', 'end')
root.update()
assert page.q._hint.cget('text').startswith('Posez une question') and shown(page.q)
# sélecteur d'investigation : sans investigation, envoi et analyses désactivés + message
app.active = None
page.refresh()
assert str(page.send_btn['state']) == 'disabled' and str(page.corr_btn['state']) == 'disabled'
assert page.need_inv.winfo_manager() == 'pack' and page.inv_var.get() == ''
assert list(page.inv_cb['values']) == ['E1']
page.inv_var.set('E1')
page._pick_inv()
assert app.active == inv and str(page.send_btn['state']) == 'normal' and page.need_inv.winfo_manager() == ''
# modèles : local = liste d'Ollama, modèle configuré absent marqué ; erreur = valeur conservée
settings.ai_config = lambda: {'provider': 'local', 'model': 'b:2', 'endpoint': ''}
intel.local_ai.installed = lambda base='': [{'name': 'a:1'}, {'name': 'c:3'}]
page.refresh()
wait_ui = lambda: [app.pump() or root.update() or __import__('time').sleep(0.05) for _ in range(10)]
wait_ui()
assert list(page.model_cb['values']) == ['a:1', 'c:3', 'b:2' + page.ABSENT], page.model_cb['values']
assert page.model_var.get() == 'b:2' + page.ABSENT and 'IA locale' in page.model_note.cget('text')
page.model_var.set('a:1')
page._save_model()
assert PUT[-1] == ('ai', 'model', 'a:1'), PUT
PUT.clear()
page.model_var.set('b:2' + page.ABSENT)
page._save_model()
assert PUT == []  # « b:2 (absent) » = modèle déjà configuré : rien à écrire, le suffixe n'est jamais enregistré
page.model_var.set('d:4' + page.ABSENT)
page._save_model()
assert PUT == [('ai', 'model', 'd:4')]
intel.local_ai.installed = lambda base='': (_ for _ in ()).throw(OSError('refusé'))
page.refresh()
wait_ui()
assert page.model_var.get() == 'b:2' and 'refusé' in page.model_note.cget('text')
# externe : modèle configuré, défaut, puis modèles connus ; éditable
settings.ai_config = lambda: {'provider': 'openai', 'model': 'gpt-x', 'endpoint': ''}
page.refresh()
vals = list(page.model_cb['values'])
assert vals[:2] == ['gpt-x', 'gpt-4.1-mini'] and 'gpt-6.2-sol' in vals and len(vals) == len(set(vals))
assert page.model_var.get() == 'gpt-x'
assert str(page.model_cb['state']) == 'normal'
settings.ai_config = lambda: {'provider': ''}
page.refresh()
# sans Tor : l'alerte « IP visible » reste dans la réponse finale
page.busy, page.direct_web = True, True
page._ok({'provider': 'local'}, 'q', 'Réponse.', None, None, ran=[(intel.agent.READ, 'https://x.y/a', 0, 'lu', '')])
assert 'IP visible' in page.answer, page.answer
page.destroy()
root.destroy()
tmp.cleanup()
print('test_assistant_page OK')
