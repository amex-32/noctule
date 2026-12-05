"""Exports d'une enquête Noctule : PDF, HTML, JSON, CSV (entrée : dict de store.Store.export)."""
import base64
import csv
import html
import io
import json
import ntpath
import os
import re
import time
from collections import Counter
from urllib.parse import urlsplit
from xml.sax.saxutils import escape

import security
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.utils import ImageReader
from PIL import Image as PILImage
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FORMATS = ('pdf', 'html', 'json', 'csv')
MASK = '<secret masqué>'
MAX_EVENTS = 500
MAX_LINKS = 300
MAX_AI = 8000
MAX_IMAGES = 10
MAX_IMG_BYTES = 2 * 1024 * 1024
MAX_IMG_PIXELS = 40_000_000  # bombe de décompression : un PNG de 2 Mo peut décrire des Go de pixels
REPORT_DIR = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'Reports'))
IMG_EXT = ('.png', '.jpg', '.jpeg')
LEVELS = (('vérifié', 'Faits vérifiés'), ('possible', 'Correspondances possibles'), ('hypothèse', 'Hypothèses'))
BADGE = {'vérifié': '#2e9e5b', 'possible': '#d99a1e', 'hypothèse': '#8a6fc9'}
LIMITS = ('Faux positifs possibles sur les correspondances de pseudo.',
          'Données publiques collectées à une date donnée : elles peuvent avoir changé depuis.',
          'Les hypothèses ne sont pas des faits.',
          "Aucune vérification d'identité n'a été effectuée.")
AI_TITLE = 'Synthèse IA (hypothèse, à vérifier)'
ORDER = ('couverture', 'infos', 'resume', 'methodo', 'chrono', 'resultats', 'entites', 'relations', 'sources',
         'confiance', 'hypotheses', 'doublons', 'historique', 'limites', 'conclusion', 'captures')
TITLES = {'couverture': 'Couverture', 'infos': "Informations sur l'investigation", 'resume': 'Résumé exécutif',
          'methodo': 'Méthodologie', 'chrono': 'Chronologie', 'resultats': 'Résultats par catégorie',
          'entites': 'Entités', 'relations': 'Relations', 'sources': 'Sources',
          'confiance': 'Niveaux de confiance', 'hypotheses': 'Hypothèses', 'doublons': 'Doublons détectés',
          'historique': 'Historique des modifications', 'limites': 'Limites', 'conclusion': 'Conclusion',
          'captures': "Captures d'écran", 'ia': 'Synthèse IA (hypothèse, à vérifier)'}
TEMPLATES = {'complet': ORDER,
             'synthese': ('couverture', 'infos', 'resume', 'hypotheses', 'conclusion'),
             'technique': tuple(k for k in ORDER if k != 'resume')}
TEMPLATE_LABELS = {'complet': 'Complet', 'synthese': 'Synthèse', 'technique': 'Technique'}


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


def _dkey(v):
    """Clé de comparaison des doublons : casse, espaces, « www. » et slash final ignorés."""
    k = re.sub(r'\s+', ' ', _s(v)).strip().lower()
    k = re.sub(r'^(https?://)www\.', r'\1', k).removeprefix('www.')
    return k.rstrip('/')


def duplicates(data):
    """Groupes de valeurs identiques à la normalisation près : [{'type', 'key', 'items'}] (fonction pure)."""
    d = _norm(data)
    out = []
    for typ, rows, label in (('résultat', d['results'], lambda r: _s(r.get('value'))),
                             ('entité', d['entities'], lambda r: f"{_s(r.get('kind'))} : {_s(r.get('value'))}")):
        groups = {}
        for r in rows:
            k = _dkey(r.get('value'))
            if k:
                groups.setdefault(k, []).append(label(r))
        out += [{'type': typ, 'key': k, 'items': v} for k, v in groups.items() if len(v) > 1]
    return out


def _in_reports(path):
    """Chemin réel (liens résolus) dans Reports : une capture n'est jamais lue ailleurs."""
    try:
        return os.path.commonpath([REPORT_DIR, os.path.realpath(path)]) == REPORT_DIR
    except ValueError:  # autre lecteur, chemin réseau
        return False


def _images(d):
    """Rapports listés qui sont des captures (.png/.jpg) existantes : [(nom, chemin)], 10 au plus."""
    out = []
    for r in d['reports']:
        p = _s(r.get('path'))
        if os.path.splitext(p)[1].lower() in IMG_EXT and _in_reports(p) and os.path.isfile(p):
            out.append((ntpath.basename(p), p))
    return out[:MAX_IMAGES]


