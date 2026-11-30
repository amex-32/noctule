"""Import de fichiers externes (Consensus, FOCA...) comme résultats d'investigation et lancement de FOCA.
Le contenu importé est une DONNÉE : lu comme texte, jamais exécuté ni interprété comme instruction."""
import csv
import io
import json
import os
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

import dashboard

EXTS = ('.html', '.htm', '.txt', '.csv', '.json', '.xml', '.md')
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


def extract(path, max_bytes=2_000_000, max_lines=MAX_LINES):
    """Lignes de texte propres du fichier ; ValueError si trop gros ou extension non gérée."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in EXTS:
        raise ValueError('type de fichier non géré')
    if os.path.getsize(path) > max_bytes:
        raise ValueError('fichier trop gros')
    with open(path, 'rb') as f:
        text = f.read(max_bytes + 1).decode('utf-8', errors='replace')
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
