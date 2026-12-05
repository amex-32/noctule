"""Thème sombre ttk, identique sur Windows, macOS et Linux (base « clam »)."""
import tkinter as tk
from tkinter import ttk, font

from i18n import tr

C = {'bg': '#16181d', 'panel': '#1e2128', 'field': '#262a33', 'border': '#5c667b', 'fg': '#e4e6eb',
     'muted': '#8b93a3', 'accent': '#4c8dff', 'accent2': '#2f6fe0', 'link': '#6ea8ff', 'danger': '#ff6b63',
     'side': '#111318', 'select': '#252f48', 'thumb': '#3b4252', 'accent_hover': '#265bbd', 'danger_hover': '#33282c'}
# espacements (px) : à utiliser pour padx/pady
S = {'xs': 4, 'sm': 8, 'md': 12, 'lg': 16}
# niveau de confiance -> couleur (graphe, badges)
CONF = {'vérifié': '#3fb67a', 'possible': '#e0a43a', 'hypothèse': '#a28be0'}


def apply(root):
    base = font.nametofont('TkDefaultFont').actual('family')
    mono = 'Consolas' if root.tk.call('tk', 'windowingsystem') == 'win32' else 'Menlo' \
        if root.tk.call('tk', 'windowingsystem') == 'aqua' else 'DejaVu Sans Mono'
    root.fonts = {'base': (base, 10), 'small': (base, 9), 'title': (base, 16, 'bold'),
                  'h2': (base, 12, 'bold'), 'mono': (mono, 10), 'big': (base, 24, 'bold')}
    root.configure(bg=C['bg'])
    s = ttk.Style(root)
    s.theme_use('clam')
    s.configure('.', background=C['bg'], foreground=C['fg'], fieldbackground=C['field'], bordercolor=C['border'],
                lightcolor=C['border'], darkcolor=C['border'], troughcolor=C['panel'], insertcolor=C['fg'],
                selectbackground=C['select'], selectforeground=C['fg'], font=root.fonts['base'],
                focuscolor=C['accent'])
    s.map('.', foreground=[('disabled', C['muted'])])
    s.configure('TFrame', background=C['bg'])
    s.configure('Panel.TFrame', background=C['panel'])
    s.configure('Side.TFrame', background=C['side'])
    s.configure('TLabel', background=C['bg'], foreground=C['fg'])
    s.configure('Panel.TLabel', background=C['panel'])
    s.configure('Muted.TLabel', foreground=C['muted'])
    s.configure('Title.TLabel', font=root.fonts['title'])
    s.configure('H2.TLabel', font=root.fonts['h2'])
    s.configure('Big.TLabel', font=root.fonts['big'], background=C['panel'], foreground=C['accent'])
    s.configure('Link.TLabel', foreground=C['link'])
    s.configure('TButton', background=C['field'], foreground=C['fg'], padding=(10, 4), borderwidth=1)
    s.map('TButton', background=[('disabled', C['panel']), ('active', C['border'])])
    s.configure('Accent.TButton', background=C['accent2'], foreground='#ffffff')
    s.map('Accent.TButton', background=[('disabled', C['panel']), ('active', C['accent_hover'])])
    s.configure('Danger.TButton', foreground=C['danger'])
    s.map('Danger.TButton', background=[('active', C['danger_hover'])], foreground=[('disabled', C['muted'])])
    s.configure('Side.TButton', background=C['side'], foreground=C['muted'], anchor='w', padding=(14, 7),
                borderwidth=0, relief='flat')
    s.map('Side.TButton', background=[('active', C['panel'])], foreground=[('active', C['fg'])])
    s.configure('SideOn.TButton', background=C['select'], foreground=C['fg'], anchor='w', padding=(14, 7),
                borderwidth=0, relief='flat')
    s.map('SideOn.TButton', background=[('active', C['select'])])
    s.configure('TEntry', fieldbackground=C['field'], foreground=C['fg'], padding=4)
    s.map('TEntry', bordercolor=[('focus', C['accent'])], lightcolor=[('focus', C['accent'])],
          darkcolor=[('focus', C['accent'])])
    s.configure('TCombobox', fieldbackground=C['field'], background=C['field'], foreground=C['fg'],
                arrowcolor=C['fg'])
    s.map('TCombobox', fieldbackground=[('readonly', C['field'])], foreground=[('readonly', C['fg'])],
          bordercolor=[('focus', C['accent'])], lightcolor=[('focus', C['accent'])], darkcolor=[('focus', C['accent'])])
    s.configure('TCheckbutton', background=C['bg'], foreground=C['fg'], indicatorbackground=C['field'], indicatorforeground=C['fg'],
                upperbordercolor=C['border'], lowerbordercolor=C['border'])
    s.map('TCheckbutton', background=[('active', C['bg'])], indicatorbackground=[('selected', C['accent'])],
          upperbordercolor=[('focus', C['accent'])], lowerbordercolor=[('focus', C['accent'])])
    s.configure('TRadiobutton', background=C['bg'], foreground=C['fg'], indicatorbackground=C['field'], indicatorforeground=C['fg'],
                upperbordercolor=C['border'], lowerbordercolor=C['border'])
    s.map('TRadiobutton', background=[('active', C['bg'])], indicatorbackground=[('selected', C['accent'])],
          upperbordercolor=[('focus', C['accent'])], lowerbordercolor=[('focus', C['accent'])])
    s.configure('Treeview', background=C['panel'], fieldbackground=C['panel'], foreground=C['fg'], rowheight=24,
                borderwidth=0)
    s.map('Treeview', background=[('selected', C['select'])], foreground=[('selected', C['fg'])])
    s.configure('Treeview.Heading', background=C['field'], foreground=C['muted'], relief='flat', anchor='w')
    s.map('Treeview.Heading', background=[('active', C['border'])])
    s.configure('TNotebook', background=C['bg'], borderwidth=0)
    s.configure('TNotebook.Tab', background=C['panel'], foreground=C['muted'], padding=(12, 5))
    s.map('TNotebook.Tab', background=[('selected', C['field'])], foreground=[('selected', C['fg'])])
    # barre fine sans flèches
    s.layout('Vertical.TScrollbar', [('Vertical.Scrollbar.trough', {'sticky': 'ns', 'children': [
        ('Vertical.Scrollbar.thumb', {'expand': '1', 'sticky': 'nswe'})]})])
    s.layout('Horizontal.TScrollbar', [('Horizontal.Scrollbar.trough', {'sticky': 'we', 'children': [
        ('Horizontal.Scrollbar.thumb', {'expand': '1', 'sticky': 'nswe'})]})])
    s.configure('TScrollbar', background=C['thumb'], troughcolor=C['bg'], bordercolor=C['bg'], lightcolor=C['thumb'],
                darkcolor=C['thumb'], gripcount=0, width=10)
    s.map('TScrollbar', background=[('active', C['border'])], lightcolor=[('active', C['border'])],
          darkcolor=[('active', C['border'])])
    s.configure('TLabelframe', background=C['bg'], bordercolor=C['border'])
    s.configure('TLabelframe.Label', background=C['bg'], foreground=C['muted'])
    s.configure('TPanedwindow', background=C['bg'])
    # widgets tk classiques (Listbox, Text, Canvas, menus) : base d'options
    for k, v in (('*Listbox.background', C['panel']), ('*Listbox.foreground', C['fg']),
                 ('*Listbox.selectBackground', C['select']), ('*Listbox.selectForeground', C['fg']),
                 ('*Listbox.highlightThickness', 1), ('*Listbox.highlightBackground', C['border']),
                 ('*Listbox.highlightColor', C['accent']), ('*Listbox.borderWidth', 0),
                 ('*Text.background', C['panel']), ('*Text.foreground', C['fg']),
                 ('*Text.insertBackground', C['fg']), ('*Text.selectBackground', C['select']),
                 ('*Text.highlightThickness', 1), ('*Text.highlightBackground', C['border']),
                 ('*Text.highlightColor', C['accent']), ('*Text.borderWidth', 0),
                 ('*Canvas.background', C['bg']), ('*Canvas.highlightThickness', 1), ('*Canvas.highlightBackground', C['border']),
                 ('*Canvas.highlightColor', C['accent']),
                 ('*Menu.background', C['panel']), ('*Menu.foreground', C['fg']),
                 ('*TCombobox*Listbox.background', C['field']), ('*Toplevel.background', C['bg'])):
        root.option_add(k, v)


