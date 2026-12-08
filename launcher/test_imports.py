"""Tests de imports.extract et find_foca : fichiers temporaires, aucun réseau."""
import os
import tempfile

import imports

d = tempfile.mkdtemp()


def w(name, data):
    p = os.path.join(d, name)
    open(p, 'wb').write(data if isinstance(data, bytes) else data.encode())
    return p


# HTML : script/style retirés, texte gardé
l = imports.extract(w('a.html', '<html><style>x{}</style><script>alert(1)</script><p>Bonjour</p><b>a@b.fr</b></html>'))
assert l == ['Bonjour', 'a@b.fr'], l
# CSV, JSON, XML
assert imports.extract(w('a.csv', 'x,y\n1,2\n')) == ['x', 'y', '1', '2']
assert imports.extract(w('a.json', '{"a": [1, {"b": "z"}], "c": null}')) == ['1', 'z']
assert imports.extract(w('a.xml', '<r k="v"><i>t</i></r>')) == ['v', 't']
# limite de taille, extension refusée
for bad in (lambda: imports.extract(w('big.txt', 'x' * 50), max_bytes=10), lambda: imports.extract(w('a.exe', 'x'))):
    try:
        bad()
        raise AssertionError('refus attendu')
    except ValueError:
        pass
# contrôles retirés, doublons et lignes vides supprimés, plafond de lignes
l = imports.extract(w('c.txt', 'a\x00b\x1b[31m‮\n\n\na\x00b\x1b[31m‮\nz\n'))
assert l == ['a b [31m', 'z'] and not any(ord(c) < 32 for s in l for c in s), l
assert len(imports.extract(w('n.txt', '\n'.join(str(i) for i in range(3000))))) == imports.MAX_LINES
# UTF-8 invalide : lu comme fichier Windows ANSI (cp1252), accents gardés ; BOM retiré
assert imports.extract(w('e.txt', b'ok\xff')) == ['ok\xff']
assert imports.extract(w('f.txt', 'é'.encode('cp1252'))) == ['é']
assert imports.extract(w('g.txt', '﻿bonjour'.encode('utf-8'))) == ['bonjour']
# erreurs de lecture claires (ValueError), jamais csv.Error / RecursionError
for name, data in (('big.csv', 'x' * 200_000), ('deep.json', '[' * 100_000 + ']' * 100_000)):
    try:
        imports.extract(w(name, data))
    except ValueError:
        pass
# PDF / Word / Excel : MarkItDown (faux), puis absent
import subprocess  # noqa: E402
fake = lambda args, **k: subprocess.CompletedProcess(args, 0, '# Titre\n| a@b.fr | x |\n- item\n', '')
imports.find_markitdown = lambda: 'markitdown'
assert imports.extract(w('r.pdf', b'%PDF'), run=fake) == ['Titre', 'a@b.fr | x', 'item']
imports.find_markitdown = lambda: ''
try:
    imports.extract(w('r.docx', b'PK'))
    raise AssertionError('sans MarkItDown accepté')
except ValueError as e:
    assert 'MarkItDown' in str(e)
# FOCA : introuvable, réglage, recherche peu profonde
assert imports.find_foca(os.path.join(d, 'Tools')) == ''
sub = os.path.join(d, 'Tools', 'FOCA', 'bin')
os.makedirs(sub)
exe = w(os.path.join('Tools', 'FOCA', 'bin', 'FOCA.exe'), b'')
assert imports.find_foca(os.path.join(d, 'Tools')) == exe
assert imports.find_foca('x', exe) == exe
print('test_imports OK')
