"""Métadonnées d'un fichier local (image, PDF, Office, OpenDocument). Hors ligne : rien n'est envoyé.
Pillow (installé avec reportlab) pour les images ; pypdf s'il est présent, sinon lecture directe du PDF."""
import hashlib
import os
import re
import xml.etree.ElementTree as ET
import zipfile

from enrich import _clean, _f

MAX_READ = 5_000_000  # lecture directe d'un PDF : 5 Mo du début + 5 Mo de la fin (l'Info est en général à un bout)
S_IMG, S_PDF, S_DOC = 'EXIF / image', 'PDF', 'propriétés du document'


def _hash(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for block in iter(lambda: fh.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def _dms(v, ref):
    """Coordonnée GPS EXIF (degrés, minutes, secondes) -> degrés décimaux."""
    try:
        d, m, s = (float(x) for x in v)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    x = d + m / 60 + s / 3600
    return round(-x if str(ref).upper() in ('S', 'W') else x, 6)


# --- Images ---
_BASE = {0x010F: ('appareil', 'marque de l\'appareil'), 0x0110: ('appareil', 'modèle de l\'appareil'),
         0x0131: ('logiciel', 'logiciel'), 0x013B: ('nom', 'auteur déclaré'), 0x8298: ('nom', 'copyright'),
         0x0132: ('date', 'modifié le (EXIF)')}
_EXIF = {0x9003: ('date', 'pris le (EXIF)'), 0xA434: ('appareil', 'objectif'),
         0xA431: ('appareil', 'numéro de série du boîtier'), 0xA430: ('nom', 'propriétaire de l\'appareil')}
_AI_KEYS = ('parameters', 'prompt', 'workflow')  # AUTOMATIC1111 / ComfyUI écrivent le prompt dans le PNG


def image(path):
    from PIL import Image
    out = []
    with Image.open(path) as img:  # n'ouvre que l'en-tête : les pixels ne sont pas décodés
        out.append(_f('format', f'{img.format} {img.width}x{img.height}', 'format de l\'image', 'vérifié', S_IMG))
        exif = img.getexif()
        tags = [(t, exif.get(t), *_BASE[t]) for t in _BASE]
        sub = exif.get_ifd(0x8769)
        tags += [(t, sub.get(t), *_EXIF[t]) for t in _EXIF]
        for _, v, kind, rel in tags:
            v = _clean(v.decode('utf-8', 'replace') if isinstance(v, bytes) else v, 150)
            if v:
                out.append(_f(kind, v, rel, 'possible', S_IMG))
        gps = exif.get_ifd(0x8825)
        lat, lon = _dms(gps.get(2), gps.get(1)), _dms(gps.get(4), gps.get(3))
        if lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180 and (lat, lon) != (0, 0):
            out.append(_f('coordonnées', f'{lat},{lon}', 'photo prise à (GPS EXIF)', 'possible', S_IMG,
                          f'altitude {float(gps[6]):.0f} m' if gps.get(6) is not None else ''))
        info = {str(k).lower(): v for k, v in (img.info or {}).items() if isinstance(v, (str, bytes))}
        ai = next((k for k in _AI_KEYS if k in info), None)
        if ai:
            v = info[ai]
            out.append(_f('alerte', 'image générée par IA', 'métadonnées de génération', 'possible', S_IMG,
                          f'{ai} : {_clean(v.decode("utf-8", "replace") if isinstance(v, bytes) else v, 200)}'))
        for k in ('software', 'comment', 'description', 'author'):
            v = info.get(k)
            if v and k not in _AI_KEYS:
                v = _clean(v.decode('utf-8', 'replace') if isinstance(v, bytes) else v, 150)
                out.append(_f('nom' if k == 'author' else 'logiciel' if k == 'software' else 'texte', v,
                              f'{k} (métadonnée)', 'possible', S_IMG))
    return out


# --- PDF ---
_PDF_KEYS = {'Author': ('nom', 'auteur déclaré'), 'Creator': ('logiciel', 'créé avec'),
             'Producer': ('logiciel', 'produit par'), 'Title': ('texte', 'titre'),
             'CreationDate': ('date', 'créé le'), 'ModDate': ('date', 'modifié le')}


def _pdf_date(v):
    m = re.match(r'D?:?(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?', str(v))
    if not m:
        return str(v)
    y, mo, d, h, mi = (g or '' for g in m.groups())
    return f'{y}-{mo or "01"}-{d or "01"}' + (f' {h}:{mi or "00"}' if h else '')


_ESC = {b'n': b'\n', b'r': b'\r', b't': b'\t', b'b': b'\b', b'f': b'\f'}


def _pdf_unescape(v):
    """Échappements d'une chaîne littérale PDF : \\n, \\( , \\ddd (octal) ; barre oblique + fin de ligne ignorées."""
    def one(m):
        e = m.group(1)
        if e[:1].isdigit():
            return bytes([int(e, 8) & 0xFF])
        if e in (b'\r\n', b'\r', b'\n'):
            return b''
        return _ESC.get(e, e)  # \( \) \\ et caractère inconnu : le caractère lui-même
    return re.sub(rb'\\([0-7]{1,3}|\r\n|.)', one, v, flags=re.S)


def _pdf_text(raw):
    """Octets d'une chaîne PDF -> texte : UTF-16 si BOM, sinon latin-1 (proche de PDFDocEncoding)."""
    if raw[:2] == b'\xfe\xff':
        return raw[2:].decode('utf-16-be', 'replace')
    return raw.decode('latin-1')


def _pdf_raw(path):
    """Sans pypdf : dictionnaire Info non compressé, cas le plus courant (chaînes littérales ou hexadécimales)."""
    with open(path, 'rb') as fh:
        data = fh.read(MAX_READ)
        if len(data) == MAX_READ:  # shortcut: gros PDF, on ne lit que début + fin (l'Info est souvent en fin)
            fh.seek(max(MAX_READ, os.path.getsize(path) - MAX_READ))
            data += fh.read(MAX_READ)
    meta = {}
    keys = rb'/(Author|Creator|Producer|Title|CreationDate|ModDate)\s*'
    for k, v in re.findall(keys + rb'\(((?:\\.|[^\\)]){0,300})\)', data, re.S):
        meta.setdefault(k.decode(), _pdf_text(_pdf_unescape(v)))
    for k, v in re.findall(keys + rb'<([0-9A-Fa-f\s]{0,1200})>', data):
        h = re.sub(rb'\s', b'', v)
        meta.setdefault(k.decode(), _pdf_text(bytes.fromhex((h + b'0' * (len(h) % 2)).decode())))
    return meta


def pdf(path):
    try:
        import pypdf
        with open(path, 'rb') as fh:  # fichier ouvert : pypdf ne recopie pas tout le PDF en mémoire
            r = pypdf.PdfReader(fh)
            meta = {k.lstrip('/'): str(v) for k, v in (r.metadata or {}).items()}
            pages = len(r.pages)
    except ImportError:
        meta, pages = _pdf_raw(path), None
    except Exception:  # PDF abîmé ou chiffré : lecture directe
        meta, pages = _pdf_raw(path), None
    out = [_f('format', f'PDF, {pages} page(s)' if pages else 'PDF', 'format du fichier', 'vérifié', S_PDF)]
    for k, (kind, rel) in _PDF_KEYS.items():
        v = _clean(meta.get(k), 200)
        if v:
            out.append(_f(kind, _pdf_date(v) if kind == 'date' else v, rel, 'possible', S_PDF))
    return out


# --- Office (docx, xlsx, pptx) et OpenDocument (odt, ods, odp) ---
_OOXML = {'creator': ('nom', 'auteur'), 'lastModifiedBy': ('nom', 'dernière modification par'),
          'created': ('date', 'créé le'), 'modified': ('date', 'modifié le'), 'title': ('texte', 'titre'),
          'Application': ('logiciel', 'créé avec'), 'AppVersion': ('logiciel', 'version du logiciel'),
          'Company': ('organisation', 'société déclarée'), 'Manager': ('nom', 'responsable déclaré'),
          'Template': ('texte', 'modèle')}
_ODF = {'initial-creator': ('nom', 'auteur'), 'creator': ('nom', 'dernière modification par'),
        'creation-date': ('date', 'créé le'), 'date': ('date', 'modifié le'), 'title': ('texte', 'titre'),
        'generator': ('logiciel', 'créé avec')}


def _xml_fields(zf, name, wanted):
    try:
        with zf.open(name) as fh:
            root = ET.fromstring(fh.read(1_000_000))  # borné : pas de bombe zip
    except (KeyError, ET.ParseError):
        return []
    return [(el.tag.split('}')[-1], (el.text or '').strip()) for el in root.iter()
            if el.tag.split('}')[-1] in wanted and (el.text or '').strip()]


def office(path):
    out, seen = [], set()
    with zipfile.ZipFile(path) as zf:
        names = set(zf.namelist())
        if 'meta.xml' in names:
            fields, table, fmt = _xml_fields(zf, 'meta.xml', _ODF), _ODF, 'OpenDocument'
        else:
            fields = _xml_fields(zf, 'docProps/core.xml', _OOXML) + _xml_fields(zf, 'docProps/app.xml', _OOXML)
            table, fmt = _OOXML, 'Office (OOXML)'
    out.append(_f('format', fmt, 'format du fichier', 'vérifié', S_DOC))
    for tag, v in fields:
        kind, rel = table[tag]
        v = _clean(v[:16].replace('T', ' ') if kind == 'date' else v, 200)
        if v and (tag, v) not in seen:
            seen.add((tag, v))
            out.append(_f(kind, v, rel, 'possible', S_DOC))
    return out


IMAGE_EXT = ('.jpg', '.jpeg', '.png', '.tif', '.tiff', '.webp', '.gif', '.bmp')
OFFICE_EXT = ('.docx', '.xlsx', '.pptx', '.docm', '.xlsm', '.pptm', '.odt', '.ods', '.odp')


def analyse(path):
    """Findings {kind, value, relation, confidence, source, detail} du fichier. Lève OSError / ValueError."""
    if not os.path.isfile(path):
        raise ValueError('Fichier introuvable')
    ext = os.path.splitext(path)[1].lower()
    out = [_f('empreinte', _hash(path), 'SHA-256 du fichier', 'vérifié', 'fichier', f'{os.path.getsize(path)} octets')]
    try:
        if ext in IMAGE_EXT:
            out += image(path)
        elif ext == '.pdf':
            out += pdf(path)
        elif ext in OFFICE_EXT:
            out += office(path)
        else:
            raise ValueError('Format non pris en charge (images, PDF, Office, OpenDocument)')
    except ValueError:
        raise
    except Exception as e:  # zip, zlib, chiffrement, bombe de décompression PIL, EXIF tronqué... : jamais de plantage
        raise ValueError(f'Fichier illisible ({type(e).__name__})') from None
    return out


def coords(findings):
    """(lat, lon) de la première position GPS trouvée, sinon None."""
    for f in findings:
        if f['kind'] == 'coordonnées':
            lat, lon = f['value'].split(',')
            return float(lat), float(lon)
    return None