def _load_image(path):
    """(octets, type MIME) d'une vraie image PNG/JPEG d'au plus 2 Mo, sinon None."""
    try:
        if os.path.getsize(path) > MAX_IMG_BYTES:
            return None
        with open(path, 'rb') as f:
            raw = f.read()
    except OSError:
        return None
    mime = 'image/png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'image/jpeg' if raw.startswith(b'\xff\xd8') else None
    if not mime:
        return None
    try:  # en-tête seulement (ouverture paresseuse) : format et dimensions vérifiés avant tout décodage
        with PILImage.open(io.BytesIO(raw)) as im:
            ok = im.format in ('PNG', 'JPEG') and 0 < im.width * im.height <= MAX_IMG_PIXELS
    except Exception:  # noqa: BLE001 : image illisible ou bombe refusée par Pillow
        return None
    return (raw, mime) if ok else None


def _paras(text):
    return [('p', t.strip()) for t in re.split(r'\n\s*\n', _s(text)) if t.strip()]


def sections(data, template='complet', ai_summary='', now=None):
    """Modèle commun PDF/HTML : [(titre, blocs)]. Blocs : ('p', txt) ('h', txt) ('ul', [txt]) ('table', en-têtes, lignes)
    ('img', nom, chemin). Titres numérotés dans l'ordre du modèle."""
    if template not in TEMPLATES:
        raise ValueError(f'modèle inconnu : {template}')
    d = _norm(data)
    inv, ev, res, ents, links = d['investigation'], d['events'], d['results'], d['entities'], d['links']
    by_id = {e.get('id'): e for e in ents}
    lvl = Counter(e.get('confidence') for e in ents)
    tools = sorted({e.get('tool') for e in ev if e.get('kind') in ('lancement', 'fin') and e.get('tool')})
    enrich = sorted({e.get('tool') for e in ev if e.get('kind') == 'enrichissement' and e.get('tool')})
    hyp_e = [e for e in ents if e.get('confidence') == 'hypothèse']
    hyp_l = [k for k in links if k.get('confidence') == 'hypothèse']
    imgs = _images(d)
    B = {}
    B['couverture'] = [('p', f"Investigation : {_s(inv.get('name'))}"), ('p', f"Cible : {_s(inv.get('target'))}"),
                       ('p', 'Date de génération : ' + (now or time.strftime('%Y-%m-%d %H:%M'))),
                       ('p', 'Document confidentiel')]
    B['infos'] = [('table', ['Champ', 'Valeur'], [
        ['Nom', _s(inv.get('name'))], ['Cible', _s(inv.get('target'))],
        ['Catégories', _s(inv.get('categories')) or 'non renseignées'],
        ['Autorisation / périmètre', _s(inv.get('scope')) or 'non renseigné'],
        ['Description', _s(inv.get('description')) or 'aucune'],
        ['Créée', _s(inv.get('created'))], ['Mise à jour', _s(inv.get('updated'))]])]
    main = [f"{_s(e.get('kind'))} : {_s(e.get('value'))}" for e in ents if e.get('confidence') == 'vérifié'][:5]
    B['resume'] = [('ul', [
        f'Résultats collectés : {len(res)}',
        'Entités : ' + f'{len(ents)} (' + ', '.join(f'{lvl.get(k, 0)} {k}' for k, _ in LEVELS) + ')',
        f'Relations : {len(links)}',
        'Entités vérifiées principales : ' + ('; '.join(main) or 'aucune'),
        f'Hypothèses : {len(hyp_e) + len(hyp_l)} ({len(hyp_e)} entités, {len(hyp_l)} relations)',
        'Outils utilisés : ' + (', '.join(tools + enrich) or 'aucun')])]
    ai = _s(ai_summary).strip()[:MAX_AI]
    ai_blocks = ([('h', AI_TITLE), ('p', "Texte généré par un modèle d'IA : non vérifié, à traiter comme une hypothèse.")]
                 + _paras(ai)) if ai else []
    B['methodo'] = [
        ('p', 'Outils lancés : ' + (', '.join(tools) or 'aucun')),
        ('p', "Modules d'enrichissement : " + (', '.join(enrich) or 'aucun')),
        ('p', 'Collecte automatisée ; les résultats ne sont pas vérifiés manuellement sauf mention contraire.')]
    blocks = [('table', ['Date', 'Type', 'Outil', 'Détail'],
               [[_s(e.get('ts')), _s(e.get('kind')), _s(e.get('tool')), _s(e.get('detail'))] for e in ev[:MAX_EVENTS]])]
    if len(ev) > MAX_EVENTS:
        blocks.append(('p', f'Tableau tronqué : {MAX_EVENTS} événements affichés sur {len(ev)}.'))
    B['chrono'] = blocks
    groups = {}
    for r in res:
        groups.setdefault(_domain(_s(r.get('value'))), []).append(r)
    B['resultats'] = [b for dom in sorted(groups) for b in (
        ('h', f'{dom} ({len(groups[dom])})'),
        ('table', ['Valeur', 'Sources', 'Statut'],
         [[_s(r.get('value')), _s(r.get('tools')), _s(r.get('status'))] for r in groups[dom]]))] \
        or [('p', 'Aucun résultat.')]
    blocks = []
    for lv, title in LEVELS:
        sub = [e for e in ents if e.get('confidence') == lv]
        blocks.append(('h', title))
        blocks.append(('table', ['Type', 'Valeur', 'Confiance', 'Source', 'Note'],
                       [[_s(e.get('kind')), _s(e.get('value')), lv, _s(e.get('source')), _s(e.get('note'))]
                        for e in sub]) if sub else ('p', 'Aucune entité.'))
    B['entites'] = blocks

    def rel(k):
        a, b = by_id.get(k.get('src'), {}), by_id.get(k.get('dst'), {})
        return f"{_s(a.get('value') or k.get('src'))} - {_s(k.get('relation'))} → {_s(b.get('value') or k.get('dst'))}"
    B['relations'] = [('table', ['Relation', 'Origine', 'Source', 'Date', 'Confiance', 'Justification'],
                       [[rel(k), _s(k.get('origin')) or 'inconnue', _s(k.get('source')), _s(k.get('created')),
                         _s(k.get('confidence')), _s(k.get('reason'))] for k in links])
                      if links else ('p', 'Aucune relation.')]
    src = Counter(t for r in res for t in _split(r.get('tools')))
    src.update(_s(e.get('source')) for e in ents if e.get('source'))
    dates = {}
    for e in ev:
        if e.get('tool') and e.get('kind') in ('lancement', 'fin', 'enrichissement'):
            dates.setdefault(e['tool'], []).append(_s(e.get('ts')))
    blocks = [('table', ['Source', 'Éléments', 'Collecte (première - dernière)'],
               [[k, str(n), (f'{min(dates[k])} - {max(dates[k])}' if k in dates else 'n/d')]
                for k, n in src.most_common()]) if src else ('p', 'Aucune source.')]
    urls = [r for r in res if _is_url(_s(r.get('value')))]
    if urls:
        blocks.append(('h', 'Liens collectés'))
        blocks.append(('table', ['Lien', 'Outils', 'Date de collecte'],
                       [[_s(r.get('value')), _s(r.get('tools')), _s(r.get('first_seen'))] for r in urls[:MAX_LINKS]]))
        if len(urls) > MAX_LINKS:
            blocks.append(('p', f'Tableau tronqué : {MAX_LINKS} liens affichés sur {len(urls)}.'))
    if d['reports']:
        blocks.append(('h', "Rapports d'outils"))
        blocks.append(('table', ['Date', 'Outil', 'Fichier'],
                       [[_s(r.get('ts')), _s(r.get('tool')), ntpath.basename(_s(r.get('path')))] for r in d['reports']]))
    B['sources'] = blocks
    B['confiance'] = [
        ('table', ['Niveau', 'Entités', 'Relations', 'Signification'],
         [['vérifié', str(lvl.get('vérifié', 0)), str(sum(k.get('confidence') == 'vérifié' for k in links)),
           'Confirmé par une source fiable ou une vérification manuelle.'],
          ['possible', str(lvl.get('possible', 0)), str(sum(k.get('confidence') == 'possible' for k in links)),
           'Correspondance plausible, non confirmée.'],
          ['hypothèse', str(lvl.get('hypothèse', 0)), str(len(hyp_l)), 'Piste à vérifier : jamais un fait.']])]
    hrows = [['entité', f"{_s(e.get('kind'))} : {_s(e.get('value'))}", _s(e.get('source')), _s(e.get('note'))]
             for e in hyp_e] + [['relation', rel(k), _s(k.get('origin')) or _s(k.get('source')), _s(k.get('reason'))]
                                for k in hyp_l]
    B['hypotheses'] = [('p', "Éléments non vérifiés : à confirmer avant toute conclusion."),
                       ('table', ['Type', 'Élément', 'Origine / source', 'Justification'], hrows)] \
        if hrows else [('p', 'Aucune hypothèse enregistrée.')]
    dups = duplicates(d)
    B['doublons'] = [('table', ['Type', 'Valeur normalisée', 'Occurrences'],
                      [[x['type'], x['key'], ' ; '.join(x['items'])] for x in dups])] \
        if dups else [('p', 'Aucun doublon détecté.')]
    hist = [[_s(h.get('ts')), rel(k), _s(h.get('action')), _s(h.get('detail'))]
            for k in links for h in (k.get('history') or []) if isinstance(h, dict)]
    hist += [[_s(e.get('ts')), '', _s(e.get('kind')), _s(e.get('detail'))] for e in ev
             if e.get('kind') not in ('lancement', 'fin', 'enrichissement')]
    B['historique'] = [('table', ['Date', 'Relation', 'Action', 'Détail'], sorted(hist, key=lambda r: r[0]))] \
        if hist else [('p', 'Aucune modification enregistrée.')]
    B['limites'] = [('ul', list(LIMITS) + (["La synthèse IA est une hypothèse générée automatiquement."] if ai else []))]
    notes = _s(inv.get('notes')).strip()
    B['conclusion'] = _paras(notes) or [('p', (
        f"Cette investigation a rassemblé {len(res)} résultats et {len(ents)} entités ({lvl.get('vérifié', 0)} vérifiées, "
        f"{len(hyp_e)} hypothèses). Les éléments non vérifiés doivent être confirmés avant toute décision ; "
        "ce rapport ne constitue pas une identification."))]
    B['captures'] = [('img', n, p) for n, p in imgs]
    B['ia'] = ai_blocks
    keys = [k for k in TEMPLATES[template] if k != 'captures' or imgs]
    if 'resume' in keys:
        B['resume'] += ai_blocks
    elif ai_blocks:  # pas de résumé exécutif : la synthèse IA garde sa place
        keys.insert(keys.index('methodo'), 'ia')
    return [(f'{n}. {TITLES[k]}', B[k]) for n, k in enumerate(keys, 1)]


