"""Enrichissement passif (API publiques, aucun scan). Stdlib seulement."""
import ipaddress
import json
import re
import urllib.error
import urllib.parse
import urllib.request

UA = 'Sonar-OSINT/1.0'
_DOM = r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}'
RE_DOMAIN = re.compile(r'^(?=.{1,253}$)' + _DOM + r'$')
RE_EMAIL = re.compile(r'^[A-Za-z0-9._%+-]{1,64}@(?=.{1,253}$)' + _DOM + r'$', re.I)
RE_CTRL = re.compile(r'[\x00-\x1f\x7f]')


class EnrichError(Exception):
    """Erreur claire en français (jamais de clé API dedans)."""


def _is_ip(t):
    try:
        ipaddress.ip_address(t)
        return True
    except ValueError:
        return False


def kind_of(target):
    t = str(target or '').strip()
    if RE_EMAIL.match(t):
        return 'email'
    if _is_ip(t):
        return 'ip'
    if RE_DOMAIN.match(t.lower().rstrip('.')):
        return 'domain'
    if re.match(r'^https?://[^\s\x00-\x1f]{1,2000}$', t, re.I):
        h = urllib.parse.urlparse(t).hostname or ''
        if _is_ip(h) or RE_DOMAIN.match(h):
            return 'url'
    return 'address'


def _norm(target):
    """Valide et normalise la cible ; renvoie (valeur, type)."""
    t = str(target or '').strip()
    if not t or len(t) > 200 and kind_of(t) != 'url':
        raise EnrichError('Cible vide ou trop longue')
    if t.startswith('-') or RE_CTRL.search(t):
        raise EnrichError('Cible invalide')
    k = kind_of(t)
    if k == 'domain':
        t = t.lower().rstrip('.')
    if k == 'address' and len(t) > 200:
        raise EnrichError('Adresse trop longue (200 max)')
    return t, k


def _default_fetch(url, headers):
    req = urllib.request.Request(url, headers={'User-Agent': UA, **headers})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read(5_000_000)


def _get(fetch, url, headers, service, empty404=False):
    """Appel + mapping des erreurs ; le message ne contient jamais l'URL."""
    try:
        return (fetch or _default_fetch)(url, headers)
    except urllib.error.HTTPError as e:
        if e.code == 404 and empty404:
            return None
        if e.code in (401, 403):
            raise EnrichError('Clé API refusée') from None
        if e.code == 429:
            raise EnrichError('Trop de requêtes, réessaie plus tard') from None
        raise EnrichError(f'Erreur HTTP {e.code} ({service})') from None
    except (urllib.error.URLError, OSError, ValueError):
        raise EnrichError(f'Service injoignable : {service}') from None


def _json(fetch, url, headers, service, empty404=False):
    raw = _get(fetch, url, headers, service, empty404)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        raise EnrichError(f'Réponse invalide ({service})') from None


def _f(kind, value, relation, conf, source, detail=''):
    return {'kind': kind, 'value': str(value), 'relation': relation,
            'confidence': conf, 'source': source, 'detail': detail}


def _q(s):
    return urllib.parse.quote(s, safe='')


# --- DNS ---
_DNS = {'A': (1, 'ip', 'résout vers'), 'AAAA': (28, 'ip', 'résout vers (IPv6)'),
        'MX': (15, 'mx', 'serveur mail'), 'NS': (2, 'ns', 'serveur de noms'),
        'TXT': (16, 'txt', 'enregistrement TXT')}


def dns(target, key, fetch):
    out = []
    for rtype, (code, kind, rel) in _DNS.items():
        url = f'https://cloudflare-dns.com/dns-query?name={_q(target)}&type={rtype}'
        d = _json(fetch, url, {'accept': 'application/dns-json'}, 'cloudflare-dns.com')
        for a in (d or {}).get('Answer') or []:
            if a.get('type') != code:
                continue
            v = str(a.get('data', ''))
            if rtype == 'MX':
                v = v.split(' ', 1)[-1]
            if rtype == 'TXT':
                v = v.strip('"')
            else:
                v = v.rstrip('.')
            out.append(_f(kind, v, rel, 'vérifié', 'DNS (Cloudflare DoH)', f'{rtype}, TTL {a.get("TTL", "?")}'))
    return out


