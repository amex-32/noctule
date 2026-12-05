"""Tableau de bord : fonctions pures (statistiques, état de l'IA, histogramme) et fenêtres d'aide.
Aucune clé API ni secret n'est lu ici : ai_status() ne montre que le fournisseur et le modèle."""
import datetime
import tkinter as tk
import unicodedata
from tkinter import ttk

import plugins
import theme
from i18n import tr

DAYS = 14

STEPS = [
    (tr('1. Créer une investigation'),
     tr("Une investigation regroupe tout ce que vous trouvez sur une cible (email, pseudo, domaine...). "
     "Ouvrez « Investigations », puis « Nouvelle » : donnez un nom et la cible. "
     "N'enquêtez que sur ce que la loi et votre cadre vous permettent.")),
    (tr('2. Lancer une recherche par catégorie'),
     tr("Dans le menu de gauche, choisissez Email, Téléphone, Domaine / Web, IP / Réseau ou Dark web. "
     "Noctule propose les outils adaptés : saisissez la cible et cliquez sur « Lancer ». "
     "Les résultats rejoignent l'investigation active.")),
    (tr('3. Générer un rapport'),
     tr("Ouvrez « Rapports », choisissez le format et le modèle, puis générez. "
     "Facultatif : l'Assistant IA (Paramètres, section Essentiel) peut résumer l'investigation ; "
     "Noctule fonctionne très bien sans lui.")),
]


def clean(text, limit=200):
    """Texte non fiable (sortie d'outil, erreur) sur une ligne : contrôles, bidi et invisibles retirés, longueur bornée."""
    text = ' '.join(''.join(' ' if unicodedata.category(c)[0] == 'C' else c for c in str(text)).split())
    return text if len(text) <= limit else text[:limit - 1] + '…'


def day_range(days=DAYS, today=None):
    today = today or datetime.date.today()
    return [(today - datetime.timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)]


def histogram(rows, days=DAYS, today=None):
    """[(jour, nombre)] sur `days` jours se terminant aujourd'hui ; jours sans résultat à 0."""
    count = dict(rows)
    return [(d, count.get(d, 0)) for d in day_range(days, today)]


def failed_tools(tools, state):
    """[(nom, dernière erreur)] des outils dont la dernière exécution a échoué (last_error)."""
    out = []
    for t in tools:
        err = state.get(plugins_key(t), {}).get('last_error', '')
        if err and not t.get('all'):
            out.append((t['name'], err))
    return out


def plugins_key(tool):
    return tool.get('plugin') or tool['name']


def dashboard_stats(db, tools, plugin_state, installed=None, today=None):
    """Chiffres du tableau de bord. `installed(tool)` (facultatif) dit si l'outil est installé."""
    s = db.stats()
    usable = [t for t in tools if not t.get('all') and plugins.is_enabled(plugin_state, plugins_key(t))
              and (installed is None or installed(t))]
    first = day_range(DAYS, today)[0]
    return {**s, 'outils': len(usable), 'echecs': failed_tools(tools, plugin_state),
            'par_jour': histogram(db.results_by_day(first), DAYS, today), 'top_outils': db.tool_usage(5)}


def ai_status(cfg):
    """Texte lisible : aucun / local / externe + modèle. Jamais de clé, ni d'adresse."""
    provider = (cfg or {}).get('provider', '') or ''
    model = (cfg or {}).get('model', '') or tr('modèle par défaut')
    if not provider:
        return tr("Aucun assistant (désactivé). Noctule fonctionne sans IA.")
    if provider == 'local':
        return tr('Local : {model}', model=model)
    return tr('Externe ({provider}) : {model}. Chaque envoi est confirmé avant.', provider=provider, model=model)


def draw_histogram(canvas, data, width=420, height=110):
    """Histogramme Canvas aux couleurs du thème ; data = [(jour, nombre)]."""
    canvas.delete('all')
    top = max([n for _d, n in data] + [1])
    n, pad, base = len(data), 6, height - 18
    slot = (width - 2 * pad) / n
    for i, (day, v) in enumerate(data):
        x0 = pad + i * slot + 2
        h = (base - 14) * v / top
        canvas.create_rectangle(x0, base - h, x0 + slot - 4, base, outline='',
                                fill=theme.C['accent'] if v else theme.C['border'])
        if v:
            canvas.create_text(x0 + (slot - 4) / 2, base - h - 7, text=str(v), fill=theme.C['muted'], font=(None, 7))
    canvas.create_text(pad, height - 7, anchor='w', text=data[0][0][5:], fill=theme.C['muted'], font=(None, 7))
    canvas.create_text(width - pad, height - 7, anchor='e', text=tr("aujourd'hui"), fill=theme.C['muted'], font=(None, 7))


def guide(root, on_close=None):
    """Fenêtre « Bienvenue » en 3 étapes (Suivant / Passer). Retourne la fenêtre."""
    top = tk.Toplevel(root)
    top.title(tr('Bienvenue dans Noctule'))
    top.geometry('520x300')
    top.transient(root)
    title = ttk.Label(top, style='Title.TLabel')
    title.pack(anchor='w', padx=18, pady=(16, 6))
    body = ttk.Label(top, wraplength=480, justify='left')
    body.pack(anchor='w', padx=18)
    bar = ttk.Frame(top)
    bar.pack(side='bottom', fill='x', padx=18, pady=14)
    state = {'i': 0}

    def close(_e=None):
        top.destroy()
        if on_close:
            on_close()

    def show():
        head, text = STEPS[state['i']]
        title.configure(text=head)
        body.configure(text=text)
        nxt.configure(text=tr('Suivant') if state['i'] < len(STEPS) - 1 else tr('Terminer'))
        step.configure(text=tr('Étape {v} sur {v2}', v=state['i'] + 1, v2=len(STEPS)))

    def advance():
        if state['i'] < len(STEPS) - 1:
            state['i'] += 1
            show()
        else:
            close()
    skip = ttk.Button(bar, text=tr('Passer'), command=close)
    skip.pack(side='left')
    step = ttk.Label(bar, style='Muted.TLabel')
    step.pack(side='left', padx=12)
    nxt = ttk.Button(bar, style='Accent.TButton', command=advance)
    nxt.pack(side='right')
    top.protocol('WM_DELETE_WINDOW', close)
    top.bind('<Escape>', close)
    show()
    return top