def _is_url(t):
    return t.startswith(('http://', 'https://'))


# ---------- HTML ----------
CSS = """body{font:14px/1.5 system-ui,sans-serif;background:#1c1e22;color:#e4e6ea;max-width:960px;margin:2em auto;padding:0 1em}
h1{font-size:1.6em}h2{border-bottom:1px solid #444;padding-bottom:.2em;margin-top:1.8em}h3{color:#b9c0cc}
table{border-collapse:collapse;width:100%;margin:.5em 0}th,td{border:1px solid #444;padding:4px 8px;text-align:left;vertical-align:top;word-break:break-word}
th{background:#2a2d33}a{color:#7db7ff}.b{color:#fff;border-radius:9px;padding:1px 8px;font-size:.85em}
figure{margin:.8em 0}figcaption{color:#b9c0cc;font-size:.85em}
@media print{body{background:#fff;color:#000}h3{color:#333}a{color:#003c8f}th{background:#eee}td,th{border-color:#999}}"""


def _cell(t):
    e = html.escape(t)
    if t in BADGE:
        return f'<span class="b" style="background:{BADGE[t]}">{e}</span>'
    if _is_url(t):
        return f'<a href="{e}" rel="noopener noreferrer">{e}</a>'
    return e


def _html_img(name, path):
    img = _load_image(path)
    if not img:
        return ''
    raw, mime = img
    return (f'<figure><img src="data:{mime};base64,{base64.b64encode(raw).decode()}" alt="{html.escape(name)}" '
            f'style="max-width:100%;max-height:360px"><figcaption>{html.escape(name)}</figcaption></figure>')


