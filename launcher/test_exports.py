import csv
import json
import os
import tempfile

import exports

SECRET = 'S3CR3T-TOKEN-42'
DATA = {
    'format': 'noctule-investigation', 'version': 2,
    'investigation': {'id': 1, 'name': 'Test', 'description': 'desc', 'target': 'jdoe', 'categories': 'pseudo',
                      'scope': 'Autorisé par le client', 'notes': 'Note perso', 'created': '2026-01-01',
                      'updated': '2026-01-02', 'archived': 0},
    'events': [{'ts': '2026-01-01 10:00', 'kind': 'lancement', 'tool': 'Sherlock', 'detail': 'clé ' + SECRET},
               {'ts': '2026-01-01 10:05', 'kind': 'enrichissement', 'tool': 'whois', 'detail': ''}],
    'results': [{'kind': 'url', 'value': 'https://github.com/jdoe', 'tools': 'Sherlock, Maigret',
                 'first_seen': '2026-01-01', 'status': 'nouveau'},
                {'kind': 'url', 'value': 'https://evil.com/<script>alert(1)</script>', 'tools': 'Sherlock',
                 'first_seen': '2026-01-01', 'status': ''}],
    'reports': [{'ts': '2026-01-01', 'tool': 'Sherlock', 'path': 'C:\\Users\\x\\Reports\\a.pdf'}],
    'entities': [{'id': 1, 'kind': 'pseudo', 'value': 'jdoe', 'confidence': 'vérifié', 'source': 'Sherlock',
                  'note': '', 'created': '2026-01-01'},
                 {'id': 2, 'kind': 'email', 'value': 'j@doe.fr', 'confidence': 'possible', 'source': 'holehe',
                  'note': '', 'created': '2026-01-01'},
                 {'id': 3, 'kind': 'nom', 'value': 'John Doe', 'confidence': 'hypothèse', 'source': 'manuel',
                  'note': '', 'created': '2026-01-01'}],
    'links': [{'src': 1, 'dst': 2, 'relation': 'utilise', 'confidence': 'possible', 'source': 'holehe',
               'created': '2026-01-01'}],
}

with tempfile.TemporaryDirectory() as tmp:
    paths = {f: exports.write(DATA, f, os.path.join(tmp, 'x.' + f), secrets=[SECRET]) for f in exports.FORMATS}
    for p in paths.values():
        assert os.path.exists(p)
        assert SECRET.encode() not in open(p, 'rb').read()
    h = open(paths['html'], encoding='utf-8').read()
    assert '<script>' not in h and '&lt;script&gt;' in h
    for t in ('Faits vérifiés', 'Correspondances possibles', 'Hypothèses'):
        assert t in h
    assert 'href="https://github.com/jdoe"' in h and 'github.com (1)' in h
    rows = list(csv.reader(open(paths['csv'], encoding='utf-8-sig', newline='')))
    assert {r[0] for r in rows[1:]} == {'résultat', 'entité', 'relation', 'événement'}
    j = json.load(open(paths['json'], encoding='utf-8'))
    assert j['reports'][0]['path'] == 'a.pdf' and '<secret masqué>' in j['events'][0]['detail']
    assert open(paths['pdf'], 'rb').read(4) == b'%PDF'
    # export version 1 : ni entités ni relations
    v1 = {'version': 1, 'investigation': {'name': 'Vieux'}, 'events': [], 'results': []}
    for f in exports.FORMATS:
        exports.write(v1, f, os.path.join(tmp, 'v1.' + f))
    try:
        exports.write(DATA, 'doc', os.path.join(tmp, 'z'))
        raise SystemExit('ValueError attendue')
    except ValueError:
        pass
print('OK - exports')

# ---------- Phase 15 : rapports professionnels ----------
import struct
import zlib


def _png(path, w=4, h=1):
    def ch(t, b):
        return struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                + ch(b'IDAT', zlib.compress(b'\x00\xff\x00\x00' * 4)) + ch(b'IEND', b''))


