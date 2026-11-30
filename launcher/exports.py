"""Exports d'une enquête Sonar : PDF, HTML, JSON, CSV (entrée : dict de store.Store.export)."""
import csv
import html
import json
import ntpath
from collections import Counter
from urllib.parse import urlsplit
from xml.sax.saxutils import escape

import security
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FORMATS = ('pdf', 'html', 'json', 'csv')
MASK = '<secret masqué>'
MAX_EVENTS = 500
LEVELS = (('vérifié', 'Faits vérifiés'), ('possible', 'Correspondances possibles'), ('hypothèse', 'Hypothèses'))
BADGE = {'vérifié': '#2e9e5b', 'possible': '#d99a1e', 'hypothèse': '#8a6fc9'}
LIMITS = ('Faux positifs possibles sur les correspondances de pseudo.',
          'Données publiques collectées à une date donnée : elles peuvent avoir changé depuis.',
          'Les hypothèses ne sont pas des faits.',
          "Aucune vérification d'identité n'a été effectuée.")


def _redact(obj, secrets):
    """Copie profonde avec chaque secret remplacé dans toutes les chaînes."""
    if isinstance(obj, str):
        return security.redact(obj, secrets)
    if isinstance(obj, list):
        return [_redact(x, secrets) for x in obj]
    if isinstance(obj, dict):
        return {k: _redact(v, secrets) for k, v in obj.items()}
    return obj


def _s(v):
    return '' if v is None else str(v)


def _norm(data):
    """Clés manquantes (exports version 1) comblées."""
    d = dict(data or {})
    d['investigation'] = d.get('investigation') or {}
    for k in ('events', 'results', 'reports', 'entities', 'links'):
        d[k] = d.get(k) or []
    return d


def _split(text):
    return [t.strip() for t in _s(text).split(',') if t.strip()]


def _domain(url):
    try:
        host = urlsplit(url).hostname or ''
    except ValueError:
        host = ''
    return host.removeprefix('www.') or 'autres'