# --- RDAP ---
def _vcard(ent):
    vals = {}
    try:
        for item in ent['vcardArray'][1]:
            vals.setdefault(item[0], item[3])
    except (KeyError, IndexError, TypeError):
        pass
    return vals.get('org') or vals.get('fn')


def _entities(ents, acc):
    for e in ents or []:
        name = _vcard(e)
        if isinstance(name, list):
            name = ' '.join(map(str, name))
        if name:
            acc.append((str(name), e.get('roles') or []))
        _entities(e.get('entities'), acc)


def rdap(target, key, fetch):
    kind = kind_of(target)
    path = 'ip' if kind == 'ip' else 'domain'
    d = _json(fetch, f'https://rdap.org/{path}/{_q(target)}', {'accept': 'application/rdap+json'},
              'rdap.org', empty404=True)
    if not isinstance(d, dict):
        return []
    out, ents = [], []
    _entities(d.get('entities'), ents)
    for name, roles in ents:
        rel = 'enregistré par' if 'registrar' in roles else 'géré par'
        out.append(_f('organisation', name, rel, 'vérifié', 'RDAP', ', '.join(roles)))
    ev = {'registration': 'enregistré le', 'expiration': 'expire le'}
    for e in d.get('events') or []:
        rel = ev.get(e.get('eventAction'))
        if rel and e.get('eventDate'):
            out.append(_f('date', e['eventDate'][:10], rel, 'vérifié', 'RDAP', e['eventAction']))
    if kind == 'ip' and d.get('country'):
        out.append(_f('pays', d['country'], 'situé en', 'vérifié', 'RDAP', d.get('name', '')))
    return out


# --- crt.sh ---
def crtsh(target, key, fetch):
    d = _json(fetch, f'https://crt.sh/?q={_q("%." + target)}&output=json', {}, 'crt.sh')
    names = set()
    for row in d or []:
        for n in str(row.get('name_value', '')).split('\n'):
            n = n.strip().lower()
            if n.startswith('*.'):
                n = n[2:]
            if RE_DOMAIN.match(n):
                names.add(n)
    names.discard(target)
    return [_f('domaine', n, 'certificat pour', 'vérifié', 'crt.sh', 'Certificate Transparency')
            for n in sorted(names)[:200]]


# --- Wayback ---
def _ts(s):
    return f'{s[:4]}-{s[4:6]}-{s[6:8]}'


def wayback(target, key, fetch):
    url = ('https://web.archive.org/cdx/search/cdx?url=' + _q(target) +
           '&output=json&limit=1000&fl=timestamp,original&collapse=digest')
    d = _json(fetch, url, {}, 'web.archive.org')
    rows = (d or [])[1:]  # 1re ligne = en-têtes
    if not rows:
        return []
    n = len(rows)
    cap = ' (plafonné à 1000)' if n >= 1000 else ''
    first, last = rows[0], rows[-1]
    src = 'Wayback Machine'
    return [
        _f('date', _ts(first[0]), 'archivé le (première capture)', 'vérifié', src, f'{n} captures{cap}'),
        _f('date', _ts(last[0]), 'archivé le (dernière capture)', 'vérifié', src, f'{n} captures{cap}'),
        _f('url', f'https://web.archive.org/web/{last[0]}/{last[1]}', 'archive consultable', 'vérifié', src),
    ]