def _html(data, template='complet', ai_summary=''):
    inv = _norm(data)['investigation']
    h = [f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>{html.escape(_s(inv.get("name")))}</title>'
         f'<style>{CSS}</style></head><body><h1>Rapport d\'enquête : {html.escape(_s(inv.get("name")))}</h1>']
    for title, blocks in sections(data, template, ai_summary):
        h.append(f'<h2>{html.escape(title)}</h2>')
        for b in blocks:
            if b[0] == 'p':
                h.append(f'<p>{html.escape(b[1])}</p>')
            elif b[0] == 'h':
                h.append(f'<h3>{html.escape(b[1])}</h3>')
            elif b[0] == 'ul':
                h.append('<ul>' + ''.join(f'<li>{html.escape(i)}</li>' for i in b[1]) + '</ul>')
            elif b[0] == 'img':
                h.append(_html_img(b[1], b[2]))
            else:
                h.append('<table><tr>' + ''.join(f'<th>{html.escape(c)}</th>' for c in b[1]) + '</tr>'
                         + ''.join('<tr>' + ''.join(f'<td>{_cell(c)}</td>' for c in r) + '</tr>' for r in b[2])
                         + '</table>')
    return ''.join(h) + '</body></html>'


# ---------- PDF ----------
def _latin(text):
    # la police du PDF ne couvre que le jeu cp1252 : emojis retirés, accents gardés
    return text.encode('cp1252', 'ignore').decode('cp1252')