def sections(data):
    """Modèle commun PDF/HTML : [(titre, blocs)]. Blocs : ('p', txt) ('h', txt) ('ul', [txt]) ('table', en-têtes, lignes)."""
    d = _norm(data)
    inv, ev, res, ents = d['investigation'], d['events'], d['results'], d['entities']
    by_id = {e.get('id'): e for e in ents}
    lvl = Counter(e.get('confidence') for e in ents)
    tools = sorted({e.get('tool') for e in ev if e.get('kind') in ('lancement', 'fin') and e.get('tool')})
    enrich = sorted({e.get('tool') for e in ev if e.get('kind') == 'enrichissement' and e.get('tool')})
    out = [('Résumé', [('ul', [
        f"Cible : {_s(inv.get('target'))}",
        f"Créée : {_s(inv.get('created'))} - mise à jour : {_s(inv.get('updated'))}",
        f'Résultats : {len(res)}',
        'Entités : ' + f'{len(ents)} (' + ', '.join(f'{lvl.get(k, 0)} {k}' for k, _ in LEVELS) + ')',
        'Outils utilisés : ' + (', '.join(tools + enrich) or 'aucun'),
    ])])]
    out.append(('Périmètre et cadre', [
        ('p', 'Autorisation / périmètre : ' + (_s(inv.get('scope')) or 'non renseigné')),
        ('p', 'Catégories : ' + (_s(inv.get('categories')) or 'non renseignées')),
        ('p', 'Description : ' + (_s(inv.get('description')) or 'aucune'))]))
    out.append(('Méthodologie', [
        ('p', 'Outils lancés : ' + (', '.join(tools) or 'aucun')),
        ('p', "Modules d'enrichissement : " + (', '.join(enrich) or 'aucun')),
        ('p', 'Collecte automatisée ; les résultats ne sont pas vérifiés manuellement sauf mention contraire.')]))
    blocks = [('table', ['Date', 'Type', 'Outil', 'Détail'],
               [[_s(e.get('ts')), _s(e.get('kind')), _s(e.get('tool')), _s(e.get('detail'))] for e in ev[:MAX_EVENTS]])]
    if len(ev) > MAX_EVENTS:
        blocks.append(('p', f'Tableau tronqué : {MAX_EVENTS} événements affichés sur {len(ev)}.'))
    out.append(('Chronologie', blocks))
    groups = {}
    for r in res:
        groups.setdefault(_domain(_s(r.get('value'))), []).append(r)
    blocks = [b for dom in sorted(groups) for b in (
        ('h', f'{dom} ({len(groups[dom])})'),
        ('table', ['Valeur', 'Sources', 'Statut'],
         [[_s(r.get('value')), _s(r.get('tools')), _s(r.get('status'))] for r in groups[dom]]))]
    out.append(('Résultats par catégorie', blocks or [('p', 'Aucun résultat.')]))
    blocks = []
    for lv, title in LEVELS:
        sub = [e for e in ents if e.get('confidence') == lv]
        rels = []
        for k in d['links']:
            if k.get('confidence') == lv:
                a, b = by_id.get(k.get('src'), {}), by_id.get(k.get('dst'), {})
                rels.append(f"{_s(a.get('value') or k.get('src'))} - {_s(k.get('relation'))} → "
                            f"{_s(b.get('value') or k.get('dst'))} ({lv}, {_s(k.get('source'))})")
        blocks.append(('h', title))
        blocks.append(('table', ['Type', 'Valeur', 'Confiance', 'Source', 'Note'],
                       [[_s(e.get('kind')), _s(e.get('value')), lv, _s(e.get('source')), _s(e.get('note'))]
                        for e in sub]) if sub else ('p', 'Aucune entité.'))
        if rels:
            blocks += [('p', 'Relations :'), ('ul', rels)]
    out.append(('Entités et relations', blocks))
    src = Counter(t for r in res for t in _split(r.get('tools')))
    src.update(_s(e.get('source')) for e in ents if e.get('source'))
    out.append(('Sources', [('table', ['Source', 'Éléments'], [[k, str(n)] for k, n in src.most_common()])
                            if src else ('p', 'Aucune source.')]))
    out.append(("Notes de l'enquêteur", [('p', _s(inv.get('notes')) or 'Aucune note.')]))
    out.append(('Limites', [('ul', list(LIMITS))]))
    out.append(("Rapports d'outils", [('table', ['Date', 'Outil', 'Fichier'],
                                       [[_s(r.get('ts')), _s(r.get('tool')), ntpath.basename(_s(r.get('path')))]
                                        for r in d['reports']])
                                      if d['reports'] else ('p', 'Aucun rapport.')]))
    return out


def _is_url(t):
    return t.startswith(('http://', 'https://'))


# ---------- HTML ----------
CSS = """body{font:14px/1.5 system-ui,sans-serif;background:#1c1e22;color:#e4e6ea;max-width:960px;margin:2em auto;padding:0 1em}
h1{font-size:1.6em}h2{border-bottom:1px solid #444;padding-bottom:.2em;margin-top:1.8em}h3{color:#b9c0cc}
table{border-collapse:collapse;width:100%;margin:.5em 0}th,td{border:1px solid #444;padding:4px 8px;text-align:left;vertical-align:top;word-break:break-word}
th{background:#2a2d33}a{color:#7db7ff}.b{color:#fff;border-radius:9px;padding:1px 8px;font-size:.85em}
@media print{body{background:#fff;color:#000}h3{color:#333}a{color:#003c8f}th{background:#eee}td,th{border-color:#999}}"""


def _cell(t):
    e = html.escape(t)
    if t in BADGE:
        return f'<span class="b" style="background:{BADGE[t]}">{e}</span>'
    if _is_url(t):
        return f'<a href="{e}" rel="noopener noreferrer">{e}</a>'
    return e


def _html(data):
    inv = _norm(data)['investigation']
    h = [f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>{html.escape(_s(inv.get("name")))}</title>'
         f'<style>{CSS}</style></head><body><h1>Rapport d\'enquête : {html.escape(_s(inv.get("name")))}</h1>']
    for title, blocks in sections(data):
        h.append(f'<h2>{html.escape(title)}</h2>')
        for b in blocks:
            if b[0] == 'p':
                h.append(f'<p>{html.escape(b[1])}</p>')
            elif b[0] == 'h':
                h.append(f'<h3>{html.escape(b[1])}</h3>')
            elif b[0] == 'ul':
                h.append('<ul>' + ''.join(f'<li>{html.escape(i)}</li>' for i in b[1]) + '</ul>')
            else:
                h.append('<table><tr>' + ''.join(f'<th>{html.escape(c)}</th>' for c in b[1]) + '</tr>'
                         + ''.join('<tr>' + ''.join(f'<td>{_cell(c)}</td>' for c in r) + '</tr>' for r in b[2])
                         + '</table>')
    return ''.join(h) + '</body></html>'