# --- HIBP ---
def hibp(target, key, fetch):
    url = f'https://haveibeenpwned.com/api/v3/breachedaccount/{_q(target)}?truncateResponse=false'
    d = _json(fetch, url, {'hibp-api-key': key}, 'haveibeenpwned.com', empty404=True)
    return [_f('fuite', b.get('Name', '?'), 'présent dans la fuite', 'possible', 'Have I Been Pwned',
               f'{b.get("BreachDate", "?")} ; données : {", ".join(b.get("DataClasses") or [])}')
            for b in (d or [])]


# --- Shodan ---
def shodan(target, key, fetch):
    url = f'https://api.shodan.io/shodan/host/{_q(target)}?key={_q(key)}'
    d = _json(fetch, url, {}, 'api.shodan.io', empty404=True)
    if not isinstance(d, dict):
        return []
    s, out = 'Shodan', []
    for p in sorted(d.get('ports') or []):
        out.append(_f('port', p, 'port ouvert (Shodan)', 'possible', s))
    for e in d.get('data') or []:
        if e.get('product'):
            out.append(_f('service', e['product'], 'service détecté (Shodan)', 'possible', s,
                          f'port {e.get("port", "?")}'))
    if d.get('org'):
        out.append(_f('organisation', d['org'], 'appartient à', 'possible', s))
    if d.get('country_name'):
        out.append(_f('pays', d['country_name'], 'situé en', 'possible', s))
    for h in d.get('hostnames') or []:
        out.append(_f('domaine', h, 'nom d\'hôte', 'possible', s))
    return out


# --- Nominatim ---
def nominatim(target, key, fetch):
    url = f'https://nominatim.openstreetmap.org/search?format=jsonv2&limit=3&q={_q(target)}'
    d = _json(fetch, url, {}, 'nominatim.openstreetmap.org')
    return [_f('coordonnées', f'{r["lat"]},{r["lon"]}', 'situé à', 'possible', 'OpenStreetMap Nominatim',
               r.get('display_name', '')) for r in d or [] if 'lat' in r and 'lon' in r]


MODULES = {
    'dns': {'label': 'DNS (A, AAAA, MX, NS, TXT)', 'inputs': ('domain',), 'key': None,
            'service': 'cloudflare-dns.com', 'fn': dns},
    'rdap': {'label': 'RDAP (propriétaire domaine / IP)', 'inputs': ('domain', 'ip'), 'key': None,
             'service': 'rdap.org', 'fn': rdap},
    'crtsh': {'label': 'Certificats (sous-domaines, crt.sh)', 'inputs': ('domain',), 'key': None,
              'service': 'crt.sh', 'fn': crtsh},
    'wayback': {'label': 'Archives Wayback Machine', 'inputs': ('domain', 'url'), 'key': None,
                'service': 'web.archive.org', 'fn': wayback},
    'hibp': {'label': 'Fuites de données (Have I Been Pwned)', 'inputs': ('email',), 'key': ('hibp', 'api_key'),
             'service': 'haveibeenpwned.com', 'fn': hibp},
    'shodan': {'label': 'Shodan (ports exposés connus, sans scan)', 'inputs': ('ip',), 'key': ('shodan', 'api_key'),
               'service': 'api.shodan.io', 'fn': shodan},
    'nominatim': {'label': 'Adresse -> coordonnées (OpenStreetMap)', 'inputs': ('address',), 'key': None,
                  'service': 'nominatim.openstreetmap.org', 'fn': nominatim},
}


def modules_for(target):
    k = kind_of(target)
    return [n for n, m in MODULES.items() if k in m['inputs']]


def run(name, target, key=None, fetch=None):
    m = MODULES.get(name)
    if not m:
        raise EnrichError(f'Module inconnu : {name}')
    t, k = _norm(target)
    if k not in m['inputs']:
        raise EnrichError(f'Ce module ne s\'applique pas à cette cible ({k})')
    if m['key']:
        if not key:
            raise EnrichError(f'Clé API {m["key"][0]} manquante : à renseigner dans Paramètres')
        if RE_CTRL.search(key) or ' ' in key:
            raise EnrichError('Clé API invalide')
    return m['fn'](t, key, fetch)
