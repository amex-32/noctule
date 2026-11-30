"""Investigations : base SQLite locale (App/Data/sonar.db). Aucun secret n'y est écrit.

Une investigation regroupe une cible, son cadre d'autorisation, la chronologie des opérations,
les résultats (dédupliqués, avec l'outil source) et les rapports générés.
"""
import datetime
import json
import os
import sqlite3
import uuid

import security

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Data'))
DB_FILE = os.path.join(DATA_DIR, 'sonar.db')
REPORT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Reports'))
_ready = set()  # bases déjà migrées dans ce processus

# migrations : l'index + 1 = PRAGMA user_version atteint ; ne jamais modifier une migration publiée
MIGRATIONS = [
    """
    CREATE TABLE investigations (
        id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT DEFAULT '', target TEXT NOT NULL,
        categories TEXT DEFAULT '', scope TEXT DEFAULT '', notes TEXT DEFAULT '',
        created TEXT NOT NULL, updated TEXT NOT NULL, archived INTEGER DEFAULT 0);
    CREATE TABLE events (
        id INTEGER PRIMARY KEY, inv_id TEXT NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
        ts TEXT NOT NULL, kind TEXT NOT NULL, tool TEXT DEFAULT '', detail TEXT DEFAULT '');
    CREATE TABLE results (
        id INTEGER PRIMARY KEY, inv_id TEXT NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
        kind TEXT NOT NULL, value TEXT NOT NULL, tools TEXT NOT NULL, first_seen TEXT NOT NULL,
        status TEXT DEFAULT 'collecté', UNIQUE (inv_id, kind, value));
    CREATE TABLE reports (
        id INTEGER PRIMARY KEY, inv_id TEXT NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
        ts TEXT NOT NULL, tool TEXT NOT NULL, path TEXT NOT NULL);
    CREATE INDEX events_inv ON events(inv_id, ts);
    """,
]
FIELDS = ('name', 'description', 'target', 'categories', 'scope', 'notes', 'archived')


def _in_reports(path):
    try:
        return os.path.commonpath([REPORT_DIR, os.path.abspath(path)]) == REPORT_DIR
    except ValueError:  # autre lecteur, chemin réseau
        return False


def now():
    return datetime.datetime.now().isoformat(timespec='seconds')


def connect(path=None):
    """Connexion courte par opération : utilisable depuis le fil des outils comme depuis l'interface."""
    path = path or DB_FILE
    if path not in _ready:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        security.private(os.path.dirname(path))
    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA foreign_keys = ON')
    if path not in _ready:
        version = con.execute('PRAGMA user_version').fetchone()[0]
        for i, sql in enumerate(MIGRATIONS[version:], version + 1):
            # une seule transaction : une coupure au milieu ne laisse pas une base à moitié migrée
            con.executescript(f'BEGIN; {sql}; PRAGMA user_version = {i}; COMMIT;')
        security.private(path)
        _ready.add(path)
    return con