def _pdf_img(name, path, p):
    img = _load_image(path)
    if not img:
        return []
    try:
        w, h = ImageReader(io.BytesIO(img[0])).getSize()
        k = min(400 / w, 300 / h, 1)
        return [Image(io.BytesIO(img[0]), width=w * k, height=h * k), p(name)]
    except Exception:  # noqa: BLE001 : image illisible, ignorée
        return []


def _pdf(data, path, template='complet', ai_summary=''):
    st = getSampleStyleSheet()
    small = st['BodyText'].clone('small', fontSize=8, leading=10)
    wrap = small.clone('wrap', wordWrap='CJK')  # cellules : une valeur sans espace passe à la ligne
    inv = _norm(data)['investigation']
    p = lambda t, s='Normal': Paragraph(escape(_latin(t)), st[s])
    story = [p(f"Rapport d'enquête : {_s(inv.get('name'))}", 'Title')]
    for title, blocks in sections(data, template, ai_summary):
        story.append(p(title, 'Heading2'))
        for b in blocks:
            if b[0] == 'p':
                story.append(p(b[1]))
            elif b[0] == 'h':
                story.append(p(b[1], 'Heading3'))
            elif b[0] == 'ul':
                story += [p('• ' + i) for i in b[1]]
            elif b[0] == 'img':
                story += _pdf_img(b[1], b[2], p)
            else:
                def cell(t):
                    u = escape(_latin(t))
                    h = escape(_latin(t), {'"': '&quot;'})
                    return Paragraph(f'<link href="{h}" color="blue">{u}</link>' if _is_url(t) else u, wrap)
                rows = [[Paragraph(f'<b>{escape(_latin(c))}</b>', wrap) for c in b[1]]] + \
                       [[cell(c) for c in r] for r in b[2]]
                t = Table(rows, colWidths=[(A4[0] - 72) / len(rows[0])] * len(rows[0]), repeatRows=1)
                t.setStyle(TableStyle([('GRID', (0, 0), (-1, -1), 0.4, colors.grey),
                                       ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                                       ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
                story.append(t)
            story.append(Spacer(1, 6))
        if title.endswith('Couverture'):
            story.append(PageBreak())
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
        # colonnes origine / justification ajoutées à la fin : les anciennes colonnes gardent leur position
        w.writerow(['type', 'date', 'catégorie/kind', 'valeur', 'confiance', 'sources', 'détail', 'origine', 'justification'])
        for r in d['results']:
            w.writerow(['résultat', r.get('first_seen'), r.get('kind'), r.get('value'), '', r.get('tools'), r.get('status')])
        for e in d['entities']:
            w.writerow(['entité', e.get('created'), e.get('kind'), e.get('value'), e.get('confidence'),
                        e.get('source'), e.get('note')])
        for k in d['links']:
            a, b = by_id.get(k.get('src'), {}), by_id.get(k.get('dst'), {})
            w.writerow(['relation', k.get('created'), k.get('relation'),
                        f"{a.get('value', k.get('src'))} -> {b.get('value', k.get('dst'))}",
                        k.get('confidence'), k.get('source'), '', k.get('origin'), k.get('reason')])
        for e in d['events']:
            w.writerow(['événement', e.get('ts'), e.get('kind'), e.get('tool'), '', '', e.get('detail')])


def write(data, fmt, path, secrets=(), template='complet', ai_summary=''):
    """Écrit l'export dans path et le renvoie ; ValueError si le format ou le modèle est inconnu."""
    if fmt not in FORMATS:
        raise ValueError(f'format inconnu : {fmt}')
    if template not in TEMPLATES:
        raise ValueError(f'modèle inconnu : {template}')
    secrets = [s for s in secrets if s]
    data = _redact(_norm(data), secrets)
    ai_summary = security.redact(_s(ai_summary), secrets)
    if fmt == 'json':
        # seuls les noms de fichiers des rapports sont gardés (pas de chemins locaux)
        data['reports'] = [dict(r, path=ntpath.basename(_s(r.get('path')))) for r in data['reports']]
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    elif fmt == 'csv':
        _csv(data, path)
    elif fmt == 'html':
        with open(path, 'w', encoding='utf-8') as f:
            f.write(_html(data, template, ai_summary))
    else:
        _pdf(data, path, template, ai_summary)
    return path
