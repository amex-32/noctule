"""Page « Graphe d'entités » : entités et liens d'une investigation sur un Canvas Tk."""
import json
import math
import os
import random
import re
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk
from urllib.parse import urlsplit
from xml.sax.saxutils import escape

import security
import store
import theme
from i18n import tr

KIND_EXAMPLES = {'pseudo': 'jdoe42', 'email': 'jean@exemple.com', 'téléphone': '+33 6 12 34 56 78', 'nom': 'Jean Dupont', 'profil': 'https://exemple.com/jdoe42', 'domaine': 'exemple.com', 'ip': '93.184.216.34', 'organisation': 'Exemple SAS', 'adresse': '1 rue de la Paix, Paris', 'autre': 'valeur'}
KINDS = ('pseudo', 'email', 'téléphone', 'nom', 'profil', 'domaine', 'ip', 'organisation', 'adresse', 'autre')
DASH = {'vérifié': (), 'possible': (6, 4), 'hypothèse': (2, 4)}
MARGIN = 40
CLUSTER_COLORS = ('#6f8dff', '#ff7a90', '#8fe0ff', '#ff9e64', '#6fd3b0', '#d8d8d0', '#e08ad8', '#9aa0a6')
EXPORT_FORMATS = (('JSON', '.json'), ('GraphML', '.graphml'), ('DOT (Graphviz)', '.dot'))
_XML_BAD = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]')  # interdits en XML 1.0


def filter_graph(entities, links, kinds=None, confidences=None, sources=None, text=''):
    """Sous-graphe filtré : (entités, liens). None = pas de filtre ; un lien exige ses deux extrémités gardées."""
    text = (text or '').strip().lower()
    ents = []
    for e in entities:
        if kinds is not None and e['kind'] not in kinds:
            continue
        if confidences is not None and e['confidence'] not in confidences:
            continue
        if sources is not None and not set((e.get('source') or '').split(', ')) & set(sources):
            continue
        if text and not any(text in str(e.get(k) or '').lower() for k in ('value', 'kind', 'note')):
            continue
        ents.append(e)
    keep = {e['id'] for e in ents}
    lks = [ln for ln in links if ln['src'] in keep and ln['dst'] in keep
           and (confidences is None or ln['confidence'] in confidences)
           and (sources is None or ln.get('source') in sources)]
    return ents, lks


def clusters(entity_ids, links):
    """Composantes connexes (listes d'ids triées), de la plus grande à la plus petite."""
    parent = {i: i for i in entity_ids}

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for ln in links:
        if ln['src'] in parent and ln['dst'] in parent:
            parent[find(ln['src'])] = find(ln['dst'])
    groups = {}
    for i in parent:
        groups.setdefault(find(i), []).append(i)
    return sorted((sorted(g) for g in groups.values()), key=lambda g: (-len(g), g[0]))


def _xml(v):
    return escape(_XML_BAD.sub('', str(v if v is not None else '')))


def _dot(v):
    v = str(v if v is not None else '').replace('\\', '\\\\').replace('"', '\\"')
    return v.replace('\r', '').replace('\n', '\\n')


def export_graph(entities, links, fmt):
    """Texte du graphe en 'json', 'graphml' ou 'dot' ; la confiance de chaque nœud et lien est toujours écrite."""
    ids = {e['id'] for e in entities}
    links = [ln for ln in links if ln['src'] in ids and ln['dst'] in ids]
    if fmt == 'json':
        return json.dumps({'entities': entities, 'links': links}, ensure_ascii=False, indent=2, default=str)
    if fmt == 'graphml':
        nkeys = ('kind', 'value', 'confidence', 'source', 'note')
        ekeys = ('relation', 'confidence', 'source', 'origin', 'reason', 'created')
        out = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<graphml xmlns="http://graphml.graphdrawing.org/xmlns">']
        out += [f'  <key id="{k}" for="node" attr.name="{k}" attr.type="string"/>' for k in nkeys]
        out += [f'  <key id="e_{k}" for="edge" attr.name="{k}" attr.type="string"/>' for k in ekeys]
        out.append('  <graph id="G" edgedefault="directed">')
        for e in entities:
            out.append(f'    <node id="n{int(e["id"])}">' + ''.join(
                f'<data key="{k}">{_xml(e.get(k))}</data>' for k in nkeys) + '</node>')
        for ln in links:
            out.append(f'    <edge id="e{int(ln["id"])}" source="n{int(ln["src"])}" target="n{int(ln["dst"])}">'
                       + ''.join(f'<data key="e_{k}">{_xml(ln.get(k))}</data>' for k in ekeys) + '</edge>')
        return '\n'.join(out + ['  </graph>', '</graphml>', ''])
    if fmt == 'dot':
        out = ['digraph noctule {']
        for e in entities:
            out.append(f'  n{int(e["id"])} [label="{_dot(e["kind"])}: {_dot(e["value"])}\\n({_dot(e["confidence"])})"];')
        for ln in links:
            hyp = ' (hypothèse)' if ln['confidence'] == 'hypothèse' else ''
            style = {'hypothèse': 'dotted', 'possible': 'dashed'}.get(ln['confidence'], 'solid')
            out.append(f'  n{int(ln["src"])} -> n{int(ln["dst"])} [label="{_dot(ln["relation"] + hyp)}", '
                       f'style={style}];')
        return '\n'.join(out + ['}', ''])
    raise ValueError(tr('Format inconnu : {fmt}', fmt=fmt))


def compare_graphs(ents_a, ents_b):
    """Entités communes (même type et même valeur, casse et espaces ignorés) et propres à chaque graphe."""
    key = lambda e: (e['kind'], e['value'].strip().lower())  # noqa: E731
    a, b = {key(e): e for e in ents_a}, {key(e): e for e in ents_b}
    pick = lambda ks, src: sorted((src[k]['kind'], src[k]['value']) for k in ks)  # noqa: E731
    return {'communs': pick(a.keys() & b.keys(), a), 'seulement_a': pick(a.keys() - b.keys(), a),
            'seulement_b': pick(b.keys() - a.keys(), b)}


