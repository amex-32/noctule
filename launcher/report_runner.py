"""Rapports : nettoyage de la sortie des outils, liens trouvés, PDF dans App\\Reports\\<cible>."""
import datetime
import os
import re
import textwrap
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, Preformatted, SimpleDocTemplate, Spacer

import security

REPORT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Reports'))
# couleurs (CSI) et liens cliquables (OSC 8) des terminaux
ANSI_RE = re.compile(r'\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)')
MAX_PDF_LINES = 3000
PROGRESS_RE = re.compile(r'^\s*\d{1,3}%\|')  # barres de progression tqdm
URL_RE = re.compile(r'https?://[^\s"\'<>()\[\]|]+')
GITSINT_RE = re.compile(r'Username => ([A-Za-z0-9\-]+)')  # GitSint : compte GitHub trouvé
HIT_RE = re.compile(r'^\[\+\]\s+([A-Za-z0-9.\-]+\.[a-z]{2,})\s*$')  # holehe : [+] site.com
# liens d'auto-promotion des outils (bannières), pas des résultats
NOISE = ('github.com/megadose', 'github.com/soxoj', 'github.com/p1ngul1n0', 'github.com/kaifcodec',
         'github.com/N0rz3', 'github.com/khast3x', 'khast3x.club', 'osintsearch.org', 'nmap.org',
         'user-scanner.app', 'rapidproxy.io', 'github.com/sherlock-project', 'joshschiavone.com',
         'github.com/josh0xA', 'github.com/sundowndev', 'buymeacoffee.com/megadose', 'npcap.org',
         'dashboard.ngrok.com', 'github.com/0x0be', 'github.com/MikeMeliz', 'github.com/k4m4', 'proxy-seller.com')


def clean_line(line):
    """Retire couleurs et fin de ligne ; None pour les lignes de barre de progression."""
    line = ANSI_RE.sub('', line).rstrip('\r\n')
    return None if PROGRESS_RE.match(line) else line


def extract_links(lines):
    """Liens de profils / comptes trouvés dans la sortie, sans doublons ni bannières."""
    found = []
    for line in lines:
        hit = HIT_RE.match(line.strip())
        if hit:
            found.append('https://' + hit.group(1))
        gh = GITSINT_RE.search(line)
        if gh:
            found.append('https://github.com/' + gh.group(1))
        for url in URL_RE.findall(line):
            found.append(url.rstrip('.,;:'))
    return [u for u in dict.fromkeys(found) if not any(n in u for n in NOISE) and not security.endpoint_url(u)]


def safe(text):
    return re.sub(r'[^A-Za-z0-9._-]+', '_', text)[:60]


def target_dir(target):
    """Dossier de la cible (un par email, pseudo, numéro...). Ne crée rien."""
    return os.path.join(REPORT_DIR, security.safe_dirname(target))  # « .. » ne sort pas de Reports


def report_path(name, target, ext='.pdf'):
    folder = target_dir(target)
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    return os.path.join(folder, f'{stamp}_{safe(name)}{ext}')


def _latin(text):
    # la police du PDF ne couvre que le jeu cp1252 : emojis retirés, accents gardés
    return text.encode('cp1252', 'ignore').decode('cp1252')


def write_summary(path, target, results, links_by_url):
    """Synthèse d'un lancement « tous les outils » : statut de chaque outil + tous les liens trouvés.
    results : [(outil, code, chemin du rapport ou None, nb de liens)] ; links_by_url : {url: [outils]}"""
    styles = getSampleStyleSheet()
    story = [
        Paragraph(escape(f'Synthèse OSINT : {target}'), styles['Title']),
        Paragraph(f"Date : {datetime.datetime.now():%d/%m/%Y %H:%M}", styles['Normal']),
        Spacer(1, 10),
        Paragraph(f'Outils lancés ({len(results)})', styles['Heading2']),
    ]
    for name, rc, report, n_links in results:
        state = 'OK' if rc == 0 else ('arrêté' if rc is None else f'erreur (code {rc})')
        file = os.path.basename(report) if report else 'pas de rapport'
        story.append(Paragraph(escape(_latin(f'{name} : {state} - {n_links} lien(s) - {file}')), styles['Normal']))
    story += [Spacer(1, 10), Paragraph(f'Comptes / profils trouvés ({len(links_by_url)})', styles['Heading2'])]
    if not links_by_url:
        story.append(Paragraph('Aucun lien trouvé.', styles['Normal']))
    for url, tools in links_by_url.items():
        u = escape(_latin(url))
        story.append(Paragraph(f'<link href="{u}" color="blue">{u}</link> '
                               f'<font color="grey">({escape(", ".join(tools))})</font>', styles['Normal']))
    SimpleDocTemplate(path, pagesize=A4, leftMargin=36, rightMargin=36,
                      topMargin=36, bottomMargin=36, title=f'Synthèse - {target}').build(story)


def write_pdf(path, name, target, cmd, rc, lines, links=()):
    styles = getSampleStyleSheet()
    story = [
        Paragraph(escape(f'Rapport OSINT : {name}'), styles['Title']),
        Paragraph(escape(f'Cible : {target}'), styles['Normal']),
        Paragraph(f"Date : {datetime.datetime.now():%d/%m/%Y %H:%M}", styles['Normal']),
        Paragraph(escape('Commande : ' + ' '.join(cmd)), styles['Normal']),
        Paragraph(escape(f'Code de sortie : {rc}'), styles['Normal']),
        Spacer(1, 12),
    ]
    if links:
        story.append(Paragraph(f'Comptes / profils trouvés ({len(links)})', styles['Heading2']))
        for url in links[:500]:
            u = escape(_latin(url))
            story.append(Paragraph(f'<link href="{u}" color="blue">{u}</link>', styles['Normal']))
        story.append(Spacer(1, 12))
        story.append(Paragraph('Sortie complète de l\'outil', styles['Heading2']))
    if len(lines) > MAX_PDF_LINES:
        # très grosse sortie (ex. xurlfind3r) : texte complet à côté, PDF tronqué pour rester rapide
        txt = os.path.splitext(path)[0] + '.txt'
        with open(txt, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
        story.append(Paragraph(escape(f'Sortie de {len(lines)} lignes : les {MAX_PDF_LINES} premières '
                                      f'ci-dessous, tout est dans {os.path.basename(txt)}'), styles['Normal']))
        lines = lines[:MAX_PDF_LINES]
    wrapped = []
    for line in lines:
        wrapped.extend(textwrap.wrap(_latin(line), 110) or [''])
    wrapped = wrapped or ['(aucune sortie)']
    # blocs de 60 lignes : un seul énorme bloc rend la mise en page très lente
    for i in range(0, len(wrapped), 60):
        story.append(Preformatted('\n'.join(wrapped[i:i + 60]), styles['Code']))
    SimpleDocTemplate(path, pagesize=A4, leftMargin=36, rightMargin=36,
                      topMargin=36, bottomMargin=36, title=f'{name} - {target}').build(story)
