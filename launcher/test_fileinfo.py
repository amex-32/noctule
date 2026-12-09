"""fileinfo : métadonnées d'images (EXIF, GPS, prompt IA), PDF, Office et OpenDocument, hors ligne."""
import hashlib
import os
import tempfile
import zipfile

from PIL import Image, PngImagePlugin

import fileinfo

FIELDS = {'kind', 'value', 'relation', 'confidence', 'source', 'detail'}
tmp = tempfile.mkdtemp()


def p(name):
    return os.path.join(tmp, name)


def vals(found):
    return {(f['kind'], f['value']) for f in found}


# JPEG avec EXIF : appareil, auteur, date, GPS (48°51'30" N, 2°17'40" E = Tour Eiffel)
img = Image.new('RGB', (40, 30), 'white')
ex = Image.Exif()
ex[0x010F], ex[0x0110], ex[0x013B] = 'Canon', 'EOS 80D', 'Jean Dupont'
ex.get_ifd(0x8769)[0x9003] = '2026:05:01 10:20:30'
gps = ex.get_ifd(0x8825)
gps[1], gps[2], gps[3], gps[4], gps[6] = 'N', (48.0, 51.0, 30.0), 'E', (2.0, 17.0, 40.0), 35.0
img.save(p('photo.jpg'), exif=ex)
r = fileinfo.analyse(p('photo.jpg'))
assert all(set(f) == FIELDS for f in r)
assert r[0]['kind'] == 'empreinte' and r[0]['value'] == hashlib.sha256(open(p('photo.jpg'), 'rb').read()).hexdigest()
v = vals(r)
assert {('format', 'JPEG 40x30'), ('appareil', 'Canon'), ('appareil', 'EOS 80D'), ('nom', 'Jean Dupont'),
        ('date', '2026:05:01 10:20:30'), ('coordonnées', '48.858333,2.294444')} <= v, v
assert fileinfo.coords(r) == (48.858333, 2.294444)
gps_f = next(f for f in r if f['kind'] == 'coordonnées')
assert gps_f['confidence'] == 'possible' and 'altitude 35 m' in gps_f['detail']
# sud / ouest : coordonnées négatives
assert fileinfo._dms((33.0, 52.0, 0.0), 'S') == -33.866667 and fileinfo._dms(None, 'N') is None

# PNG sans EXIF mais avec le prompt d'un générateur d'images
meta = PngImagePlugin.PngInfo()
meta.add_text('parameters', 'a cat on the moon, Steps: 20, Sampler: Euler')
Image.new('RGB', (8, 8)).save(p('ia.png'), pnginfo=meta)
r = fileinfo.analyse(p('ia.png'))
ia = [f for f in r if f['kind'] == 'alerte']
assert len(ia) == 1 and 'cat on the moon' in ia[0]['detail'] and fileinfo.coords(r) is None, r
Image.new('RGB', (8, 8)).save(p('vide.png'))
assert [f['kind'] for f in fileinfo.analyse(p('vide.png'))] == ['empreinte', 'format']

# PDF (reportlab) : auteur, créateur, titre, dates
from reportlab.pdfgen import canvas
c = canvas.Canvas(p('doc.pdf'))
c.setAuthor('Marie Curie (labo)')
c.setTitle('Rapport secret')
c.drawString(10, 10, 'x')
c.save()
import sys
for raw in (False, True):  # avec pypdf (s'il est installé), puis lecture directe
    saved = sys.modules.get('pypdf')
    if raw:
        sys.modules['pypdf'] = None  # import pypdf -> ImportError
    try:
        r = fileinfo.analyse(p('doc.pdf'))
    finally:
        if raw:
            sys.modules.pop('pypdf')
            if saved is not None:
                sys.modules['pypdf'] = saved
    v = vals(r)
    assert ('nom', 'Marie Curie (labo)') in v and ('texte', 'Rapport secret') in v, (raw, v)
    assert any(f['kind'] == 'date' and f['value'][:2] == '20' for f in r), r
assert fileinfo._pdf_date("D:20240102030405+01'00'") == '2024-01-02 03:04'