def layout(node_ids, edges, width, height, iterations=120, seed=1):
    """Fruchterman-Reingold déterministe ; retourne {id: (x, y)} dans la boîte avec marge 40."""
    ids = list(node_ids)
    n = len(ids)
    if n == 0:
        return {}
    if n == 1:
        return {ids[0]: (width / 2, height / 2)}
    rnd = random.Random(seed)
    w, h = max(width - 2 * MARGIN, 1), max(height - 2 * MARGIN, 1)
    pos = [[MARGIN + rnd.random() * w, MARGIN + rnd.random() * h] for _ in ids]
    idx = {v: i for i, v in enumerate(ids)}
    es = [(idx[a], idx[b]) for a, b in edges if a in idx and b in idx and a != b]
    k = math.sqrt(w * h / n)
    # shortcut: O(n²) par itération ; au-delà de 150 nœuds on réduit les itérations
    its = iterations if n <= 150 else max(10, iterations * 150 * 150 // (n * n))
    t = w / 10
    cx, cy = width / 2, height / 2
    xmax, ymax = max(width - MARGIN, MARGIN), max(height - MARGIN, MARGIN)
    k2 = k * k
    for _ in range(its):
        dx_ = [0.0] * n
        dy_ = [0.0] * n
        for i in range(n):
            xi, yi = pos[i]
            for j in range(i + 1, n):
                dx, dy = xi - pos[j][0], yi - pos[j][1]
                d2 = dx * dx + dy * dy
                if d2 < 1e-6:
                    dx, dy, d2 = 0.01, 0.01, 2e-4
                f = k2 / d2
                dx_[i] += dx * f
                dy_[i] += dy * f
                dx_[j] -= dx * f
                dy_[j] -= dy * f
        for a, b in es:
            dx, dy = pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]
            f = math.hypot(dx, dy) / k
            dx_[a] -= dx * f
            dy_[a] -= dy * f
            dx_[b] += dx * f
            dy_[b] += dy * f
        for i in range(n):
            gx, gy = dx_[i] - (pos[i][0] - cx) * 0.05, dy_[i] - (pos[i][1] - cy) * 0.05
            d = math.hypot(gx, gy) or 1.0
            m = min(d, t) / d
            pos[i][0] = min(max(pos[i][0] + gx * m, MARGIN), xmax)
            pos[i][1] = min(max(pos[i][1] + gy * m, MARGIN), ymax)
        t = max(t * 0.95, 1.0)
    return {v: (pos[i][0], pos[i][1]) for i, v in enumerate(ids)}


