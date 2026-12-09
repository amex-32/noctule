"""Mise en page commune des PDF Noctule : styles, en-tête / pied de page, tableaux, encadrés."""
import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Preformatted, SimpleDocTemplate, Table, TableStyle

# palette de l'appli (theme.py), adaptée au papier : le citron sert de filet, jamais de texte sur blanc
INK = colors.HexColor('#141414')
PANEL = colors.HexColor('#1c1c1c')
LIME = colors.HexColor('#c6ff3d')
MUTED = colors.HexColor('#6b6b6b')
LINE = colors.HexColor('#d9d9d4')
ZEBRA = colors.HexColor('#f5f5f1')
LINK = '#0b6e99'
OK, WARN, BAD, GREY = '#2e9e5b', '#d99a1e', '#c8372d', '#8c8c8c'
BADGE = {'vérifié': OK, 'possible': WARN, 'hypothèse': '#8a6fc9'}
MARGIN = 42
WIDTH = A4[0] - 2 * MARGIN

_base = ParagraphStyle('base', fontName='Helvetica', fontSize=9.5, leading=13.5, textColor=INK, alignment=TA_LEFT)
S = {
    'body': _base,
    'muted': _base.clone('muted', textColor=MUTED, fontSize=8.5, leading=11.5),
    'bullet': _base.clone('bullet', leftIndent=12, bulletIndent=2, spaceAfter=2),
    'h1': _base.clone('h1', fontName='Helvetica-Bold', fontSize=15, leading=19, spaceBefore=14, spaceAfter=8),
    'h2': _base.clone('h2', fontName='Helvetica-Bold', fontSize=11, leading=14, spaceBefore=8, spaceAfter=4,
                      textColor=PANEL, keepWithNext=1),
    'cell': _base.clone('cell', fontSize=8, leading=10.5, wordWrap='CJK'),  # une valeur sans espace passe à la ligne
    'head': _base.clone('head', fontName='Helvetica-Bold', fontSize=8, leading=10.5, textColor=colors.white),
    'code': _base.clone('code', fontName='Courier', fontSize=7.5, leading=9.5),
    'title': _base.clone('title', fontName='Helvetica-Bold', fontSize=20, leading=24, spaceAfter=10),
    'cover_title': _base.clone('ct', fontName='Helvetica-Bold', fontSize=26, leading=31, textColor=colors.white),
    'cover_sub': _base.clone('cs', fontSize=12, leading=16, textColor=LIME),
}
CODE_COLS = 108  # Courier 7,5 pt : 4,5 pt par caractère, tient dans la largeur utile moins le retrait


def latin(text):
    # la police du PDF ne couvre que le jeu cp1252 : emojis retirés, accents gardés
    text = str(text).replace('→', '->').replace('←', '<-')  # flèches hors cp1252 : gardées en ASCII
    return text.encode('cp1252', 'ignore').decode('cp1252')


def para(text, style='body'):
    return Paragraph(escape(latin(text)), S[style])


def bullet(text):
    return Paragraph(escape(latin(text)), S['bullet'], bulletText='•')


def link(url, style='cell'):
    u, h = escape(latin(url)), escape(latin(url), {'"': '&quot;'})
    return Paragraph(f'<link href="{h}" color="{LINK}">{u}</link>', S[style])


def badge(text, color):
    """Pastille colorée (texte blanc sur fond plein) pour un niveau ou un statut."""
    return Paragraph(f'<font backColor="{color}" color="white"><b>&nbsp;{escape(latin(text))}&nbsp;</b></font>',
                     S['cell'])


def heading(text):
    """Titre de section : texte foncé posé sur un filet citron à gauche."""
    t = Table([['', para(text, 'h1')]], colWidths=[4, WIDTH - 4])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (0, 0), LIME), ('LEFTPADDING', (1, 0), (1, 0), 9),
                           ('TOPPADDING', (0, 0), (-1, -1), 0), ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
                           ('VALIGN', (0, 0), (-1, -1), 'MIDDLE')]))
    t.spaceBefore, t.spaceAfter, t.keepWithNext = 16, 8, True  # jamais seul en bas de page
    return t


def _w(text, bold=False):
    # pastille : texte gras + deux espaces insécables autour
    return stringWidth(latin(text), 'Helvetica-Bold' if bold else 'Helvetica', 8) + (6 if text in BADGE else 0)


def widths(head, rows, total=WIDTH):
    """Largeurs en points : chaque colonne tient au moins son mot le plus long (en-tête compris, jamais coupé),
    puis la place restante va aux colonnes au texte le plus long."""
    pad, cap = 13, 150  # marges internes ; un mot plus long (URL) passe à la ligne
    cols = [[str(r[i]) for r in rows[:200] if i < len(r) and not hasattr(r[i], 'wrap')] for i in range(len(head))]
    low = [pad + max([_w(x, True) for x in head[i].split()] + [min(_w(x, True), cap) for v in c for x in v.split()])
           for i, c in enumerate(cols)]
    want = [pad + max([_w(head[i], True)] + [min(_w(v), 3 * cap) for v in c]) for i, c in enumerate(cols)]
    if sum(low) >= total:  # trop de colonnes : on réduit tout à l'échelle
        return [total * k / sum(low) for k in low]
    if sum(want) <= total:  # tout tient sur une ligne : le surplus est réparti à parts égales
        extra = (total - sum(want)) / len(want)
        return [k + extra for k in want]
    extra = [w - lo for w, lo in zip(want, low)]
    return [lo + (total - sum(low)) * e / sum(extra) for lo, e in zip(low, extra)]


