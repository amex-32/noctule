"""Migrations SQLite : bases v0 (vide) et v1 (schéma d'origine avec données) jusqu'à la dernière version, sans perte ;
ancien export v1 importable. (v2 -> v3 et export v2 : voir test_graph.py.)"""
import os
import sqlite3
import tempfile

import store

LAST = len(store.MIGRATIONS)


def version(path):
    con = sqlite3.connect(path)
    try:
        return con.execute('PRAGMA user_version').fetchone()[0]
    finally:
        con.close()


with tempfile.TemporaryDirectory() as d:
    # v0 : fichier sans user_version ni tables
    p0 = os.path.join(d, 'v0.db')
    sqlite3.connect(p0).close()
    assert version(p0) == 0
    s0 = store.Store(p0)
    inv = s0.create('n', 'cible')
    assert version(p0) == LAST and s0.get(inv)['target'] == 'cible'
    assert s0.link_history(0) == [] and s0.links(inv) == []

    # v1 : schéma d'origine (investigations, events, results, reports) avec des données
    p1 = os.path.join(d, 'v1.db')
    raw = sqlite3.connect(p1)
    raw.executescript(store.MIGRATIONS[0])
    raw.execute("INSERT INTO investigations (id, name, target, notes, created, updated) VALUES ('i','n','t','mes notes','c','c')")
    raw.execute("INSERT INTO events (inv_id, ts, kind) VALUES ('i','c','création')")
    raw.execute("INSERT INTO results (inv_id, kind, value, tools, first_seen) VALUES ('i','url','https://a.fr','Sherlock','c')")
    raw.execute("INSERT INTO reports (inv_id, ts, tool, path) VALUES ('i','c','Sherlock','x.pdf')")
    raw.execute('PRAGMA user_version = 1')
    raw.commit()
    raw.close()
    s1 = store.Store(p1)
    assert s1.get('i')['notes'] == 'mes notes'
    assert version(p1) == LAST
    assert [r['value'] for r in s1.results('i')] == ['https://a.fr']
    assert len(s1.events('i')) == 1 and len(s1.reports('i')) == 1
    assert s1.entities('i') == [] and s1.links('i') == []
    a, b = s1.add_entity('i', 'pseudo', 'a'), s1.add_entity('i', 'pseudo', 'b')
    assert s1.link('i', a, b, 'même personne')  # tables v2 et v3 utilisables
    assert version(p1) == LAST

    # ancien export v1 (sans entités ni relations) : importable
    old = {'format': 'sonar-investigation', 'version': 1,
           'investigation': {'id': 'old', 'name': 'ancien', 'target': 'x', 'created': 'c', 'updated': 'c'},
           'events': [{'ts': 'c', 'kind': 'création'}],
           'results': [{'kind': 'url', 'value': 'https://b.fr', 'tools': 'Maigret', 'first_seen': 'c'}]}
    new_id = s1.import_(old)
    assert s1.get(new_id)['name'] == 'ancien' and s1.entities(new_id) == [] and len(s1.results(new_id)) == 1

# base de l'ancien nom (Data/sonar.db) reprise sous Data/noctule.db au premier accès, données comprises
with tempfile.TemporaryDirectory() as d:
    old, new = os.path.join(d, 'sonar.db'), os.path.join(d, 'noctule.db')
    store.Store(old).create('ancienne', 'cible')
    assert [i['name'] for i in store.Store(new).search()] == ['ancienne']
    assert not os.path.exists(old) and os.path.exists(new)
print('OK')