class GraphPage(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.fonts = app.fonts
        self.small = self.fonts['small']
        self.ents, self.lnks = {}, {}      # id -> ligne
        self.pos = {}                       # id -> (x, y) en coordonnées canvas
        self.node_r = {}                    # id -> rayon affiché (px), nœuds visibles
        self.edge_items = {}                # id lien -> (ligne, texte, src, dst)
        self.rel_text = []
        self.zoom = 1.0
        self.sel = None
        self.sel_link = None                # id du lien affiché dans l'onglet « Lien »
        self.clustered = False
        self.cl_color = {}                  # id entité -> couleur de sa composante
        self.drag = None
        self.last = (0, 0)
        self.moved = False

        ttk.Label(self, text=tr("Graphe d'entités"), style='Title.TLabel').pack(anchor='w', padx=12, pady=(12, 4))
        bar = ttk.Frame(self)
        bar.pack(fill='x', padx=12)
        self.fc = {}
        for c in store.CONFIDENCE:
            self.fc[c] = tk.BooleanVar(value=True)
            box = ttk.Frame(bar)
            box.pack(side='left', padx=(0, 8))
            tk.Label(box, text='●', fg=theme.CONF[c], bg=theme.C['bg']).pack(side='left')
            ttk.Checkbutton(box, text=c, variable=self.fc[c], command=self.redraw).pack(side='left')
        self.type_var = tk.StringVar(value=tr('Tous'))
        self.type_cb = ttk.Combobox(bar, textvariable=self.type_var, values=[tr('Tous')], state='readonly', width=14)
        self.type_cb.pack(side='left', padx=4)
        self.type_cb.bind('<<ComboboxSelected>>', lambda e: self.redraw())
        self.q = tk.StringVar()
        self.q.trace_add('write', lambda *a: self.redraw())
        ttk.Label(bar, text=tr('Recherche')).pack(side='left', padx=(8, 2))
        q_entry = ttk.Entry(bar, textvariable=self.q, width=18)
        q_entry.pack(side='left')
        theme.hint(q_entry, tr('valeur ou note'))
        bar2 = ttk.Frame(self)
        bar2.pack(fill='x', padx=12, pady=4)
        ttk.Button(bar2, text=tr('Réorganiser'), command=self.relayout).pack(side='left', padx=(0, 4))
        ttk.Button(bar2, text=tr('Ajuster'), command=self.fit).pack(side='left', padx=4)
        ttk.Button(bar2, text=tr('Ajouter les profils trouvés'), command=self.add_profiles).pack(side='left', padx=4)
        self.btn_cl = ttk.Button(bar2, text=tr('Clusters'), command=self.toggle_clusters)
        self.btn_cl.pack(side='left', padx=4)
        ttk.Button(bar2, text=tr('Exporter'), command=self.export).pack(side='left', padx=4)
        ttk.Button(bar2, text=tr('Comparer'), command=self.compare).pack(side='left', padx=4)
        ttk.Button(bar2, text=tr('Corrélations'), command=self.correlations).pack(side='left', padx=4)
        bar3 = ttk.Frame(self)  # 2e rangée : tout reste visible à 900 px
        bar3.pack(fill='x', padx=12, pady=(0, 4))
        ttk.Button(bar3, text=tr('Suggestions par IA'), command=self.ai_suggest).pack(side='left', padx=(0, 4))
        ttk.Button(bar3, text=tr('Réorganiser par IA'), command=self.ai_reorg).pack(side='left', padx=4)
        self.cl_info = tk.StringVar()
        ttk.Label(bar3, textvariable=self.cl_info, style='Muted.TLabel').pack(side='left', padx=8)
        self.ai_status = ttk.Label(bar3, style='Muted.TLabel')
        self.ai_status.pack(side='left', padx=8)

        body = ttk.Frame(self)
        body.pack(fill='both', expand=True, padx=12)
        self.side = ttk.Frame(body, width=300)
        self.side.pack(side='right', fill='y', padx=(8, 0))
        self.side.pack_propagate(False)
        self.canvas = tk.Canvas(body, bg=theme.C['bg'], highlightthickness=0, confine=False)
        self.canvas.pack(side='left', fill='both', expand=True)
        cv = self.canvas
        cv.bind('<ButtonPress-1>', self._press)
        cv.bind('<B1-Motion>', self._motion)
        cv.bind('<ButtonRelease-1>', self._release)
        cv.bind('<MouseWheel>', self._wheel)
        cv.bind('<Button-4>', self._wheel)
        cv.bind('<Button-5>', self._wheel)
        self.btn_add = ttk.Button(cv, text=tr('Ajouter les profils trouvés'), command=self.add_profiles)
        self.btn_inv = ttk.Button(cv, text=tr('Ouvrir les investigations'), command=lambda: app.show('investigations'))
        ttk.Label(self, text=tr('Citron : fait vérifié · Ambre : correspondance possible · Violet : hypothèse à vérifier'),
                  style='Muted.TLabel').pack(anchor='w', padx=12, pady=8)
        self._build_side()

    # --- panneau latéral
    def _build_side(self):
        self.nb = ttk.Notebook(self.side)
        self.nb.pack(fill='both', expand=True)
        d, a, lk = ttk.Frame(self.nb), ttk.Frame(self.nb), ttk.Frame(self.nb)
        self.nb.add(d, text=tr('Entité'))
        self.nb.add(lk, text=tr('Lien'))
        self.nb.add(a, text=tr('Ajouter'))
        self._build_link_tab(lk)
        self.v_kind, self.v_value, self.v_conf, self.v_src = (tk.StringVar() for _ in range(4))
        ttk.Label(d, textvariable=self.v_kind, style='H2.TLabel').pack(anchor='w', padx=8, pady=(4, 0))
        v_entry = ttk.Entry(d, textvariable=self.v_value, state='readonly')
        v_entry.pack(fill='x', padx=8, pady=2)
        theme.hint(v_entry, tr('Cliquez une entité du graphe'))
        self.cb_conf = ttk.Combobox(d, textvariable=self.v_conf, values=store.CONFIDENCE, state='readonly')
        self.cb_conf.pack(fill='x', padx=8, pady=2)
        theme.hint(self.cb_conf, tr('Fiabilité : vérifié, possible ou hypothèse'))
        self.cb_conf.bind('<<ComboboxSelected>>', self._set_conf)
        ttk.Label(d, textvariable=self.v_src, style='Muted.TLabel', wraplength=230).pack(anchor='w', padx=8)
        self.note = tk.Text(d, height=3, width=24, wrap='word', font=self.small)
        self.note.pack(fill='x', padx=8, pady=2)
        theme.hint(self.note, tr("Note libre sur cette entité, ex. : où l'information a été trouvée"))
        ttk.Button(d, text=tr('Enregistrer la note'), command=self._save_note).pack(fill='x', padx=8, pady=2)
        ttk.Label(d, text=tr('Liens de cette entité (cliquez pour en choisir un) :'), style='Muted.TLabel',
                  wraplength=230).pack(anchor='w', padx=8, pady=(4, 0))
        self.lb = tk.Listbox(d, height=4, font=self.small, exportselection=False)
        self.lb.pack(fill='x', padx=8, pady=2)
        self.lb.bind('<<ListboxSelect>>', self._pick_link)
        ttk.Button(d, text=tr('Supprimer le lien'), command=self._del_link).pack(fill='x', padx=8)
        self.btn_open = ttk.Button(d, text=tr('Ouvrir'), command=self._open)
        self.btn_open.pack(fill='x', padx=8, pady=2)
        ttk.Button(d, text=tr('Fusionner avec…'), command=self._merge).pack(fill='x', padx=8, pady=2)
        ttk.Button(d, text=tr("Supprimer l'entité"), style='Danger.TButton', command=self._del_ent).pack(
            fill='x', padx=8, pady=(2, 8))
        self.a_kind, self.a_value, self.a_conf = tk.StringVar(value='pseudo'), tk.StringVar(), \
            tk.StringVar(value='hypothèse')
        ttk.Combobox(a, textvariable=self.a_kind, values=KINDS).pack(fill='x', padx=8, pady=(4, 2))
        a_entry = ttk.Entry(a, textvariable=self.a_value)
        a_entry.pack(fill='x', padx=8, pady=2)
        theme.hint(a_entry, lambda: tr('ex. : {v}', v=KIND_EXAMPLES.get(self.a_kind.get(), '')))
        self.a_kind.trace_add('write', lambda *_: a_entry._hint.refresh())
        ttk.Combobox(a, textvariable=self.a_conf, values=store.CONFIDENCE, state='readonly').pack(
            fill='x', padx=8, pady=2)
        self.a_note = tk.Text(a, height=2, width=24, wrap='word', font=self.small)
        self.a_note.pack(fill='x', padx=8, pady=2)
        theme.hint(self.a_note, tr('Note facultative : contexte, source de la trouvaille'))
        ttk.Button(a, text=tr('Ajouter'), style='Accent.TButton', command=self._add_entity).pack(
            fill='x', padx=8, pady=(2, 8))
        self._fill_side()

    def _fill_side(self):
        e = self.ents.get(self.sel)
        self.lb.delete(0, 'end')
        self.link_rows = []
        self.note.delete('1.0', 'end')
        if e is None:
            for v in (self.v_kind, self.v_value, self.v_conf, self.v_src):
                v.set('')
            self.v_kind.set(tr('Aucune sélection'))
            self._fill_link()
            return
        self.v_kind.set(e['kind'])
        self.v_value.set(e['value'])
        self.v_conf.set(e['confidence'])
        self.v_src.set(tr('Source : ') + (e['source'] or '—'))
        self.note.insert('1.0', e['note'] or '')
        for ln in self.lnks.values():
            if self.sel in (ln['src'], ln['dst']):
                other = self.ents.get(ln['dst'] if ln['src'] == self.sel else ln['src'])
                if other:
                    self.link_rows.append(ln)
                    self.lb.insert('end', tr('{v} → {v2} [{v3}]', v=ln['relation'], v2=other['value'][:24], v3=ln['confidence']))
        ok = e['value'].startswith(('http://', 'https://'))
        self.btn_open.state(['!disabled'] if ok else ['disabled'])
        self._fill_link()

    # --- onglet « Lien » : origine, source, date, confiance, justification, historique
    def _build_link_tab(self, f):
        self.l_rel, self.l_meta, self.l_conf, self.l_relation = (tk.StringVar() for _ in range(4))
        ttk.Label(f, textvariable=self.l_rel, style='H2.TLabel', wraplength=270).pack(anchor='w', padx=8, pady=(8, 0))
        ttk.Label(f, textvariable=self.l_meta, style='Muted.TLabel', wraplength=270, justify='left').pack(
            anchor='w', padx=8)
        ttk.Label(f, text=tr('Relation')).pack(anchor='w', padx=8)
        self.l_rel_e = ttk.Entry(f, textvariable=self.l_relation)
        self.l_rel_e.pack(fill='x', padx=8, pady=2)
        theme.hint(self.l_rel_e, tr('ex. : utilise, appartient à, même personne que'))
        ends = ttk.Frame(f)
        ends.pack(fill='x', padx=8, pady=2)
        self.btn_swap = ttk.Button(ends, text=tr('Inverser le sens'), command=self._swap_link)
        self.btn_swap.pack(side='left', fill='x', expand=True, padx=(0, 2))
        self.btn_ends = ttk.Button(ends, text=tr('Changer les entités…'), command=self._reattach)
        self.btn_ends.pack(side='left', fill='x', expand=True, padx=(2, 0))
        self.l_cb = ttk.Combobox(f, textvariable=self.l_conf, values=store.CONFIDENCE, state='readonly')
        self.l_cb.pack(fill='x', padx=8, pady=2)
        theme.hint(self.l_cb, tr('Fiabilité : vérifié, possible ou hypothèse'))
        ttk.Label(f, text=tr('Justification')).pack(anchor='w', padx=8)
        self.l_reason = tk.Text(f, height=4, width=28, wrap='word', font=self.small)
        self.l_reason.pack(fill='x', padx=8, pady=2)
        theme.hint(self.l_reason, tr('Pourquoi ces deux éléments sont liés, ex. : même photo de profil'))
        self.btn_lsave = ttk.Button(f, text=tr('Enregistrer le lien'), command=self._save_link)
        self.btn_lsave.pack(fill='x', padx=8, pady=2)
        self.btn_valid = ttk.Button(f, text=tr('Valider (hypothèse IA → possible)'), command=self._validate_link)
        self.btn_valid.pack(fill='x', padx=8, pady=2)
        ttk.Label(f, text=tr('Historique')).pack(anchor='w', padx=8)
        self.l_hist = tk.Text(f, height=6, width=28, wrap='word', font=self.small, state='disabled')
        self.l_hist.pack(fill='both', expand=True, padx=8, pady=(2, 8))
        theme.hint(self.l_hist, tr('Modifications du lien, avec leur date'))

    def _fill_link(self):
        ln = self.lnks.get(self.sel_link)
        self.l_reason.delete('1.0', 'end')
        self.l_hist.configure(state='normal')
        self.l_hist.delete('1.0', 'end')
        for w in (self.btn_lsave, self.btn_valid, self.l_cb, self.l_rel_e, self.btn_swap, self.btn_ends):
            w.state(['disabled'] if ln is None else ['!disabled'])
        if ln is None:
            self.l_rel.set(tr('Aucun lien sélectionné'))
            self.l_meta.set(tr("Choisissez un lien dans l'onglet Entité (liste « Liens de cette entité »)."))
            self.l_conf.set('')
            self.l_relation.set('')
        else:
            hyp = tr(' (hypothèse)') if ln['confidence'] == 'hypothèse' else ''
            name = lambda i: (self.ents.get(i) or {}).get('value', '?')[:30]  # noqa: E731
            self.l_rel.set(f"{name(ln['src'])} → {name(ln['dst'])}{hyp}")
            self.l_relation.set(ln['relation'])
            self.l_meta.set(tr('Origine : {v}\nSource : {v2}\nDate : {v3}', v=ln.get('origin') or 'inconnue', v2=ln['source'] or '—', v3=ln['created']))
            self.l_conf.set(ln['confidence'])
            self.l_reason.insert('1.0', ln.get('reason') or '')
            self.l_hist.insert('1.0', '\n'.join(f"{h['ts']}  {h['action']} : {h['detail']}"
                                                for h in self.app.db.link_history(ln['id'])))
            if not self._is_ai_hypothesis(ln):
                self.btn_valid.state(['disabled'])
        self.l_hist.configure(state='disabled')

    @staticmethod
    def _is_ai_hypothesis(ln):
        return ln['confidence'] == 'hypothèse' and (ln.get('origin') == 'IA' or ln['source'] == 'assistant IA')

    def _pick_link(self, _=None):
        cur = self.lb.curselection()
        if cur:
            self.sel_link = self.link_rows[cur[0]]['id']
            self._fill_link()
            self.nb.select(1)

    def _edit_link(self, **fields):
        """Modifie le lien sélectionné ; doublon, boucle ou relation vide : message, rien n'est changé."""
        if self.sel_link not in self.lnks:
            return
        try:
            self.app.db.update_link(self.sel_link, **fields)
        except ValueError as e:
            messagebox.showerror(tr('Lien'), tr(str(e)) if 'Champs' not in str(e) else tr('Relation vide.'))
            return
        self.refresh()

    def _save_link(self):
        self._edit_link(relation=self.l_relation.get().strip(), confidence=self.l_conf.get(),
                        reason=self.l_reason.get('1.0', 'end').strip())

    def _swap_link(self):
        ln = self.lnks.get(self.sel_link)
        if ln:
            self._edit_link(src=ln['dst'], dst=ln['src'])

    def _ent_label(self, i):
        e = self.ents[i]
        return f"{e['kind']} : {e['value'][:50]}"

    def _reattach(self):
        """Rattache le lien à d'autres entités (De / Vers)."""
        ln = self.lnks.get(self.sel_link)
        if not ln:
            return
        ids = sorted(self.ents, key=lambda i: (self.ents[i]['kind'], self.ents[i]['value'].lower()))
        labels = [self._ent_label(i) for i in ids]
        top = tk.Toplevel(self)
        top.title(tr('Changer les entités du lien'))
        top.transient(self.winfo_toplevel())
        boxes = []  # sélection par position : deux libellés tronqués peuvent être identiques
        for text, cur in ((tr('De'), ln['src']), (tr('Vers'), ln['dst'])):
            ttk.Label(top, text=text).pack(anchor='w', padx=12, pady=(12, 2))
            box = ttk.Combobox(top, values=labels, state='readonly', width=50)
            box.pack(fill='x', padx=12)
            box.current(ids.index(cur))
            boxes.append(box)

        def ok():
            s, d = boxes[0].current(), boxes[1].current()
            top.destroy()
            self._edit_link(src=ids[s], dst=ids[d])
        ttk.Button(top, text=tr('Enregistrer le lien'), style='Accent.TButton', command=ok).pack(pady=12)
        top.bind('<Escape>', lambda e: top.destroy())
        try:
            top.grab_set()
        except tk.TclError:
            pass

    def _merge(self):
        """Fusionne une autre entité dans l'entité sélectionnée (doublon écrit autrement)."""
        e = self.ents.get(self.sel)
        if not e:
            return
        others = sorted((i for i in self.ents if i != self.sel),
                        key=lambda i: (self.ents[i]['kind'] != e['kind'], self.ents[i]['value'].lower()))
        if not others:
            return
        top = tk.Toplevel(self)
        top.title(tr('Fusionner avec…'))
        top.transient(self.winfo_toplevel())
        ttk.Label(top, text=tr("Entité à fondre dans « {v} » : ses liens, sources et notes passent sur celle-ci, "
                               "puis elle est supprimée.", v=e['value'][:40]), wraplength=380).pack(padx=12, pady=(12, 4))
        lb = tk.Listbox(top, width=55, height=min(len(others), 12), exportselection=False)
        lb.pack(padx=12, pady=4)
        for i in others:
            lb.insert('end', self._ent_label(i))

        def ok():
            if not lb.curselection():
                return
            drop = others[lb.curselection()[0]]
            top.destroy()
            if messagebox.askyesno(tr('Fusionner'), tr('Fusionner « {v} » dans « {v2} » ? Cette action est définitive.',
                                                         v=self.ents[drop]['value'][:40], v2=e['value'][:40])):
                self.app.db.merge_entities(self.sel, drop)
                self.refresh()
        ttk.Button(top, text=tr('Fusionner'), style='Accent.TButton', command=ok).pack(pady=(4, 12))
        top.bind('<Escape>', lambda ev: top.destroy())
        try:
            top.grab_set()
        except tk.TclError:
            pass

    def _validate_link(self):
        ln = self.lnks.get(self.sel_link)
        if ln and self._is_ai_hypothesis(ln) and messagebox.askyesno(
                tr('Valider'), tr("Confirmer la relation « {v} » proposée par l'IA comme correspondance possible ? Elle ne devient pas un fait vérifié.", v=ln['relation'])):
            self.app.db.update_link(self.sel_link, confidence='possible')
            self.refresh()

    def _set_conf(self, _=None):
        if self.sel in self.ents:
            self.app.db.update_entity(self.sel, confidence=self.v_conf.get())
            self.refresh()

    def _save_note(self):
        if self.sel in self.ents:
            self.app.db.update_entity(self.sel, note=self.note.get('1.0', 'end').strip())
            self.refresh()

    def _del_link(self):
        cur = self.lb.curselection()
        if cur and messagebox.askyesno(tr('Supprimer'), tr('Supprimer ce lien ?')):
            self.app.db.delete_link(self.link_rows[cur[0]]['id'])
            self.refresh()

    def _open(self):
        e = self.ents.get(self.sel)
        if e and e['value'].startswith(('http://', 'https://')):
            webbrowser.open(e['value'])

    def _del_ent(self):
        e = self.ents.get(self.sel)
        if e and messagebox.askyesno(tr('Supprimer'), tr("Supprimer l'entité « {v} » et ses liens ?", v=e['value'][:40])):
            self.app.db.delete_entity(self.sel)
            self.pos.pop(self.sel, None)
            self.sel = None
            self.refresh()

    def _add_entity(self):
        inv, value = self.app.active, self.a_value.get().strip()
        if not inv or not value:
            return
        self.app.db.add_entity(inv, self.a_kind.get().strip() or 'autre', value, self.a_conf.get(), 'manuel',
                               self.a_note.get('1.0', 'end').strip())
        self.a_value.set('')
        self.a_note.delete('1.0', 'end')
        self.refresh()

    def add_profiles(self):
        inv_id = self.app.active
        if not inv_id:
            return
        db = self.app.db
        urls = [r for r in db.results(inv_id) if r['kind'] == 'url']
        added = 0
        if urls:
            root = db.add_entity(inv_id, 'cible', db.get(inv_id)['target'], 'vérifié', 'saisie')
            for r in urls:
                parts = urlsplit(r['value'])
                site = not parts.path.strip('/')  # Holehe « [+] twitter.com » : inscrit sur le site, pas un profil
                if site:
                    eid = db.add_entity(inv_id, 'domaine', parts.hostname or r['value'], 'possible', r['tools'])
                else:
                    eid = db.add_entity(inv_id, 'profil', r['value'], 'possible', r['tools'])
                added += db.link(inv_id, root, eid, 'inscrit sur' if site else 'compte possible',
                                 'possible', r['tools']) is not None
        if added:
            db.event(inv_id, 'graphe', '', f'{added} profil(s) ajouté(s)')
        self.refresh()
        self.app.notify(tr('{n} profil(s) ajouté(s)', n=added) if added else tr('Aucun profil à ajouter'),
                        'ok' if added else 'info')
        return added

    def _create_link(self, a, b, relation, confidence, reason=''):
        self.app.db.link(self.app.active, a, b, relation, confidence, 'manuel', reason, 'manuel')
        self.refresh()

    def _link_dialog(self, a, b):
        top = tk.Toplevel(self)
        top.title(tr('Nouveau lien'))
        top.transient(self.winfo_toplevel())
        rel, conf, why = tk.StringVar(), tk.StringVar(value='hypothèse'), tk.StringVar()
        ttk.Label(top, text=tr('Relation')).pack(anchor='w', padx=12, pady=(12, 2))
        ent = ttk.Entry(top, textvariable=rel, width=30)
        ent.pack(padx=12)
        theme.hint(ent, tr('ex. : utilise, appartient à, même personne que'))
        ttk.Label(top, text=tr('Confiance')).pack(anchor='w', padx=12, pady=(8, 2))
        ttk.Combobox(top, textvariable=conf, values=store.CONFIDENCE, state='readonly').pack(fill='x', padx=12)
        ttk.Label(top, text=tr('Justification')).pack(anchor='w', padx=12, pady=(8, 2))
        why_e = ttk.Entry(top, textvariable=why, width=30)
        why_e.pack(padx=12)
        theme.hint(why_e, tr('ex. : même e-mail cité sur les deux profils'))

        def ok():
            if rel.get().strip():
                self._create_link(a, b, rel.get().strip(), conf.get(), why.get().strip())
                top.destroy()
        ttk.Button(top, text=tr('Créer'), style='Accent.TButton', command=ok).pack(pady=12)
        top.bind('<Return>', lambda e: ok())
        top.bind('<Escape>', lambda e: top.destroy())
        ent.focus_set()
        try:
            top.grab_set()
        except tk.TclError:  # fenêtre pas encore visible
            pass

    # --- clusters, export, comparaison
    def toggle_clusters(self):
        self.clustered = not self.clustered
        if self.clustered:
            self._cluster_layout()
        else:
            self.relayout()
        self.redraw()

    def _cluster_layout(self):
        """Une cellule de grille par composante connexe, chacune disposée par `layout`."""
        ents, lks = self._filtered()
        groups = clusters([e['id'] for e in ents], lks)
        w, h = self._view()
        cols = math.ceil(math.sqrt(len(groups))) or 1
        rows = math.ceil(len(groups) / cols) or 1
        cw, ch = w / cols, h / rows
        edges = [(ln['src'], ln['dst']) for ln in lks]
        for n, g in enumerate(groups):
            ox, oy = (n % cols) * cw, (n // cols) * ch
            for i, (x, y) in layout(g, edges, cw, ch).items():
                self.pos[i] = (self.canvas.canvasx(0) + ox + x, self.canvas.canvasy(0) + oy + y)

    def export(self):
        if not self.app.active:
            return
        path = filedialog.asksaveasfilename(parent=self, defaultextension='.json', filetypes=[
            (n, '*' + ext) for n, ext in EXPORT_FORMATS], title=tr('Exporter le graphe affiché'))
        if not path:
            return
        fmt = {ext: ext[1:] for _, ext in EXPORT_FORMATS}.get(os.path.splitext(path)[1].lower(), 'json')
        ents, lks = self._filtered()
        data = security.redact_all({'e': ents, 'l': lks}, [s for s in self.app.secrets() if s])
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(export_graph(data['e'], data['l'], fmt))
        except OSError as exc:  # disque plein, droits, fichier verrouillé : message, pas de trace Tk
            messagebox.showerror(tr('Exporter'), tr('Écriture impossible : {v}', v=exc.strerror or exc))
            return
        security.private(path)

    def _pick_investigation(self):
        """Id d'une autre investigation choisie par l'utilisateur, ou None."""
        others = [i for i in self.app.db.search('') if i['id'] != self.app.active]
        if not others:
            messagebox.showinfo(tr('Comparer'), tr("Aucune autre investigation à comparer."))
            return None
        top = tk.Toplevel(self)
        top.title(tr('Comparer avec…'))
        top.transient(self.winfo_toplevel())
        lb = tk.Listbox(top, width=50, height=min(len(others), 12), exportselection=False)
        lb.pack(padx=12, pady=12)
        for i in others:
            lb.insert('end', tr('{v} — {v2}', v=i['name'], v2=i['target']))
        out = {}

        def ok():
            if lb.curselection():
                out['id'] = others[lb.curselection()[0]]['id']
                top.destroy()
        ttk.Button(top, text=tr('Comparer'), style='Accent.TButton', command=ok).pack(pady=(0, 12))
        top.bind('<Escape>', lambda e: top.destroy())
        top.grab_set()
        self.wait_window(top)
        return out.get('id')

    def compare(self):
        other = self.app.active and self._pick_investigation()
        if other:
            self._compare_with(other)

    def _compare_with(self, other):
        db = self.app.db
        res = compare_graphs(db.entities(self.app.active), db.entities(other))
        fmt = lambda rows: '\n'.join(f'  [{k}] {v}' for k, v in rows) or tr('  (aucune)')  # noqa: E731
        text = (tr("Entités communes ({v})\n{v2}\n\nSeulement dans l'investigation active ({v3})\n{v4}\n\nSeulement dans l'autre ({v5})\n{v6}", v=len(res['communs']), v2=fmt(res['communs']), v3=len(res['seulement_a']), v4=fmt(res['seulement_a']), v5=len(res['seulement_b']), v6=fmt(res['seulement_b'])))
        theme.text_dialog(self.winfo_toplevel(), tr('Comparaison de graphes'),
                          tr("Comparaison par type et valeur ; la confiance de chaque entité n'est pas comparée."),
                          text, ok=None, cancel='Fermer')

    def _filtered(self):
        """(entités, liens) visibles selon les filtres de la barre."""
        kind = self.type_var.get()
        return filter_graph(list(self.ents.values()), list(self.lnks.values()),
                            kinds=None if kind == tr('Tous') else [kind],
                            confidences=[c for c in store.CONFIDENCE if self.fc[c].get()], text=self.q.get())

    # --- données
    def refresh(self):
        inv = self.app.active
        db = self.app.db
        ents = db.entities(inv) if inv else []
        self.ents = {e['id']: e for e in ents}
        self.lnks = {ln['id']: ln for ln in (db.links(inv) if inv else [])}
        for gone in set(self.pos) - set(self.ents):
            del self.pos[gone]
        if self.sel not in self.ents:
            self.sel = None
        if self.sel_link not in self.lnks:
            self.sel_link = None
        kinds = sorted({e['kind'] for e in ents})
        self.type_cb.configure(values=[tr('Tous')] + kinds)
        if self.type_var.get() not in [tr('Tous')] + kinds:
            self.type_var.set(tr('Tous'))
        self._place_new()
        self._fill_side()
        self.redraw()

    def _view(self):
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        return (w, h) if w > 100 and h > 100 else (800, 600)

    def _place_new(self):
        new = [i for i in self.ents if i not in self.pos]
        if not new:
            return
        w, h = self._view()
        ox, oy = self.canvas.canvasx(0), self.canvas.canvasy(0)
        if not self.pos:
            edges = [(ln['src'], ln['dst']) for ln in self.lnks.values()]
            for i, (x, y) in layout(new, edges, w, h).items():
                self.pos[i] = (ox + x, oy + y)
            return
        rnd = random.Random(len(self.pos))
        for i in new:
            near = next((self.pos[o] for ln in self.lnks.values() for s, o in ((ln['src'], ln['dst']),
                         (ln['dst'], ln['src'])) if s == i and o in self.pos), None)
            if near:
                self.pos[i] = (near[0] + rnd.uniform(-90, 90), near[1] + rnd.uniform(-90, 90))
            else:
                self.pos[i] = (ox + rnd.uniform(MARGIN, w - MARGIN), oy + rnd.uniform(MARGIN, h - MARGIN))

    def correlations(self):
        """Corrélations locales (sans IA) : calculées par l'onglet Suggestions de l'assistant."""
        self.app.show('assistant')
        page = self.app.pages['assistant']
        page.nb.select(page.t_sug)
        page.correlations()

    def ai_suggest(self):
        """Réutilise l'onglet Suggestions de l'assistant : confirmation d'envoi, puis revue avant tout ajout au graphe."""
        self.app.show('assistant')
        page = self.app.pages['assistant']
        page.nb.select(page.t_sug)
        page.ai_suggest()

    def ai_reorg(self):
        """L'IA relit le graphe et propose fusions, relations, confiances, suppressions ; rien sans revue."""
        self.app.pages['assistant'].ai_reorg(self.ai_status, self._review_reorg)

    def _review_reorg(self, inv, props):
        if not self.winfo_exists():
            return
        if not props:
            messagebox.showinfo(tr('Réorganiser par IA'), tr("L'IA ne propose aucun changement."))
            return
        top = tk.Toplevel(self)
        top.title(tr('Réorganiser par IA'))
        top.transient(self.winfo_toplevel())
        ttk.Label(top, text=tr("Propositions de l'IA, à vérifier : sélectionnez celles à appliquer. Les contradictions "
                               "sont seulement signalées."), wraplength=640).pack(anchor='w', padx=12, pady=(12, 4))
        tree = ttk.Treeview(top, columns=('t', 'e', 'r'), show='headings', height=min(len(props), 14))
        for col, text, w in (('t', tr('Type'), 100), ('e', tr('Élément'), 300), ('r', tr('Raison'), 300)):
            tree.heading(col, text=text, anchor='w')
            tree.column(col, width=w)
        tree.pack(fill='both', expand=True, padx=12, pady=4)
        kinds = {'merge': tr('fusion'), 'relation': tr('relation'), 'confidence': tr('confiance'),
                 'delete': tr('suppression'), 'contradiction': tr('contradiction')}
        for n, p in enumerate(props):
            tree.insert('', 'end', iid=str(n), values=(kinds[p['type']], p['label'], p['reason']))
        tree.selection_set([str(n) for n, p in enumerate(props) if p['type'] != 'contradiction'])
        self.reorg_tree = tree

        def apply():
            import analysis  # import tardif : analysis importe graph
            chosen = [props[int(i)] for i in tree.selection() if props[int(i)]['type'] != 'contradiction']
            if not chosen or not self.app.db.get(inv):
                return
            name = self.app.db.get(inv)['name']
            if not messagebox.askyesno(tr('Réorganiser par IA'), tr(
                    'Appliquer {v} changement(s) au graphe de « {name} » ? Les fusions et suppressions sont définitives.',
                    v=len(chosen), name=name)):
                return
            done, skipped = analysis.apply_reorg(self.app.db, inv, chosen)
            top.destroy()
            self.refresh()
            self.ai_status.configure(text=tr('{v} changement(s) appliqué(s)', v=done)
                                     + (tr(' · {v} ignoré(s)', v=skipped) if skipped else ''))
        bar = ttk.Frame(top)
        bar.pack(pady=(4, 12))
        ttk.Button(bar, text=tr('Appliquer la sélection'), style='Accent.TButton', command=apply).pack(side='left', padx=4)
        ttk.Button(bar, text=tr('Fermer'), command=top.destroy).pack(side='left', padx=4)
        top.bind('<Escape>', lambda e: top.destroy())
        self.reorg_apply = apply

    def relayout(self):
        self.pos.clear()
        self.zoom = 1.0
        self._place_new()
        self.redraw()

    def fit(self):
        vis = self._visible()
        if not vis:
            return
        w, h = self._view()
        ox, oy = self.canvas.canvasx(0), self.canvas.canvasy(0)
        xs, ys = [self.pos[i][0] for i in vis], [self.pos[i][1] for i in vis]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        s = min((w - 2 * MARGIN) / max(x1 - x0, 1), (h - 2 * MARGIN) / max(y1 - y0, 1), 3.0)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for i, (x, y) in list(self.pos.items()):
            self.pos[i] = (ox + w / 2 + (x - cx) * s, oy + h / 2 + (y - cy) * s)
        self.zoom = min(max(self.zoom * s, 0.2), 4.0)
        self.redraw()

    # --- dessin
    def _visible(self):
        return [e['id'] for e in self._filtered()[0]]

    def redraw(self):
        cv = self.canvas
        cv.delete('all')
        self.node_r, self.edge_items, self.rel_text = {}, {}, []
        w, h = self._view()
        cx, cy = cv.canvasx(w / 2), cv.canvasy(h / 2)
        if not self.app.active:
            cv.create_text(cx, cy - 20, text=tr('Aucune investigation active'), fill=theme.C['muted'],
                           font=self.fonts['h2'])
            cv.create_window(cx, cy + 20, window=self.btn_inv)
            return
        if not self.ents:
            cv.create_text(cx, cy - 20, text=tr('Aucune entité : lancez un enrichissement ou ajoutez les profils trouvés'),
                           fill=theme.C['muted'], font=self.fonts['base'])
            cv.create_window(cx, cy + 20, window=self.btn_add)
            return
        ents, lks = self._filtered()
        vis = {e['id'] for e in ents}
        self.cl_color = {}
        if self.clustered:
            groups = clusters(vis, lks)
            for n, g in enumerate(groups):
                self.cl_color.update({i: CLUSTER_COLORS[n % len(CLUSTER_COLORS)] for i in g})
            self.cl_info.set(tr('{v} cluster(s)', v=len(groups)))
        else:
            self.cl_info.set('')
        for ln in lks:
            lid, conf = ln['id'], ln['confidence']
            (x1, y1), (x2, y2) = self.pos[ln['src']], self.pos[ln['dst']]
            width = 3 if lid == self.sel_link else 2 if conf == 'vérifié' else 1
            line = cv.create_line(x1, y1, x2, y2, fill=theme.CONF[conf], width=width, dash=DASH[conf])
            label = ln['relation'] + (tr(' (hypothèse)') if conf == 'hypothèse' else '')
            txt = cv.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=label, fill=theme.C['muted'],
                                 font=self.small, state='hidden' if self.zoom < 0.7 else 'normal')
            self.rel_text.append(txt)
            self.edge_items[lid] = (line, txt, ln['src'], ln['dst'])
        q = self.q.get().strip().lower()
        for i in vis:
            e, (x, y) = self.ents[i], self.pos[i]
            r = (20 if e['kind'] == 'cible' else 14) * self.zoom
            self.node_r[i] = r
            tag = f'n{i}'
            if i == self.sel or (q and q in e['value'].lower()):
                cv.create_oval(x - r - 6, y - r - 6, x + r + 6, y + r + 6, outline=theme.C['accent'] if i != self.sel
                               else theme.C['fg'], width=2, tags=(tag,))
            cv.create_oval(x - r, y - r, x + r, y + r, fill=self.cl_color.get(i, theme.C['panel']), outline=theme.CONF[e['confidence']],
                           width=3, tags=(tag, 'node'))
            val = e['value'] if len(e['value']) <= 32 else e['value'][:31] + '…'
            cv.create_text(x, y + r + 9, text=val, fill=theme.C['fg'], font=self.small, tags=(tag,))
            cv.create_text(x, y + r + 21, text=e['kind'], fill=theme.C['muted'], font=self.small, tags=(tag,))

    # --- interaction
    def _node_at(self, x, y):
        for i in reversed(list(self.node_r)):
            px, py = self.pos[i]
            if math.hypot(x - px, y - py) <= self.node_r[i] + 2:
                return i
        return None

    def _select(self, i):
        self.sel = i
        self._fill_side()
        self.redraw()

    def _press(self, ev):
        x, y = self.canvas.canvasx(ev.x), self.canvas.canvasy(ev.y)
        n = self._node_at(x, y)
        self.moved = False
        if n is None:
            self.drag = None
            self.canvas.scan_mark(ev.x, ev.y)
            return
        if ev.state & 0x1 and self.sel in self.ents and n != self.sel:  # Maj + clic : créer un lien
            self._link_dialog(self.sel, n)
            return
        self.drag, self.last = n, (x, y)
        if n != self.sel:
            self._select(n)

    def _motion(self, ev):
        self.moved = True
        if self.drag is None:
            self.canvas.scan_dragto(ev.x, ev.y, gain=1)
            return
        x, y = self.canvas.canvasx(ev.x), self.canvas.canvasy(ev.y)
        dx, dy = x - self.last[0], y - self.last[1]
        self.last = (x, y)
        i = self.drag
        self.canvas.move(f'n{i}', dx, dy)
        self.pos[i] = (self.pos[i][0] + dx, self.pos[i][1] + dy)
        for line, txt, s, d in self.edge_items.values():
            if i in (s, d):
                (x1, y1), (x2, y2) = self.pos[s], self.pos[d]
                self.canvas.coords(line, x1, y1, x2, y2)
                self.canvas.coords(txt, (x1 + x2) / 2, (y1 + y2) / 2)

    def _release(self, ev):
        if self.drag is None and not self.moved and self.sel is not None:
            self._select(None)  # clic sur le fond : désélection
        self.drag = None

    def _wheel(self, ev):
        if not self.node_r:
            return
        up = ev.num == 4 or (ev.num != 5 and getattr(ev, 'delta', 0) > 0)
        f = 1.1 if up else 1 / 1.1
        if not 0.2 <= self.zoom * f <= 4.0:
            return
        x, y = self.canvas.canvasx(ev.x), self.canvas.canvasy(ev.y)
        self.canvas.scale('all', x, y, f, f)
        self.pos = {i: (x + (px - x) * f, y + (py - y) * f) for i, (px, py) in self.pos.items()}
        self.node_r = {i: r * f for i, r in self.node_r.items()}
        self.zoom *= f
        for t in self.rel_text:
            self.canvas.itemconfigure(t, state='hidden' if self.zoom < 0.7 else 'normal')