# Office (docx) et OpenDocument (odt) : propriétés du document
with zipfile.ZipFile(p('note.docx'), 'w') as z:
    z.writestr('docProps/core.xml', '<?xml version="1.0"?><cp:coreProperties '
               'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
               'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/">'
               '<dc:creator>Paul Martin</dc:creator><cp:lastModifiedBy>Anne B</cp:lastModifiedBy>'
               '<dcterms:created>2025-03-04T05:06:07Z</dcterms:created></cp:coreProperties>')
    z.writestr('docProps/app.xml', '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
               '<Application>Microsoft Office Word</Application><Company>ACME SA</Company></Properties>')
v = vals(fileinfo.analyse(p('note.docx')))
assert {('nom', 'Paul Martin'), ('nom', 'Anne B'), ('date', '2025-03-04 05:06'), ('logiciel', 'Microsoft Office Word'),
        ('organisation', 'ACME SA'), ('format', 'Office (OOXML)')} <= v, v
with zipfile.ZipFile(p('note.odt'), 'w') as z:
    z.writestr('meta.xml', '<office:document-meta xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
               'xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0"><office:meta>'
               '<meta:initial-creator>Luc</meta:initial-creator><meta:generator>LibreOffice/24.2</meta:generator>'
               '</office:meta></office:document-meta>')
assert {('nom', 'Luc'), ('logiciel', 'LibreOffice/24.2'), ('format', 'OpenDocument')} <= vals(fileinfo.analyse(p('note.odt')))


# erreurs claires
def err(path):
    try:
        fileinfo.analyse(path)
    except ValueError as e:
        return str(e)
    raise AssertionError('ValueError attendue')


open(p('faux.jpg'), 'wb').write(b'pas une image')
open(p('faux.docx'), 'wb').write(b'pas un zip')
open(p('a.exe'), 'wb').write(b'MZ')
assert 'illisible' in err(p('faux.jpg')) and 'illisible' in err(p('faux.docx'))
assert 'non pris en charge' in err(p('a.exe')) and 'introuvable' in err(p('absent.pdf'))
print('OK - fileinfo (images, GPS, IA, PDF, Office, OpenDocument, erreurs)')


# --- relecture : chaînes PDF UTF-16 (octal, brut, hexadécimal), fichiers corrompus sans plantage ---
import sys as _sys  # noqa: E402
_saved = _sys.modules.get('pypdf')
_sys.modules['pypdf'] = None  # force la lecture directe
try:
    p16 = os.path.join(tmp, 'utf16.pdf')
    with open(p16, 'wb') as f:
        f.write(b'%PDF-1.4\n' + rb'1 0 obj << /Author (\376\377\000J\000e\000a\000n) /Title <FEFF00C9007400E9>'
                rb' /Producer (Ren\351 \(v2\)) >> endobj' + b'\n%%EOF')  # échappements octaux PDF, tels quels
    vals = {x['relation']: x['value'] for x in fileinfo.analyse(p16)}
    assert 'Jean' in vals.values() and 'Été' in vals.values() and 'René (v2)' in vals.values(), vals
finally:
    if _saved is None:
        del _sys.modules['pypdf']
    else:
        _sys.modules['pypdf'] = _saved
import zipfile as _zf  # noqa: E402
bad_docx = os.path.join(tmp, 'abime.docx')
with _zf.ZipFile(bad_docx, 'w', _zf.ZIP_DEFLATED) as z:
    z.writestr('docProps/core.xml', '<x>' + 'a' * 5000 + '</x>')
raw = bytearray(open(bad_docx, 'rb').read())
i = raw.find(b'docProps/core.xml') + len('docProps/core.xml') + 10
raw[i:i + 40] = b'\xff' * 40  # données compressées abîmées : zlib.error attendu, transformé en ValueError
open(bad_docx, 'wb').write(bytes(raw))
try:
    fileinfo.analyse(bad_docx)
    raise AssertionError('docx abîmé accepté')
except ValueError as e:
    assert 'illisible' in str(e) or 'Fichier' in str(e), e
print('OK - PDF encodés et fichiers abîmés')
