"""Investigations : base SQLite locale (noctule/Data/noctule.db). Aucun secret n'y est écrit.

Une investigation regroupe une cible, son cadre d'autorisation, la chronologie des opérations,
les résultats (dédupliqués, avec l'outil source) et les rapports générés.
"""
import datetime
import json
import os
import sqlite3
import uuid

import security
from i18n import tr

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Data'))
DB_FILE = os.path.join(DATA_DIR, 'noctule.db')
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
    # v2 : graphe d'entités ; confiance = 'vérifié' | 'possible' | 'hypothèse'
    """
    CREATE TABLE entities (
        id INTEGER PRIMARY KEY, inv_id TEXT NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
        kind TEXT NOT NULL, value TEXT NOT NULL, confidence TEXT NOT NULL DEFAULT 'possible',
        source TEXT DEFAULT '', note TEXT DEFAULT '', created TEXT NOT NULL, UNIQUE (inv_id, kind, value));
    CREATE TABLE links (
        id INTEGER PRIMARY KEY, inv_id TEXT NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
        src INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
        dst INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
        relation TEXT NOT NULL, confidence TEXT NOT NULL DEFAULT 'possible', source TEXT DEFAULT '',
        created TEXT NOT NULL, UNIQUE (src, dst, relation));
    """,
    # v3 : graphe avancé ; origine d'une relation, justification, historique des modifications
    """
    ALTER TABLE links ADD COLUMN reason TEXT DEFAULT '';
    ALTER TABLE links ADD COLUMN origin TEXT DEFAULT '';
    CREATE TABLE link_history (
        id INTEGER PRIMARY KEY, link_id INTEGER NOT NULL REFERENCES links(id) ON DELETE CASCADE,
        ts TEXT NOT NULL, action TEXT NOT NULL, detail TEXT DEFAULT '');
    """,
]
CONFIDENCE = ('vérifié', 'possible', 'hypothèse')
RANK = {c: i for i, c in enumerate(CONFIDENCE)}
ORIGINS = ('manuel', 'module', 'corrélation', 'IA', 'import')
CI_KINDS = ('domaine', 'email')  # pseudos exclus : « Alice » / « alice » restent des doublons à fusionner
FIELDS = ('name', 'description', 'target', 'categories', 'scope', 'notes', 'archived')


REPORT_EXT = {'.pdf', '.html', '.json', '.csv', '.txt'}