# ---------- PDF ----------
def _latin(text):
    # la police du PDF ne couvre que le jeu cp1252 : emojis retirés, accents gardés
    return text.encode('cp1252', 'ignore').decode('cp1252')


def _pdf(data, path):
    st = getSampleStyleSheet()
    small = st['BodyText'].clone('small', fontSize=8, leading=10)
    inv = _norm(data)['investigation']
    p = lambda t, s='Normal': Paragraph(escape(_latin(t)), st[s])
    story = [p(f"Rapport d'enquête : {_s(inv.get('name'))}", 'Title')]
    for title, blocks in sections(data):
        story.append(p(title, 'Heading2'))
        for b in blocks:
            if b[0] == 'p':
                story.append(p(b[1]))
            elif b[0] == 'h':
                story.append(p(b[1], 'Heading3'))
            elif b[0] == 'ul':
                story += [p('• ' + i) for i in b[1]]
            else:
                def cell(t):
                    u = escape(_latin(t))
                    h = escape(_latin(t), {'"': '&quot;'})
                    return Paragraph(f'<link href="{h}" color="blue">{u}</link>' if _is_url(t) else u, small)
                rows = [[Paragraph(f'<b>{escape(_latin(c))}</b>', small) for c in b[1]]] + \
                       [[cell(c) for c in r] for r in b[2]]
                t = Table(rows, repeatRows=1)
                t.setStyle(TableStyle([('GRID', (0, 0), (-1, -1), 0.4, colors.grey),
                                       ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                                       ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
                story.append(t)
            story.append(Spacer(1, 6))
    SimpleDocTemplate(path, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36,
                      title=_latin(_s(inv.get('name')))).build(story)


# ---------- CSV / JSON ----------
def _csv_cell(v):
    """Anti injection de formule (Excel/LibreOffice) : préfixe « ' » si la cellule commence par = + - @ ou TAB/CR."""
    return "'" + v if isinstance(v, str) and v[:1] in ('=', '+', '-', '@', '\t', '\r') else v


class _Safe:
    def __init__(self, w):
        self.w = w

    def writerow(self, row):
        self.w.writerow([_csv_cell(c) for c in row])


def _csv(data, path):
    d = _norm(data)
    by_id = {e.get('id'): e for e in d['entities']}
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = _Safe(csv.writer(f))
        w.writerow(['type', 'date', 'catégorie/kind', 'valeur', 'confiance', 'sources', 'détail'])
        for r in d['results']:
            w.writerow(['résultat', r.get('first_seen'), r.get('kind'), r.get('value'), '', r.get('tools'), r.get('status')])
        for e in d['entities']:
            w.writerow(['entité', e.get('created'), e.get('kind'), e.get('value'), e.get('confidence'),
                        e.get('source'), e.get('note')])
        for k in d['links']:
            a, b = by_id.get(k.get('src'), {}), by_id.get(k.get('dst'), {})
            w.writerow(['relation', k.get('created'), k.get('relation'),
                        f"{a.get('value', k.get('src'))} -> {b.get('value', k.get('dst'))}",
                        k.get('confidence'), k.get('source'), ''])
        for e in d['events']:
            w.writerow(['événement', e.get('ts'), e.get('kind'), e.get('tool'), '', '', e.get('detail')])


def write(data, fmt, path, secrets=()):
    """Écrit l'export dans path et le renvoie ; ValueError si le format est inconnu."""
    if fmt not in FORMATS:
        raise ValueError(f'format inconnu : {fmt}')
    data = _redact(_norm(data), [s for s in secrets if s])
    if fmt == 'json':
        # seuls les noms de fichiers des rapports sont gardés (pas de chemins locaux)
        data['reports'] = [dict(r, path=ntpath.basename(_s(r.get('path')))) for r in data['reports']]
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    elif fmt == 'csv':
        _csv(data, path)
    elif fmt == 'html':
        with open(path, 'w', encoding='utf-8') as f:
            f.write(_html(data))
    else:
        _pdf(data, path)
    return path
