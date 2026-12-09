"""Rapports : nettoyage de la sortie des outils, liens trouvés, PDF dans noctule\\Reports\\<cible>."""
import datetime
import os
import re
import textwrap

import pdf_style as ps
import security

REPORT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Reports'))
# couleurs (CSI) et liens cliquables (OSC 8) des terminaux
ANSI_RE = re.compile(r'\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)')
MAX_PDF_LINES = 3000
PROGRESS_RE = re.compile(r'^\s*\d{1,3}%\|')  # barres de progression tqdm
URL_RE = re.compile(r'https?://[^\s"\'<>\[\]|]+')
GITSINT_RE = re.compile(r'Username => ([A-Za-z0-9\-]+)')  # GitSint : compte GitHub trouvé
HIT_RE = re.compile(r'^\[\+\]\s+([A-Za-z0-9.\-]+\.[a-z]{2,})\s*$')  # holehe : [+] site.com
NOISE = security.NOISE  # liens d'auto-promotion des outils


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
            url = url.rstrip('.,;:')
            while url.endswith(')') and url.count(')') > url.count('('):  # « (voir https://x.y/a) »
                url = url[:-1].rstrip('.,;:')
            found.append(url)
    keep = {}
    for u in found:  # même lien écrit autrement (casse, www, slash) : le premier est gardé
        keep.setdefault(security.url_key(u), u)
    return [u for u in keep.values() if not security.endpoint_url(u)]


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


def _state(rc):
    """(libellé, couleur) du code de sortie d'un outil."""
    if rc == 0:
        return 'OK', ps.OK
    if rc is None:
        return 'arrêté', ps.WARN
    if rc == 'absent':
        return 'non installé (pas lancé)', ps.GREY
    return f'erreur (code {rc})', ps.BAD


def write_summary(path, target, results, links_by_url):
    """Synthèse d'un lancement « tous les outils » : statut de chaque outil + tous les liens trouvés.
    results : [(outil, code, chemin du rapport ou None, nb de liens)] ; links_by_url : {url: [outils]}"""
    ok = sum(rc == 0 for _, rc, _, _ in results)
    story = ps.cover(f'Synthèse : {target}', 'Lancement de tous les outils', [
        ('Cible', target), ('Date', f'{datetime.datetime.now():%d/%m/%Y %H:%M}'),
        ('Outils', f'{len(results)} lancés, {ok} terminés sans erreur'),
        ('Comptes / profils', str(len(links_by_url)))])
    story.append(ps.heading(f'Outils de la série ({len(results)})'))
    story.append(ps.table(['Outil', 'Statut', 'Liens', 'Rapport'], [
        [name, ps.badge(*_state(rc)), str(n), os.path.basename(report) if report else 'pas de rapport']
        for name, rc, report, n in results], [130, 150, 50, ps.WIDTH - 330]))
    story.append(ps.heading(f'Comptes / profils trouvés ({len(links_by_url)})'))
    if links_by_url:
        story.append(ps.table(['Lien', 'Trouvé par'], [[u, ', '.join(t)] for u, t in links_by_url.items()],
                              [ps.WIDTH * 0.68, ps.WIDTH * 0.32]))
    else:
        story.append(ps.para('Aucun lien trouvé.', 'muted'))
    ps.build(path, story, f'Synthèse - {target}', f'Synthèse - {target}')


def write_pdf(path, name, target, cmd, rc, lines, links=()):
    label, color = _state(rc)
    story = [ps.para(f'Rapport : {name}', 'title'),
        ps.info_box([('Cible', target), ('Date', f'{datetime.datetime.now():%d/%m/%Y %H:%M}'),
                     ('Commande', ' '.join(cmd)), ('Code de sortie', ps.badge(f'{rc} - {label}', color))])]
    if links:
        story.append(ps.heading(f'Comptes / profils trouvés ({len(links)})'))
        story.append(ps.table(['#', 'Lien'], [[str(i), u] for i, u in enumerate(links[:500], 1)],
                              [28, ps.WIDTH - 28]))
    story.append(ps.heading("Sortie complète de l'outil"))
    if len(lines) > MAX_PDF_LINES:
        # très grosse sortie (ex. xurlfind3r) : texte complet à côté, PDF tronqué pour rester rapide
        txt = os.path.splitext(path)[0] + '.txt'
        with open(txt, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
        story.append(ps.para(f'Sortie de {len(lines)} lignes : les {MAX_PDF_LINES} premières '
                             f'ci-dessous, tout est dans {os.path.basename(txt)}', 'muted'))
        lines = lines[:MAX_PDF_LINES]
    wrapped = []
    for line in lines:
        wrapped.extend(textwrap.wrap(ps.latin(line), ps.CODE_COLS, drop_whitespace=False) or [''])
    wrapped = wrapped or ['(aucune sortie)']
    # blocs de 60 lignes : un seul énorme bloc rend la mise en page très lente (et ne peut pas changer de page)
    story += [ps.code_block(wrapped[i:i + 60]) for i in range(0, len(wrapped), 60)]
    ps.build(path, story, f'{name} - {target}', f'{name} - {target}')
