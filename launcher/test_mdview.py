"""mdview : le Markdown des réponses devient du texte balisé, sans symboles bruts."""
import mdview as m


def text(md):
    return ''.join(t for t, _ in m.parse(md))


def tags_of(md, piece):
    return next(tags for t, tags in m.parse(md) if t == piece)


assert m.inline('a **b** c') == [('a ', ()), ('b', ('bold',)), (' c', ())]
assert m.inline('__b__ *i* _j_ `x`') == [('b', ('bold',)), (' ', ()), ('i', ('italic',)), (' ', ()), ('j', ('italic',)),
                                         (' ', ()), ('x', ('code',))]
assert m.inline('**gras _et italique_**')[1] == ('et italique', ('bold', 'italic'))
assert m.inline('snake_case_name et 2 * 3 * 4') == [('snake_case_name et 2 * 3 * 4', ())]  # pas d'italique parasite

md = '### **Résumé**  \n---\n- point **clé**\n  * sous-point\n1. premier\n> citation\nfin'
assert text(md) == 'Résumé\n' + '─' * 40 + '\n• point clé\n• sous-point\n1. premier\ncitation\nfin', text(md)
assert tags_of(md, 'Résumé') == ('h2',)
assert tags_of(md, 'clé') == ('li0', 'bold')
assert tags_of(md, 'sous-point') == ('li1',)
assert tags_of(md, 'citation') == ('quote',)
assert tags_of('# Titre', 'Titre') == ('h1',)
assert text('a\r\n\r\n') == 'a' and m.parse('') == []
assert text('<b>x</b> [lien](javascript:x)') == '<b>x</b> [lien](javascript:x)'  # rien d'interprété

try:
    import tkinter as tk
    root = tk.Tk()
except Exception:  # pas d'écran : la partie Tk est sautée
    root = None
if root:
    root.withdraw()
    w = tk.Text(root, state='disabled')
    m.setup(w, {'base': ('Arial', 10), 'mono': ('Courier', 9)}, {'accent': '#00f', 'border': '#333', 'muted': '#888'})
    m.render(w, md)
    assert w.get('1.0', 'end-1c') == text(md) and str(w.cget('state')) == 'disabled'
    assert 'bold' in w.tag_names('3.8')
    root.destroy()
# bloc de code : marqueurs ``` masqués, contenu en police fixe, Markdown non interprété
assert m.parse('a\n```json\n**x**\n```\nb') == [('a', ()), ('\n', ()), ('**x**', ('code',)), ('\n', ()), ('b', ())]
print('OK')
