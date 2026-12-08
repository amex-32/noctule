"""Import de fichiers externes (Consensus, FOCA...) comme résultats d'investigation et lancement de FOCA.
Le contenu importé est une DONNÉE : lu comme texte, jamais exécuté ni interprété comme instruction."""
import csv
import io
import json
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

import dashboard
from i18n import tr

DOC_EXTS = ('.pdf', '.docx', '.xlsx', '.pptx')  # convertis en texte par MarkItDown (outil externe facultatif)
EXTS = ('.html', '.htm', '.txt', '.csv', '.json', '.xml', '.md') + DOC_EXTS
MAX_DOC_BYTES = 20_000_000
MARKITDOWN_INSTALL = 'uv tool install "markitdown[pdf,docx,pptx,xlsx]"'
MAX_LINES = 2000
FOCA_RELEASES = 'https://github.com/ElevenPaths/FOCA/releases'


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.skip += 1
        self.out.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style') and self.skip:
            self.skip -= 1
        self.out.append('\n')

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def _flatten(o):
    if isinstance(o, dict):
        for v in o.values():
            yield from _flatten(v)
    elif isinstance(o, (list, tuple)):
        for v in o:
            yield from _flatten(v)
    elif o is not None:
        yield str(o)


def find_markitdown():
    """Chemin de la commande markitdown (PATH, puis ~/.local/bin d'uv) ; '' si absente."""
    found = shutil.which('markitdown')
    if found:
        return found
    for name in ('markitdown.exe', 'markitdown'):
        p = os.path.join(os.path.expanduser('~'), '.local', 'bin', name)
        if os.path.isfile(p):
            return p
    return ''


def _markitdown(path, run=subprocess.run):
    """Texte d'un PDF / Word / Excel / PowerPoint via MarkItDown. Le document n'est jamais exécuté."""
    exe = find_markitdown()
    if not exe:
        raise ValueError(tr('PDF, Word, Excel et PowerPoint demandent MarkItDown : {cmd}', cmd=MARKITDOWN_INSTALL))
    try:
        p = run([exe, path], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180,
                creationflags=0x08000000 if os.name == 'nt' else 0)  # sans fenêtre de console
    except subprocess.TimeoutExpired:
        raise ValueError(tr('Conversion trop longue (plus de 3 min).'))
    if p.returncode:
        raise ValueError(tr('Conversion impossible : {e}', e=(p.stderr or '').strip()[-300:]))
    return p.stdout


def extract(path, max_bytes=2_000_000, max_lines=MAX_LINES, run=subprocess.run):
    """Lignes de texte propres du fichier ; ValueError si trop gros, illisible ou extension non gérée."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in EXTS:
        raise ValueError(tr('Type de fichier non géré ({ext}).', ext=ext or '?'))
    limit = MAX_DOC_BYTES if ext in DOC_EXTS else max_bytes
    if os.path.getsize(path) > limit:
        raise ValueError(tr('Fichier trop gros (plus de {n} Mo).', n=limit // 1_000_000))
    try:
        return _extract(path, ext, limit, max_lines, run)
    except (csv.Error, RecursionError) as e:  # champ CSV géant, JSON trop imbriqué : erreur claire, pas de plantage
        raise ValueError(tr('Fichier illisible : {e}', e=type(e).__name__)) from e


def _extract(path, ext, limit, max_lines, run):
    if ext in DOC_EXTS:
        text = _markitdown(path, run)
        raw = [re.sub(r'^[#>*\-|\s]+|[|\s]+$', '', l) for l in text.splitlines()]  # titres, listes, tableaux
        lines = (dashboard.clean(s, 500) for s in raw)
        return list(dict.fromkeys(l for l in lines if l))[:max_lines]
    with open(path, 'rb') as f:
        data = f.read(limit + 1)
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError:  # fichier Windows ANSI : accents gardés
        text = data.decode('cp1252', errors='replace')
    if ext in ('.html', '.htm'):
        p = _Text()
        p.feed(text)
        raw = ''.join(p.out).splitlines()
    elif ext == '.csv':
        raw = [c for row in csv.reader(io.StringIO(text)) for c in row]
    elif ext == '.json':
        try:
            raw = list(_flatten(json.loads(text)))
        except ValueError:
            raw = text.splitlines()
    elif ext == '.xml':
        try:
            raw = [t for el in ET.fromstring(text).iter() for t in [*el.attrib.values(), el.text or '']]
        except ET.ParseError:
            raw = text.splitlines()
    else:
        raw = text.splitlines()
    lines = (dashboard.clean(s, 500) for s in raw)
    return list(dict.fromkeys(l for l in lines if l))[:max_lines]


def find_foca(tools_dir, configured=''):
    """Chemin de FOCA.exe : réglage [foca] path, sinon Tools/FOCA/** (3 niveaux) ; '' si absent."""
    if configured and configured.lower().endswith('.exe') and os.path.isfile(configured):  # jamais un script
        return configured
    base = os.path.join(tools_dir, 'FOCA')
    for root, dirs, files in os.walk(base):
        if root[len(base):].count(os.sep) >= 3:
            dirs[:] = []
        for f in files:
            if f.lower() == 'foca.exe':
                return os.path.join(root, f)
    return ''
