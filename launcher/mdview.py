"""Affiche le Markdown des réponses de l'IA dans un tk.Text : titres, gras, italique, code, listes, citations.
Le texte reste une donnée : pas de lien ouvert, pas de HTML interprété."""
import re
from tkinter import font as tkfont

_INLINE = re.compile(r'(\*\*|__)(?=\S)(.+?)(?<=\S)\1|(?<![\w*])\*(?=\S)([^*\n]+?)(?<=\S)\*(?!\w)'
                     r'|(?<!\w)_(?=\S)([^_\n]+?)(?<=\S)_(?!\w)|`([^`\n]+)`')


def inline(text, base=()):
    """[(texte, tags)] pour une ligne : **gras**, __gras__, *italique*, _italique_, `code`."""
    out, pos = [], 0
    for m in _INLINE.finditer(text):
        if m.start() > pos:
            out.append((text[pos:m.start()], base))
        if m.group(2) is not None:
            out += inline(m.group(2), base + ('bold',))
        elif m.group(3) is not None or m.group(4) is not None:
            out.append((m.group(3) or m.group(4), base + ('italic',)))
        else:
            out.append((m.group(5), base + ('code',)))
        pos = m.end()
    if pos < len(text):
        out.append((text[pos:], base))
    return out


def parse(text):
    """[(texte, tags)] pour tout le texte ; chaque ligne finit par '\\n'."""
    out, fence = [], False
    for raw in (text or '').replace('\r\n', '\n').split('\n'):
        line = raw.rstrip()
        s = line.lstrip()
        ind = min((len(line) - len(s)) // 2, 3)
        if s.startswith('```'):  # bloc de code : marqueurs masqués, lignes en police fixe
            fence = not fence
            continue
        if fence:
            out += [(line or ' ', ('code',)), ('\n', ())]
            continue
        if m :=re.fullmatch(r'(#{1,6})\s+(.*?)\s*#*', s):
            out += inline(re.sub(r'\*\*|__', '', m.group(2)), ('h1' if len(m.group(1)) == 1 else 'h2',))
        elif re.fullmatch(r'([-*_])(\s*\1){2,}', s):
            out.append(('─' * 40, ('rule',)))
        elif m := re.fullmatch(r'>\s?(.*)', s):
            out += inline(m.group(1), ('quote',))
        elif m := re.fullmatch(r'[-*+]\s+(.*)', s):
            out.append(('• ', (f'li{ind}',)))
            out += inline(m.group(1), (f'li{ind}',))
        elif m := re.fullmatch(r'(\d+[.)])\s+(.*)', s):
            out.append((m.group(1) + ' ', (f'li{ind}',)))
            out += inline(m.group(2), (f'li{ind}',))
        else:
            out += inline(line)
        out.append(('\n', ()))
    while out and out[-1] == ('\n', ()):
        out.pop()
    return out


def setup(widget, fonts, colors):
    """Styles des balises sur un tk.Text (fonts/colors : app.fonts et theme.C)."""
    base = tkfont.Font(root=widget, font=fonts['base']).actual()  # tuple ou objet Font
    fam, size = base['family'], abs(base['size'])
    widget.tag_configure('h1', font=(fam, size + 4, 'bold'), foreground=colors['accent'], spacing1=8, spacing3=4)
    widget.tag_configure('h2', font=(fam, size + 2, 'bold'), foreground=colors['accent'], spacing1=6, spacing3=2)
    widget.tag_configure('bold', font=(fam, size, 'bold'))
    widget.tag_configure('italic', font=(fam, size, 'italic'))
    widget.tag_configure('code', font=fonts['mono'], background=colors['border'])
    widget.tag_configure('quote', foreground=colors['muted'], lmargin1=18, lmargin2=18)
    widget.tag_configure('rule', foreground=colors['muted'])
    for i in range(4):
        widget.tag_configure(f'li{i}', lmargin1=10 + 18 * i, lmargin2=24 + 18 * i)
    widget.tag_raise('bold')
    widget.tag_raise('italic')
    widget.tag_raise('code')


def render(widget, text):
    """Remplace le contenu d'un tk.Text (même désactivé) par le Markdown rendu."""
    widget.configure(state='normal')
    widget.delete('1.0', 'end')
    for chunk, tags in parse(text):
        widget.insert('end', chunk, tags)
    widget.configure(state='disabled')