def scrolled(master, widget_cls, **kw):
    """Widget (Text, Listbox, Treeview) avec barre de défilement ; retourne (cadre, widget)."""
    frame = ttk.Frame(master)
    w = widget_cls(frame, **kw)
    bar = ttk.Scrollbar(frame, command=w.yview)
    w.configure(yscrollcommand=bar.set)
    bar.pack(side='right', fill='y')
    w.pack(side='left', fill='both', expand=True)
    return frame, w


def text_dialog(root, title, intro, text, ok='Envoyer', cancel='Annuler'):
    """Fenêtre modale qui montre un texte long (ex. ce qui sera envoyé) ; True si l'utilisateur valide."""
    top = tk.Toplevel(root)
    top.title(title)
    top.geometry('760x520')
    top.transient(root)
    ttk.Label(top, text=intro, wraplength=720, justify='left').pack(anchor='w', padx=S['md'], pady=(S['md'], S['sm']))
    frame, box = scrolled(top, tk.Text, wrap='word', font=root.fonts['mono'])
    frame.pack(fill='both', expand=True, padx=S['md'])
    box.insert('1.0', text)
    box.configure(state='disabled')
    answer = {'v': False}
    btns = ttk.Frame(top)
    btns.pack(anchor='e', padx=S['md'], pady=S['md'])

    def done(v):
        answer['v'] = v
        top.destroy()
    ttk.Button(btns, text=tr(cancel), command=lambda: done(False)).pack(side='right', padx=S['xs'])
    if ok:
        ttk.Button(btns, text=tr(ok), style='Accent.TButton', command=lambda: done(True)).pack(side='right', padx=S['xs'])
    top.bind('<Escape>', lambda e: done(False))
    top.grab_set()
    root.wait_window(top)
    return answer['v']