def titles(secs):
    return [t.split('. ', 1)[1] for t, _ in secs]


DATA2 = json.loads(json.dumps(DATA))
DATA2['entities'] += [{'id': 4, 'kind': 'pseudo', 'value': ' JDoe ', 'confidence': 'possible', 'source': 'x',
                       'note': '', 'created': '2026-01-01'}]
DATA2['entities'][0]['value'] = 'jdoe'
DATA2['entities'][3]['value'] = ' JDOE '
DATA2['results'] += [{'kind': 'url', 'value': 'https://www.github.com/jdoe/', 'tools': 'Maigret',
                      'first_seen': '2026-01-02', 'status': ''},
                     {'kind': 'url', 'value': 'javascript:alert(1)', 'tools': 'x', 'first_seen': '', 'status': ''}]
DATA2['links'] = [dict(DATA['links'][0], origin='IA', reason='Raison <b>' + SECRET, confidence='hypothèse',
                       history=[{'ts': '2026-01-03', 'action': 'confidence', 'detail': 'possible -> hypothèse'}])]
DATA2['investigation']['notes'] = ''
full = titles(exports.sections(DATA2))
assert full == ['Couverture', "Informations sur l'investigation", 'Résumé exécutif', 'Méthodologie', 'Chronologie',
                'Résultats par catégorie', 'Entités', 'Relations', 'Sources', 'Niveaux de confiance', 'Hypothèses',
                'Doublons détectés', 'Historique des modifications', 'Limites', 'Conclusion'], full
assert titles(exports.sections(DATA2, 'synthese')) == ['Couverture', "Informations sur l'investigation",
                                                       'Résumé exécutif', 'Hypothèses', 'Conclusion']
tech = titles(exports.sections(DATA2, 'technique'))
assert 'Résumé exécutif' not in tech and 'Chronologie' in tech and 'Hypothèses' in tech
assert exports.sections(DATA2, 'synthese')[0][0] == '1. Couverture'
try:
    exports.sections(DATA2, 'inconnu')
    raise SystemExit('ValueError attendue')
except ValueError:
    pass
hs = json.dumps([b for t, b in exports.sections(DATA2) if t.endswith('Hypothèses')], ensure_ascii=False)
assert 'John Doe' in hs and 'Raison' in hs
# doublons : casse, espaces, www., slash final
dups = exports.duplicates(DATA2)
assert {d['type'] for d in dups} == {'résultat', 'entité'} and all(len(d['items']) == 2 for d in dups)
assert exports.duplicates({}) == [] and exports.duplicates(DATA) == []