def table(head, rows, col_widths=None):
    """Tableau : en-tête sombre, lignes alternées, liens cliquables, niveaux de confiance en pastille."""
    def cell(v):
        v = '' if v is None else v
        if hasattr(v, 'wrap'):  # déjà un élément reportlab
            return v
        v = str(v)
        if v in BADGE:
            return badge(v, BADGE[v])
        return link(v) if v.startswith(('http://', 'https://')) else para(v, 'cell')
    data = [[Paragraph(escape(latin(h)), S['head']) for h in head]] + [[cell(v) for v in r] for r in rows]
    t = Table(data, colWidths=col_widths or widths(head, rows), repeatRows=1)
    style = [('BACKGROUND', (0, 0), (-1, 0), PANEL), ('LINEBELOW', (0, 0), (-1, 0), 1.5, LIME),
             ('LINEBELOW', (0, 1), (-1, -1), 0.4, LINE), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
             ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
             ('LEFTPADDING', (0, 0), (-1, -1), 6), ('RIGHTPADDING', (0, 0), (-1, -1), 6)]
    style += [('BACKGROUND', (0, i), (-1, i), ZEBRA) for i in range(2, len(data), 2)]
    t.setStyle(TableStyle(style))
    t.spaceAfter = 6
    return t


def info_box(pairs):
    """Encadré clé / valeur (métadonnées d'un rapport)."""
    rows = [[Paragraph(f'<b>{escape(latin(k))}</b>', S['cell']), v if hasattr(v, 'wrap') else para(v, 'cell')]
            for k, v in pairs]
    t = Table(rows, colWidths=[110, WIDTH - 110])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), ZEBRA), ('LINEBEFORE', (0, 0), (0, -1), 3, LIME),
                           ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('TOPPADDING', (0, 0), (-1, -1), 4),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('LEFTPADDING', (0, 0), (-1, -1), 8)]))
    t.spaceAfter = 10
    return t


def code_block(lines):
    """Sortie brute d'outil : fond gris clair, police fixe, lignes déjà coupées à CODE_COLS."""
    t = Table([[Preformatted('\n'.join(lines), S['code'])]], colWidths=[WIDTH])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), ZEBRA), ('BOX', (0, 0), (-1, -1), 0.4, LINE),
                           ('LEFTPADDING', (0, 0), (-1, -1), 8), ('TOPPADDING', (0, 0), (-1, -1), 5),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
    return t


def cover(title, subtitle, pairs):
    """Bandeau de couverture sombre + encadré d'informations."""
    band = Table([[para('NOCTULE', 'cover_sub')], [para(title, 'cover_title')], [para(subtitle, 'cover_sub')]],
                 colWidths=[WIDTH])
    band.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), INK), ('LINEBELOW', (0, -1), (-1, -1), 4, LIME),
                              ('LEFTPADDING', (0, 0), (-1, -1), 22), ('TOPPADDING', (0, 0), (0, 0), 26),
                              ('BOTTOMPADDING', (0, -1), (-1, -1), 26), ('TOPPADDING', (0, 1), (0, -1), 8)]))
    band.spaceAfter = 24
    return [band, info_box(pairs)]


class _Canvas(canvas.Canvas):
    """Canevas qui connaît le nombre total de pages (« Page 2 / 7 ») : pages gardées puis dessinées à la fin."""
    label = ''

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._pages = []

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            self._decorate(total)
            super().showPage()
        super().save()

    def _decorate(self, total):
        w, h = A4
        self.saveState()
        self.setFillColor(INK)
        self.rect(0, h - 22, w, 22, stroke=0, fill=1)
        self.setFillColor(LIME)
        self.rect(0, h - 24, w, 2, stroke=0, fill=1)
        self.setFont('Helvetica-Bold', 8)
        self.drawString(MARGIN, h - 14.5, 'NOCTULE')
        self.setFillColor(colors.white)
        self.setFont('Helvetica', 8)
        self.drawRightString(w - MARGIN, h - 14.5, latin(self.label)[:90])
        self.setStrokeColor(LINE)
        self.line(MARGIN, 30, w - MARGIN, 30)
        self.setFillColor(MUTED)
        self.drawString(MARGIN, 19, f'Document confidentiel - généré le {datetime.datetime.now():%d/%m/%Y %H:%M}')
        self.drawRightString(w - MARGIN, 19, f'Page {self._pageNumber} / {total}')
        self.restoreState()


def build(path, story, label, title):
    """Écrit le PDF avec en-tête (marque + label) et pied de page (confidentiel, pagination)."""
    cls = type('NoctuleCanvas', (_Canvas,), {'label': label})
    SimpleDocTemplate(path, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=44, bottomMargin=44,
                      title=latin(title), author='Noctule').build(story, canvasmaker=cls)