class Store:
    def __init__(self, path=None):
        self.path = path or DB_FILE

    def _q(self, sql, args=(), one=False):
        con = connect(self.path)
        try:
            with con:
                cur = con.execute(sql, args)
                rows = [dict(r) for r in cur.fetchall()]
        finally:
            con.close()
        return (rows[0] if rows else None) if one else rows

    # --- investigations
    def create(self, name, target, description='', categories='', scope='', notes=''):
        inv_id, ts = uuid.uuid4().hex, now()
        self._q('INSERT INTO investigations (id, name, description, target, categories, scope, notes, created, '
                'updated) VALUES (?,?,?,?,?,?,?,?,?)',
                (inv_id, name, description, target, categories, scope, notes, ts, ts))
        self.event(inv_id, 'création', detail=f'Cible : {target}. Cadre : {scope}')
        return inv_id

    def get(self, inv_id):
        return self._q('SELECT * FROM investigations WHERE id = ?', (inv_id,), one=True)

    def by_target(self, target):
        """Investigation active la plus récente sur cette cible, ou None."""
        return self._q('SELECT * FROM investigations WHERE target = ? AND archived = 0 '
                       'ORDER BY updated DESC LIMIT 1', (target,), one=True)

    def update(self, inv_id, **fields):
        bad = set(fields) - set(FIELDS)
        if bad:
            raise ValueError(f'Champs inconnus : {bad}')
        sets = ', '.join(f'{k} = ?' for k in fields)
        self._q(f'UPDATE investigations SET {sets}, updated = ? WHERE id = ?', (*fields.values(), now(), inv_id))
        self.event(inv_id, 'modification', detail=', '.join(fields))

    def archive(self, inv_id, archived=True):
        self.update(inv_id, archived=int(archived))

    def delete(self, inv_id):
        """Suppression définitive (événements, résultats, liste des rapports). Les PDF restent sur le disque."""
        self._q('DELETE FROM investigations WHERE id = ?', (inv_id,))

    def search(self, text='', archived=False):
        """Investigations dont le nom, la cible, la description, les notes ou un résultat contient le texte."""
        like = f'%{text}%'
        return self._q('SELECT * FROM investigations i WHERE archived = ? AND (name LIKE ? OR target LIKE ? '
                       'OR description LIKE ? OR notes LIKE ? OR EXISTS (SELECT 1 FROM results r '
                       'WHERE r.inv_id = i.id AND r.value LIKE ?)) ORDER BY updated DESC',
                       (int(archived), like, like, like, like, like))

    # --- contenu
    def event(self, inv_id, kind, tool='', detail=''):
        self._q('INSERT INTO events (inv_id, ts, kind, tool, detail) VALUES (?,?,?,?,?)',
                (inv_id, now(), kind, tool, detail))
        self._q('UPDATE investigations SET updated = ? WHERE id = ?', (now(), inv_id))

    def events(self, inv_id, kind=None, tool=None, since=None):
        sql, args = 'SELECT * FROM events WHERE inv_id = ?', [inv_id]
        for col, val, op in (('kind', kind, '='), ('tool', tool, '='), ('ts', since, '>=')):
            if val:
                sql += f' AND {col} {op} ?'
                args.append(val)
        return self._q(sql + ' ORDER BY id', args)

    def add_results(self, inv_id, tool, values, kind='url'):
        """Ajoute les résultats ; un doublon n'est pas recréé, l'outil est ajouté à ses sources."""
        con = connect(self.path)
        try:
            with con:
                for v in dict.fromkeys(values):
                    row = con.execute('SELECT id, tools FROM results WHERE inv_id=? AND kind=? AND value=?',
                                      (inv_id, kind, v)).fetchone()
                    if row is None:
                        con.execute('INSERT INTO results (inv_id, kind, value, tools, first_seen) VALUES (?,?,?,?,?)',
                                    (inv_id, kind, v, tool, now()))
                    elif tool not in row['tools'].split(', '):
                        con.execute('UPDATE results SET tools = ? WHERE id = ?', (row['tools'] + ', ' + tool, row['id']))
        finally:
            con.close()

    def results(self, inv_id):
        return self._q('SELECT * FROM results WHERE inv_id = ? ORDER BY id', (inv_id,))

    def add_report(self, inv_id, tool, path):
        self._q('INSERT INTO reports (inv_id, ts, tool, path) VALUES (?,?,?,?)', (inv_id, now(), tool, path))

    def reports(self, inv_id):
        return self._q('SELECT * FROM reports WHERE inv_id = ? ORDER BY id', (inv_id,))

    # --- échanges
    def export(self, inv_id):
        inv = self.get(inv_id)
        if inv is None:
            raise KeyError(inv_id)
        strip = lambda rows: [{k: v for k, v in r.items() if k not in ('id', 'inv_id')} for r in rows]  # noqa: E731
        return {'format': 'sonar-investigation', 'version': 1, 'investigation': inv,
                'events': strip(self.events(inv_id)), 'results': strip(self.results(inv_id)),
                'reports': strip(self.reports(inv_id))}

    def import_(self, data):
        """Importe une investigation exportée ; nouvel identifiant si celui-ci existe déjà. Retourne l'id."""
        if data.get('format') != 'sonar-investigation':
            raise ValueError("Ce fichier n'est pas une investigation Sonar.")
        inv = {k: data['investigation'].get(k, '') for k in FIELDS + ('created', 'updated')}
        inv['archived'] = int(inv['archived'] or 0)
        inv['created'] = inv['created'] or now()
        inv['updated'] = inv['updated'] or now()
        inv_id = data['investigation'].get('id') or uuid.uuid4().hex
        if self.get(inv_id):
            inv_id = uuid.uuid4().hex
        con = connect(self.path)
        try:
            with con:
                con.execute(f'INSERT INTO investigations (id, {", ".join(inv)}) VALUES (?{",?" * len(inv)})',
                            (inv_id, *inv.values()))
                for e in data.get('events', []):
                    con.execute('INSERT INTO events (inv_id, ts, kind, tool, detail) VALUES (?,?,?,?,?)',
                                (inv_id, e['ts'], e['kind'], e.get('tool', ''), e.get('detail', '')))
                for r in data.get('results', []):
                    con.execute('INSERT OR IGNORE INTO results (inv_id, kind, value, tools, first_seen, status) '
                                'VALUES (?,?,?,?,?,?)', (inv_id, r['kind'], r['value'], r['tools'],
                                                         r['first_seen'], r.get('status', 'collecté')))
                for r in data.get('reports', []):
                    if not _in_reports(r['path']):
                        continue  # fichier importé : un rapport ne pointe jamais hors de Reports
                    con.execute('INSERT INTO reports (inv_id, ts, tool, path) VALUES (?,?,?,?)',
                                (inv_id, r['ts'], r['tool'], r['path']))
        finally:
            con.close()
        return inv_id

    def export_file(self, inv_id, path):
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(self.export(inv_id), f, ensure_ascii=False, indent=2)
        security.private(path)

    def import_file(self, path):
        with open(path, encoding='utf-8') as f:
            return self.import_(json.load(f))

    def compare(self, a, b):
        """Résultats communs aux deux investigations, et propres à chacune."""
        va = {r['value'] for r in self.results(a)}
        vb = {r['value'] for r in self.results(b)}
        return {'communs': sorted(va & vb), 'seulement_a': sorted(va - vb), 'seulement_b': sorted(vb - va)}