with tempfile.TemporaryDirectory() as tmp:
    exports.REPORT_DIR = os.path.realpath(tmp)  # captures lues seulement dans Reports (ici : tmp)
    png = os.path.join(tmp, 'cap.png')
    _png(png)
    D3 = dict(DATA2, reports=[{'ts': 'x', 'tool': 'Capture', 'path': png}, {'ts': 'x', 'tool': 'T', 'path': 'absent.png'}])
    ai = 'Synthèse <script>alert(1)</script> clé ' + SECRET + '\n\nDeuxième paragraphe'
    hp = exports.write(D3, 'html', os.path.join(tmp, 'a.html'), secrets=[SECRET], ai_summary=ai)
    h = open(hp, encoding='utf-8').read()
    assert SECRET not in h and '<script>' not in h and '&lt;script&gt;' in h
    assert 'Synthèse IA (hypothèse, à vérifier)' in h and '&lt;b&gt;' in h and '<b>' not in h
    assert '<secret masqué>'.replace('<', '&lt;').replace('>', '&gt;') in h
    assert 'href="javascript:' not in h and 'javascript:alert(1)' in h
    assert 'href="https://github.com/jdoe"' in h and 'Document confidentiel' in h
    assert h.count('<img src="data:image/png;base64,') == 1  # absent.png ignoré
    hb = open(exports.write(DATA2, 'html', os.path.join(tmp, 'b.html')), encoding='utf-8').read()
    assert 'Synthèse IA' not in hb and '<img' not in hb
    for tpl in exports.TEMPLATES:
        for f in exports.FORMATS:
            q = exports.write(D3, f, os.path.join(tmp, f't_{tpl}.{f}'), secrets=[SECRET], template=tpl, ai_summary=ai)
            assert os.path.getsize(q) > 0 and SECRET.encode() not in open(q, 'rb').read()
            if f == 'pdf':
                assert open(q, 'rb').read(4) == b'%PDF'
    # fausse image (extension .png) : rien d'inclus
    fake = os.path.join(tmp, 'fake.png')
    with open(fake, 'w') as f:
        f.write('pas une image')
    assert '<img' not in exports._html(dict(D3, reports=[{'ts': 'x', 'tool': 'T', 'path': fake}]))
    # rétrocompatibilité : colonnes CSV d'origine conservées, origine / justification ajoutées, historique en JSON
    rows = list(csv.reader(open(exports.write(D3, 'csv', os.path.join(tmp, 'n.csv')), encoding='utf-8-sig', newline='')))
    assert rows[0][:7] == ['type', 'date', 'catégorie/kind', 'valeur', 'confiance', 'sources', 'détail']
    rel = [r for r in rows if r[0] == 'relation'][0]
    assert rel[7] == 'IA' and rel[8].startswith('Raison')
    j = json.load(open(exports.write(D3, 'json', os.path.join(tmp, 'n.json'), secrets=[SECRET]), encoding='utf-8'))
    assert j['links'][0]['origin'] == 'IA' and j['links'][0]['history'][0]['action'] == 'confidence'
    assert SECRET not in json.dumps(j)
    # bombe de décompression : en-tête 10000 x 6000 dans un petit fichier, refusée avant décodage
    bomb = os.path.join(tmp, 'bomb.png')
    _png(bomb, 10000, 6000)
    assert exports._load_image(bomb) is None and exports._load_image(png)
    # capture hors de Reports (chemin stocké ou importé, y compris via « .. ») : jamais lue
    with tempfile.TemporaryDirectory() as out:
        ext = os.path.join(out, 'x.png')
        _png(ext)
        sneaky = os.path.join(tmp, '..', os.path.basename(out), 'x.png')
        assert exports._images({'reports': [{'path': ext}, {'path': sneaky}]}) == []
        assert '<img' not in exports._html(dict(D3, reports=[{'ts': 'x', 'tool': 'T', 'path': ext}]))
# valeur de 300 caractères sans espace : le PDF ne plante pas (colonnes bornées, cellules à la ligne)
with tempfile.TemporaryDirectory() as tmp:
    big = 'http://x.y/' + 'a' * 300
    DL = json.loads(json.dumps(DATA2))
    DL['entities'][0]['value'], DL['entities'][0]['source'] = big, big
    DL['links'][0]['reason'], DL['links'][0]['source'] = big, big
    for tpl in ('complet', 'technique'):
        assert open(exports.write(DL, 'pdf', os.path.join(tmp, f'l_{tpl}.pdf'), template=tpl), 'rb').read(4) == b'%PDF'
print('OK - exports phase 15')

# largeurs PDF : aucun mot d'en-tête ni pastille coupé, total = largeur utile ; flèche gardée en ASCII
import pdf_style as ps
head = ['Relation', 'Origine', 'Source', 'Date', 'Confiance', 'Justification']
rows = [['x ' * 80, '', 'IA', '2026-12-05 14:22', 'hypothèse', 'raison ' * 30]]
w = ps.widths(head, rows)
assert abs(sum(w) - ps.WIDTH) < 0.01
assert all(w[i] >= ps._w(x, True) + 12 for i, h in enumerate(head) for x in h.split())
assert w[4] >= ps._w('hypothèse', True) + 12
assert ps.latin('a → b') == 'a -> b'
print('pdf widths ok')