def hint(widget, text):
    """Texte d'aide grisé (exemple) dans un Entry, Combobox éditable ou Text vide et sans focus.
    Étiquette superposée : la valeur du champ n'est jamais modifiée. `text` : chaîne ou fonction sans argument.
    La couleur est lue dans C à chaque affichage ; vérifier avec `bool(widget._hint.place_info())`."""
    is_text = isinstance(widget, tk.Text)
    bg = widget.cget('background') if is_text else C['field']
    font_ = widget.cget('font') if is_text else getattr(widget.winfo_toplevel(), 'fonts', {}).get('base', 'TkDefaultFont')
    lbl = tk.Label(widget, bg=bg, fg=C['muted'], font=font_, anchor='nw' if is_text else 'w', justify='left',
                   cursor='xterm', borderwidth=0, padx=0, pady=0)
    widget._hint = lbl
    state = {'focus': False}

    def empty():
        return not (widget.get('1.0', 'end-1c') if is_text else widget.get())

    def update(*_):
        try:
            if empty() and not state['focus']:
                lbl.configure(text=text() if callable(text) else text, fg=C['muted'], bg=bg)
                if is_text:
                    lbl.configure(wraplength=max(widget.winfo_width() - 12, 60))
                    lbl.place(x=5, y=3, relwidth=1, width=-10)
                else:
                    lbl.place(x=6, rely=0.5, anchor='w', relwidth=1, width=-30)
            else:
                lbl.place_forget()
        except tk.TclError:  # widget détruit
            pass

    def focus(on):
        state['focus'] = on
        update()
    widget.bind('<FocusIn>', lambda e: focus(True), add='+')
    widget.bind('<FocusOut>', lambda e: focus(False), add='+')
    widget.bind('<KeyRelease>', update, add='+')
    widget.bind('<ButtonRelease-1>', update, add='+')
    widget.bind('<<ComboboxSelected>>', update, add='+')
    widget.bind('<Configure>', update, add='+')
    lbl.bind('<Button-1>', lambda e: widget.focus_set())
    if is_text:  # insertions et effacements programmatiques
        def modified(_e=None):
            if widget.edit_modified():
                widget.edit_modified(False)
                update()
        widget.bind('<<Modified>>', modified, add='+')
    else:
        try:
            var = widget.cget('textvariable')
            if var:
                widget.tk.globalgetvar(var)  # existe
                widget.tk.call('trace', 'add', 'variable', var, 'write', widget.register(lambda *a: widget.after_idle(update)))  # Entry se met à jour après nous
        except tk.TclError:
            pass
    lbl.refresh = update
    widget.after_idle(update)
    update()
    return lbl
