import csv
import json
import os
import tempfile

import exports

SECRET = 'S3CR3T-TOKEN-42'
DATA = {
    'format': 'sonar-investigation', 'version': 2,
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