def _txt(v, limit=10000):
    """Texte importé : toujours une chaîne bornée (un fichier hostile peut contenir nombres, listes, Mo de texte)."""
    return ('' if v is None else str(v))[:limit]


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
        old = os.path.join(os.path.dirname(path), 'sonar.db')  # nom d'avant Noctule, cherché dans le même dossier
        if os.path.basename(path) == 'noctule.db' and not os.path.exists(path) and os.path.exists(old):
            for ext in ('', '-wal', '-shm'):  # reprend la base telle quelle, journal WAL compris
                if os.path.exists(old + ext):
                    os.replace(old + ext, path + ext)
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
        import enrich  # local : enrich n'importe pas store
        col = 'lower(target) = lower(?)' if enrich.kind_of(target) in ('domain', 'email') else 'target = ?'
        return self._q(f'SELECT * FROM investigations WHERE {col} AND archived = 0 '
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
        like = '%' + text.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'  # % et _ littéraux
        return self._q("SELECT * FROM investigations i WHERE archived = ? AND (name LIKE ? ESCAPE '\\' "
                       "OR target LIKE ? ESCAPE '\\' OR description LIKE ? ESCAPE '\\' "
                       "OR notes LIKE ? ESCAPE '\\' OR EXISTS (SELECT 1 FROM results r "
                       "WHERE r.inv_id = i.id AND r.value LIKE ? ESCAPE '\\')) ORDER BY updated DESC",
                       (int(archived), like, like, like, like, like))

    def recent_events(self, limit=15):
        """Dernières opérations, toutes investigations confondues (tableau de bord)."""
        return self._q('SELECT e.*, i.name AS inv_name FROM events e JOIN investigations i ON i.id = e.inv_id '
                       'ORDER BY e.id DESC LIMIT ?', (limit,))

    def stats(self):
        one = lambda sql: self._q(sql, one=True)['n']  # noqa: E731
        return {'actives': one('SELECT COUNT(*) n FROM investigations WHERE archived = 0'),
                'archivees': one('SELECT COUNT(*) n FROM investigations WHERE archived = 1'),
                'resultats': one('SELECT COUNT(*) n FROM results'),
                'entites': one('SELECT COUNT(*) n FROM entities'),
                'rapports': one('SELECT COUNT(*) n FROM reports')}

    def results_by_day(self, since):
        """[(jour 'AAAA-MM-JJ', nombre)] de résultats collectés depuis ce jour (tableau de bord)."""
        return [(r['d'], r['n']) for r in self._q(
            'SELECT substr(first_seen, 1, 10) d, COUNT(*) n FROM results WHERE first_seen >= ? GROUP BY d', (since,))]

    def tool_usage(self, limit=5):
        """[(outil, exécutions terminées)] les plus utilisés."""
        return [(r['tool'], r['n']) for r in self._q(
            "SELECT tool, COUNT(*) n FROM events WHERE kind = 'fin' AND tool != '' GROUP BY tool "
            'ORDER BY n DESC, tool LIMIT ?', (limit,))]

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
                key = security.url_key if kind == 'url' else (lambda v: v)
                known = {key(r['value']): r for r in con.execute(
                    'SELECT id, value, tools FROM results WHERE inv_id=? AND kind=?', (inv_id, kind))}
                for v in dict.fromkeys(values):
                    row = known.get(key(v))  # https://GitHub.com/x/ = https://github.com/x : un seul résultat
                    if row is None:
                        cur = con.execute('INSERT INTO results (inv_id, kind, value, tools, first_seen) VALUES (?,?,?,?,?)',
                                          (inv_id, kind, v, tool, now()))
                        known[key(v)] = {'id': cur.lastrowid, 'value': v, 'tools': tool}
                    elif tool not in row['tools'].split(', '):
                        tools = row['tools'] + ', ' + tool
                        con.execute('UPDATE results SET tools = ? WHERE id = ?', (tools, row['id']))
                        known[key(v)] = dict(row, tools=tools)
        finally:
            con.close()

    def results(self, inv_id):
        return self._q('SELECT * FROM results WHERE inv_id = ? ORDER BY id', (inv_id,))

    def add_report(self, inv_id, tool, path):
        self._q('INSERT INTO reports (inv_id, ts, tool, path) VALUES (?,?,?,?)', (inv_id, now(), tool, path))

    def reports(self, inv_id):
        return self._q('SELECT * FROM reports WHERE inv_id = ? ORDER BY id', (inv_id,))

    # --- graphe : faits, correspondances possibles, hypothèses
    def add_entity(self, inv_id, kind, value, confidence='possible', source='', note=''):
        """Crée l'entité, ou ajoute seulement la source si elle existe (confiance inchangée) ; retourne son id."""
        if confidence not in RANK:
            raise ValueError(f'Confiance inconnue : {confidence}')
        con = connect(self.path)
        try:
            with con:
                # domaines, emails : casse ignorée (valeur conservée telle que saisie la première fois)
                col = 'lower(value) = lower(?)' if kind in CI_KINDS else 'value = ?'
                row = con.execute(f'SELECT id, confidence, source FROM entities WHERE inv_id=? AND kind=? AND {col}',
                                  (inv_id, kind, value)).fetchone()
                if row is None:
                    return con.execute('INSERT INTO entities (inv_id, kind, value, confidence, source, note, created) '
                                       'VALUES (?,?,?,?,?,?,?)',
                                       (inv_id, kind, value, confidence, source, note, now())).lastrowid
                sources = row['source'].split(', ') if row['source'] else []
                if source and source not in sources:
                    sources.append(source)
                con.execute('UPDATE entities SET source=? WHERE id=?', (', '.join(sources), row['id']))
                return row['id']
        finally:
            con.close()

    def update_entity(self, ent_id, **fields):
        bad = set(fields) - {'confidence', 'note', 'value', 'kind'}
        if bad or fields.get('confidence', 'possible') not in RANK:
            raise ValueError(f'Champs invalides : {fields}')
        sets = ', '.join(f'{k} = ?' for k in fields)
        self._q(f'UPDATE entities SET {sets} WHERE id = ?', (*fields.values(), ent_id))

    def delete_entity(self, ent_id):
        self._q('DELETE FROM entities WHERE id = ?', (ent_id,))  # ses liens partent avec (cascade)

    def entities(self, inv_id):
        return self._q('SELECT * FROM entities WHERE inv_id = ? ORDER BY id', (inv_id,))

    def link(self, inv_id, src, dst, relation, confidence='possible', source='', reason='', origin=''):
        """Crée la relation (sans doublon) et son historique ; retourne son id, ou None si elle existait."""
        if confidence not in RANK:
            raise ValueError(f'Confiance inconnue : {confidence}')
        if origin and origin not in ORIGINS:
            raise ValueError(f'Origine inconnue : {origin}')
        if src == dst:
            return None
        con = connect(self.path)
        try:
            with con:
                cur = con.execute('INSERT OR IGNORE INTO links (inv_id, src, dst, relation, confidence, source, '
                                  'created, reason, origin) VALUES (?,?,?,?,?,?,?,?,?)',
                                  (inv_id, src, dst, relation, confidence, source, now(), reason, origin))
                if not cur.rowcount:
                    return None
                con.execute('INSERT INTO link_history (link_id, ts, action, detail) VALUES (?,?,?,?)',
                            (cur.lastrowid, now(), 'créé', f'{confidence} ({origin or "?"})'))
                return cur.lastrowid
        finally:
            con.close()

    def update_link(self, link_id, **fields):
        """Modifie confidence / reason / relation / src / dst ; chaque changement est journalisé (ancienne -> nouvelle
        valeur). ValueError si le lien deviendrait une boucle, un doublon ou pointerait hors de l'investigation."""
        if set(fields) - {'confidence', 'reason', 'relation', 'src', 'dst'} \
                or fields.get('confidence', 'possible') not in RANK or not str(fields.get('relation', 'x')).strip():
            raise ValueError(f'Champs invalides : {fields}')
        con = connect(self.path)
        try:
            with con:
                old = con.execute('SELECT * FROM links WHERE id = ?', (link_id,)).fetchone()
                if old is None:
                    raise KeyError(link_id)
                src, dst = fields.get('src', old['src']), fields.get('dst', old['dst'])
                if src == dst:
                    raise ValueError('Un lien relie deux entités différentes')
                names = {r['id']: r['value'] for r in con.execute(
                    'SELECT id, value FROM entities WHERE inv_id = ? AND id IN (?,?,?,?)',
                    (old['inv_id'], old['src'], old['dst'], src, dst))}
                if src not in names or dst not in names:
                    raise ValueError('Entité absente de cette investigation')
                try:
                    for k, v in fields.items():
                        if old[k] != v:
                            con.execute(f'UPDATE links SET {k} = ? WHERE id = ?', (v, link_id))
                            a, b = (names[old[k]], names[v]) if k in ('src', 'dst') else (old[k], v)
                            con.execute('INSERT INTO link_history (link_id, ts, action, detail) VALUES (?,?,?,?)',
                                        (link_id, now(), k, f'{a} -> {b}'))
                except sqlite3.IntegrityError:
                    raise ValueError('Ce lien existe déjà') from None
        finally:
            con.close()

    def merge_entities(self, keep, drop):
        """Fusionne drop dans keep (même investigation) : liens déplacés (doublons et boucles retirés), sources et
        notes réunies, confiance la plus haute gardée, puis drop supprimée. Retourne le nombre de liens déplacés."""
        if keep == drop:
            raise ValueError('Fusion avec elle-même')
        con = connect(self.path)
        try:
            with con:
                k = con.execute('SELECT * FROM entities WHERE id = ?', (keep,)).fetchone()
                d = con.execute('SELECT * FROM entities WHERE id = ?', (drop,)).fetchone()
                if k is None or d is None or k['inv_id'] != d['inv_id']:
                    raise ValueError('Entités introuvables ou de deux investigations')
                moved = 0
                for ln in con.execute('SELECT * FROM links WHERE src = ? OR dst = ?', (drop, drop)).fetchall():
                    src = keep if ln['src'] == drop else ln['src']
                    dst = keep if ln['dst'] == drop else ln['dst']
                    if src == dst or con.execute('SELECT 1 FROM links WHERE src=? AND dst=? AND relation=?',
                                                 (src, dst, ln['relation'])).fetchone():
                        continue  # boucle ou doublon : part avec drop (cascade)
                    con.execute('UPDATE links SET src = ?, dst = ? WHERE id = ?', (src, dst, ln['id']))
                    con.execute('INSERT INTO link_history (link_id, ts, action, detail) VALUES (?,?,?,?)',
                                (ln['id'], now(), 'fusion', f"{d['value']} -> {k['value']}"))
                    moved += 1
                sources = [s for s in (k['source'] + ', ' + d['source']).split(', ') if s]
                notes = [n for n in (k['note'], d['note']) if n]
                conf = min(k['confidence'], d['confidence'], key=RANK.get)
                con.execute('UPDATE entities SET source = ?, note = ?, confidence = ? WHERE id = ?',
                            (', '.join(dict.fromkeys(sources)), '\n'.join(dict.fromkeys(notes)), conf, keep))
                con.execute('DELETE FROM entities WHERE id = ?', (drop,))
                con.execute('INSERT INTO events (inv_id, ts, kind, tool, detail) VALUES (?,?,?,?,?)',
                            (k['inv_id'], now(), 'graphe', 'fusion',
                             f"{d['kind']} « {d['value']} » fusionnée dans {k['kind']} « {k['value']} »"))
                return moved
        finally:
            con.close()

    def link_history(self, link_id):
        return self._q('SELECT * FROM link_history WHERE link_id = ? ORDER BY id', (link_id,))

    def delete_link(self, link_id):
        self._q('DELETE FROM links WHERE id = ?', (link_id,))

    def links(self, inv_id):
        return self._q('SELECT * FROM links WHERE inv_id = ? ORDER BY id', (inv_id,))

    def add_findings(self, inv_id, target_kind, target, findings):
        """Enregistre des résultats d'enrichissement {kind, value, relation, confidence, source, detail}."""
        root = self.add_entity(inv_id, target_kind, target, 'vérifié', 'saisie')
        for f in findings:
            eid = self.add_entity(inv_id, f['kind'], f['value'], f['confidence'], f['source'], f.get('detail', ''))
            self.link(inv_id, root, eid, f['relation'], f['confidence'], f['source'], f.get('detail', ''), 'module')
        return len(findings)

    # --- échanges
    def export(self, inv_id):
        inv = self.get(inv_id)
        if inv is None:
            raise KeyError(inv_id)
        strip = lambda rows: [{k: v for k, v in r.items() if k not in ('id', 'inv_id')} for r in rows]  # noqa: E731
        ents = [{k: v for k, v in e.items() if k != 'inv_id'} for e in self.entities(inv_id)]
        # historique des modifications de chaque relation joint à l'export (import : champ ignoré)
        links = [{**{k: v for k, v in r.items() if k not in ('id', 'inv_id')},
                  'history': [{k: v for k, v in h.items() if k not in ('id', 'link_id')}
                              for h in self.link_history(r['id'])]} for r in self.links(inv_id)]
        return {'format': 'noctule-investigation', 'version': 3, 'investigation': inv,
                'events': strip(self.events(inv_id)), 'results': strip(self.results(inv_id)),
                'reports': strip(self.reports(inv_id)), 'entities': ents, 'links': links}

    def import_(self, data):
        """Importe une investigation exportée ; nouvel identifiant si celui-ci existe déjà. Retourne l'id."""
        if not isinstance(data, dict) or data.get('format') not in ('noctule-investigation', 'sonar-investigation')                 or not isinstance(data.get('investigation'), dict):
            raise ValueError("Ce fichier n'est pas une investigation Noctule.")
        inv = {k: data['investigation'].get(k, '') for k in FIELDS + ('created', 'updated')}
        inv['name'], inv['target'] = str(inv['name'] or '').strip(), str(inv['target'] or '').strip()
        if not inv['name'] or not inv['target']:
            raise ValueError(tr("Le fichier n'a pas de nom ou de cible d'investigation."))
        inv['scope'] = inv['scope'] or tr('Import du {v}', v=now())
        inv['archived'] = 1 if inv['archived'] in (1, '1') else 0
        inv['created'] = inv['created'] or now()
        inv['updated'] = inv['updated'] or now()
        inv_id = _txt(data['investigation'].get('id'), 64) or uuid.uuid4().hex
        if self.get(inv_id):
            inv_id = uuid.uuid4().hex
        con = connect(self.path)
        try:
            with con:
                con.execute(f'INSERT INTO investigations (id, {", ".join(inv)}) VALUES (?{",?" * len(inv)})',
                            (inv_id, *inv.values()))
                for e in data.get('events', []):
                    if not isinstance(e, dict) or not e.get('ts') or not e.get('kind'):
                        raise ValueError(tr("Un événement du fichier n'a pas de date ou de type."))
                    con.execute('INSERT INTO events (inv_id, ts, kind, tool, detail) VALUES (?,?,?,?,?)',
                                (inv_id, e['ts'], e['kind'], e.get('tool', ''), e.get('detail', '')))
                for r in data.get('results', []):
                    con.execute('INSERT OR IGNORE INTO results (inv_id, kind, value, tools, first_seen, status) '
                                'VALUES (?,?,?,?,?,?)', (inv_id, r['kind'], r['value'], r['tools'],
                                                         r['first_seen'], r.get('status', 'collecté')))
                for r in data.get('reports', []):
                    if not _in_reports(r['path']) or os.path.splitext(r['path'])[1].lower() not in REPORT_EXT:
                        continue  # fichier importé : un rapport ne pointe jamais hors de Reports
                    con.execute('INSERT INTO reports (inv_id, ts, tool, path) VALUES (?,?,?,?)',
                                (inv_id, r['ts'], r['tool'], r['path']))
                ids = {}  # ancien id d'entité -> nouvel id
                for e in data.get('entities', []):
                    conf = e.get('confidence') if e.get('confidence') in RANK else 'hypothèse'
                    kind, value = _txt(e['kind'], 200), _txt(e['value'])
                    cur = con.execute('INSERT OR IGNORE INTO entities (inv_id, kind, value, confidence, source, note, '
                                      'created) VALUES (?,?,?,?,?,?,?)',
                                      (inv_id, kind, value, conf, _txt(e.get('source')),
                                       _txt(e.get('note')), _txt(e.get('created'), 64) or now()))
                    if e.get('id') is not None:
                        ids[_txt(e['id'])] = cur.lastrowid if cur.rowcount else con.execute(
                            'SELECT id FROM entities WHERE inv_id=? AND kind=? AND value=?',
                            (inv_id, kind, value)).fetchone()[0]
                for r in data.get('links', []):
                    src, dst = _txt(r.get('src')), _txt(r.get('dst'))
                    if src in ids and dst in ids:  # seulement entre entités de ce fichier
                        conf = r.get('confidence') if r.get('confidence') in RANK else 'hypothèse'
                        cur = con.execute('INSERT OR IGNORE INTO links (inv_id, src, dst, relation, confidence, '
                                          'source, created, reason, origin) VALUES (?,?,?,?,?,?,?,?,?)',
                                          (inv_id, ids[src], ids[dst], _txt(r['relation'], 200), conf,
                                           _txt(r.get('source')), _txt(r.get('created'), 64) or now(),
                                           _txt(r.get('reason')),
                                           r.get('origin') if r.get('origin') in ORIGINS else 'import'))
                        if cur.rowcount:  # ancien export sans ces champs : origine 'import'
                            con.execute('INSERT INTO link_history (link_id, ts, action, detail) VALUES (?,?,?,?)',
                                        (cur.lastrowid, now(), 'créé', f'{conf} (import)'))
        except (TypeError, AttributeError, sqlite3.Error) as exc:  # structure inattendue : tout est annulé
            raise ValueError(f'Structure invalide : {exc.__class__.__name__}') from exc
        finally:
            con.close()
        return inv_id

    def export_file(self, inv_id, path, secrets=()):
        data = security.redact_all(self.export(inv_id), [s for s in secrets if s])
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        security.private(path)

    def import_file(self, path):
        with open(path, encoding='utf-8') as f:
            return self.import_(json.load(f))

    def compare(self, a, b):
        """Résultats communs aux deux investigations, et propres à chacune."""
        def keyed(inv):  # même lien écrit autrement = même résultat
            return {security.url_key(r['value']) if r['kind'] == 'url' else r['value']: r['value'] for r in self.results(inv)}
        ka, kb = keyed(a), keyed(b)
        return {'communs': sorted(ka[k] for k in ka.keys() & kb.keys()),
                'seulement_a': sorted(ka[k] for k in ka.keys() - kb.keys()),
                'seulement_b': sorted(kb[k] for k in kb.keys() - ka.keys())}
