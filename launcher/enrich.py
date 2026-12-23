"""Enrichissement passif (API publiques, aucun scan). Stdlib seulement."""
import hashlib
import ipaddress
import decimal
import json
import re
import socket
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from i18n import tr

UA = 'Noctule-OSINT/1.0 (+https://github.com/amex-32/noctule)'  # identifiable UA: Nominatim usage policy
_DOM = r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}'
RE_DOMAIN = re.compile(r'^(?=.{1,253}$)' + _DOM + r'$')
RE_EMAIL = re.compile(r'^[A-Za-z0-9._%+-]{1,64}@(?=.{1,253}$)' + _DOM + r'$', re.I)
RE_CTRL = re.compile(r'[\x00-\x1f\x7f]')
# contrôle C0/C1 + caractères invisibles / bidi (usurpation d'affichage)
RE_HIDDEN = re.compile('[\x00-\x1f\x7f-\x9f​-‏ -‮⁠-⁩﻿]')
RE_USER = re.compile(r'^[A-Za-z0-9._-]{2,40}$')
RE_PHONE = re.compile(r'^(?:\+|00)(\d{8,15})$')
_PHONE_SEP = re.compile(r'[\s.()-]')
RE_ETH = re.compile(r'^0x[0-9a-fA-F]{40}$')
RE_BECH32 = re.compile(r'^(?:bc1[02-9ac-hj-np-z]{11,71}|BC1[02-9AC-HJ-NP-Z]{11,71})$')  # shortcut: somme de contrôle bech32 non vérifiée
_B58 = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'


class EnrichError(Exception):
    """Erreur claire en français (jamais de clé API dedans)."""


def _is_ip(t):
    try:
        if '%' in t:  # identifiant de zone IPv6 : refusé
            return False
        ipaddress.ip_address(t)
        return True
    except ValueError:
        return False


def _e164(t):
    """'+33612345678' pour un numéro international (+ ou 00) ou français national (0X XX XX XX XX), sinon None."""
    s = _PHONE_SEP.sub('', t)
    if re.fullmatch(r'0[1-9]\d{8}', s):
        return '+33' + s[1:]
    m = RE_PHONE.match(s)
    return '+' + m.group(1) if m else None


def _is_btc_legacy(t):
    """Adresse Bitcoin P2PKH/P2SH (1… ou 3…) avec somme de contrôle Base58Check valide."""
    if not 26 <= len(t) <= 35 or t[0] not in '13':
        return False
    n = 0
    for c in t:
        i = _B58.find(c)
        if i < 0:
            return False
        n = n * 58 + i
    try:
        raw = n.to_bytes(25, 'big')
    except OverflowError:
        return False
    return raw[0] in (0, 5) and hashlib.sha256(hashlib.sha256(raw[:21]).digest()).digest()[:4] == raw[21:]


def _is_crypto(t):
    return bool(RE_ETH.match(t) or RE_BECH32.match(t)) or _is_btc_legacy(t)


# deux décimaux obligatoires : « 12 3 » ou « 1, 2 » restent du texte ordinaire
RE_COORDS = re.compile(r'^(-?\d{1,2}\.\d{1,10}) ?[,;]? ?(-?\d{1,3}\.\d{1,10})$')


def _coords(t):
    """(lat, lon) si le texte est une paire de coordonnées décimales valide (« 48.8584, 2.2945 »), sinon None."""
    m = RE_COORDS.match(t.strip())
    if not m:
        return None
    lat, lon = float(m.group(1)), float(m.group(2))
    return (lat, lon) if -90 <= lat <= 90 and -180 <= lon <= 180 else None


def kind_label(kind):
    """Libellé français d'un type détecté (kind_of) pour l'affichage."""
    return {'username': tr('pseudo'), 'address': tr('nom ou adresse'), 'ip': tr('adresse IP'), 'phone': tr('téléphone'),
            'domain': tr('domaine'), 'email': tr('e-mail'), 'url': tr('URL'),
            'crypto': tr('adresse crypto')}.get(kind, kind)

# type de cible (kind_of) -> type d'entité du graphe
ROOT_KIND = {'email': 'email', 'ip': 'ip', 'domain': 'domaine', 'url': 'url', 'address': 'adresse',
             'username': 'pseudo', 'phone': 'téléphone', 'crypto': 'crypto'}


def kind_of(target):
    t = str(target or '').strip()
    if RE_EMAIL.match(t):
        return 'email'
    if _is_ip(t):
        return 'ip'
    if _coords(t):  # avant le téléphone : « 0.0123 32.5678 » ressemble à un numéro une fois les points ôtés
        return 'address'
    if len(t) <= 60 and _e164(t):
        return 'phone'
    if re.fullmatch(r'\d+(?:\.\d+)+', t):  # IPv4 invalide (999.999.999.999, 1.2.3) : pas un pseudo
        return 'address'
    if RE_DOMAIN.match(t.lower().rstrip('.')):
        return 'domain'
    if re.match(r'^https?://[^\s\x00-\x1f]{1,2000}$', t, re.I):
        h = urllib.parse.urlparse(t).hostname or ''
        if _is_ip(h) or RE_DOMAIN.match(h):
            return 'url'
    if _is_crypto(t):
        return 'crypto'
    if RE_USER.match(t):
        return 'username'
    return 'address'


def _norm(target):
    """Valide et normalise la cible ; renvoie (valeur, type)."""
    t = str(target or '').strip()
    if not t or len(t) > 200 and kind_of(t) != 'url':
        raise EnrichError('Cible vide ou trop longue')
    if (t.startswith('-') and not _coords(t)) or RE_CTRL.search(t):  # latitude sud : « -33.86, 151.21 »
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
        if e.code == 403 and service == 'api.github.com':  # sans clé : 403 = limite de débit
            raise EnrichError('Limite de requêtes GitHub atteinte, réessaie plus tard') from None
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
    rows = (d if isinstance(d, list) else [])[1:]  # 1re ligne = en-têtes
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


# --- LeakCheck (API publique, sans clé : noms des fuites et types de données, jamais les données) ---
def leakcheck(target, key, fetch):
    d = _json(fetch, f'https://leakcheck.io/api/public?check={_q(target)}', {}, 'leakcheck.io') or {}
    if not d.get('success'):
        if str(d.get('error', '')).lower() == 'not found':
            return []
        raise EnrichError('LeakCheck : ' + _clean(d.get('error') or 'réponse inattendue', 120))
    types = ', '.join(_clean(f, 40) for f in (d.get('fields') or [])[:30])
    return [_f('fuite', _clean(s.get('name') or '?', 120), 'présent dans la fuite', 'possible', 'LeakCheck',
               f'{s.get("date") or "?"} ; types de données (toutes fuites confondues) : {types}')
            for s in (d.get('sources') or [])[:200]]


# --- EmailRep (clé gratuite requise : l'API sans clé est fermée) ---
def emailrep(target, key, fetch):
    d = _json(fetch, f'https://emailrep.io/{_q(target)}', {'Key': key}, 'emailrep.io', empty404=True)
    if not isinstance(d, dict) or d.get('status') == 'fail':
        return []
    s, det = 'EmailRep', d.get('details') or {}
    flags = ', '.join(k for k in ('data_breach', 'credentials_leaked', 'malicious_activity', 'spam', 'disposable')
                      if det.get(k))
    out = [_f('alerte', f'réputation {_clean(d.get("reputation"), 20) or "?"}', 'réputation de l\'email', 'possible', s,
              f'suspect : {"oui" if d.get("suspicious") else "non"} ; {d.get("references", 0)} référence(s)'
              + (f' ; {flags}' if flags else ''))]
    for prof in (det.get('profiles') or [])[:30]:
        out.append(_f('profil', _clean(prof, 60), 'compte sur ce service (EmailRep)', 'possible', s))
    for field, rel in (('first_seen', 'vu pour la première fois'), ('last_seen', 'vu pour la dernière fois')):
        v = _clean(det.get(field), 20)
        if v and v != 'never':
            out.append(_f('date', v, rel, 'possible', s))
    return out


# --- URLScan (recherche publique, sans clé) ---
def urlscan(target, key, fetch):
    d = _json(fetch, f'https://urlscan.io/api/v1/search/?q={_q("page.domain:" + target)}&size=20', {},
              'urlscan.io') or {}
    s, out, ips = 'URLScan', [], set()
    for r in (d.get('results') or [])[:20]:
        task, page = r.get('task') or {}, r.get('page') or {}
        url = _clean(page.get('url') or task.get('url'), 500)
        if url.lower().startswith(('http://', 'https://')):
            out.append(_f('url', url, 'page analysée (URLScan)', 'possible', s,
                          f'{_clean(task.get("time"), 10)} ; serveur {_clean(page.get("server"), 60) or "?"} ; '
                          f'{_clean(page.get("asnname"), 80)}'))
        ip = _clean(page.get('ip'), 45)
        if ip and ip not in ips and _is_ip(ip):
            ips.add(ip)
            out.append(_f('ip', ip, 'hébergé sur (URLScan)', 'possible', s))
    return out


# --- AlienVault OTX (menaces connues, sans clé) ---
def otx(target, key, fetch):
    kind = 'domain' if not _is_ip(target) else 'IPv6' if ':' in target else 'IPv4'
    d = _json(fetch, f'https://otx.alienvault.com/api/v1/indicators/{kind}/{_q(target)}/general', {},
              'otx.alienvault.com', empty404=True) or {}
    pulses = (d.get('pulse_info') or {}).get('pulses') or []
    return [_f('alerte', _clean(p.get('name'), 150) or '?', 'cité dans une alerte (OTX)', 'possible', 'AlienVault OTX',
               f'{_clean(p.get("created"), 10)} ; mots-clés : {", ".join(_clean(t, 30) for t in (p.get("tags") or [])[:8])}')
            for p in pulses[:30]]


# --- ipinfo (sans clé, quota limité) ---
def ipinfo(target, key, fetch):
    d = _json(fetch, f'https://ipinfo.io/{_q(target)}/json', {}, 'ipinfo.io') or {}
    if d.get('bogon'):
        return []
    s, out = 'ipinfo', []
    place = ', '.join(_clean(d.get(k), 80) for k in ('city', 'region') if d.get(k))
    for kind, v, rel in (('domaine', d.get('hostname'), 'nom d\'hôte'), ('adresse', place, 'situé à (approximatif)'),
                         ('pays', d.get('country'), 'situé en'), ('organisation', d.get('org'), 'appartient à'),
                         ('coordonnées', d.get('loc'), 'position approximative')):
        v = _clean(v, 120)
        if v:
            out.append(_f(kind, v, rel, 'possible', s))
    return out


# --- Gravatar (profil public lié à l'email, sans clé) ---
def gravatar(target, key, fetch):
    h = hashlib.sha256(target.strip().lower().encode()).hexdigest()
    d = _json(fetch, f'https://api.gravatar.com/v3/profiles/{h}', {}, 'api.gravatar.com', empty404=True)
    if not isinstance(d, dict) or not d.get('profile_url'):
        return []
    s = 'Gravatar'
    out = [_f('profil', _clean(d['profile_url'], 300), 'profil Gravatar', 'vérifié', s)]
    for field, kind, rel in (('display_name', 'nom', 'nom affiché'), ('location', 'adresse', 'localisation déclarée'),
                             ('company', 'organisation', 'entreprise déclarée'), ('job_title', 'autre', 'poste déclaré'),
                             ('avatar_url', 'url', 'photo de profil')):
        v = _clean(d.get(field), 300)
        if v:
            out.append(_f(kind, v, rel, 'possible', s, 'déclaré par la personne'))
    for a in (d.get('verified_accounts') or [])[:20]:
        u = _clean(a.get('url'), 300)
        if u.lower().startswith(('http://', 'https://')) and not a.get('is_hidden'):
            out.append(_f('profil', u, f'compte {_clean(a.get("service_label"), 30)} vérifié par Gravatar', 'possible', s))
    return out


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


def _clean(v, n=200):
    """Donnée collectée : jamais d'instruction, on borne et on retire les caractères de contrôle."""
    return RE_HIDDEN.sub(' ', str(v or '')).strip()[:n]


def _doh(name, rtype, fetch):
    """Réponses DoH Cloudflare du type demandé (liste de dicts {data, TTL})."""
    code = {'A': 1, 'NS': 2, 'PTR': 12, 'MX': 15, 'TXT': 16, 'AAAA': 28}[rtype]
    url = f'https://cloudflare-dns.com/dns-query?name={_q(name)}&type={rtype}'
    d = _json(fetch, url, {'accept': 'application/dns-json'}, 'cloudflare-dns.com')
    return [a for a in (d if isinstance(d, dict) else {}).get('Answer') or []
            if isinstance(a, dict) and a.get('type') == code]


def _txt(a):
    return re.sub(r'"\s*"', '', str(a.get('data', ''))).strip().strip('"')


# --- Email : DNS du domaine ---
DISPOSABLE = frozenset((
    'mailinator.com', 'guerrillamail.com', 'guerrillamail.net', 'grr.la', 'sharklasers.com', '10minutemail.com',
    'yopmail.com', 'tempmail.com', 'temp-mail.org', 'trashmail.com', 'throwawaymail.com', 'getnada.com',
    'maildrop.cc', 'dispostable.com', 'fakeinbox.com', 'mailnesia.com', 'mintemail.com', 'mohmal.com',
    'emailondeck.com', 'spamgourmet.com', 'moakt.com', 'burnermail.io'))


def email_dns(target, key, fetch):
    dom = target.rsplit('@', 1)[1].lower()
    src, out = 'DNS (Cloudflare DoH)', [_f('domaine', dom, 'domaine de', 'vérifié', "dérivé de l'adresse")]
    for a in _doh(dom, 'MX', fetch):
        out.append(_f('mx', _clean(str(a.get('data', '')).split(' ', 1)[-1]).rstrip('.'), 'serveur mail',
                      'vérifié', src, f'MX de {dom}'))
    spf = [_txt(a) for a in _doh(dom, 'TXT', fetch) if _txt(a).lower().startswith('v=spf1')]
    dmarc = [_txt(a) for a in _doh('_dmarc.' + dom, 'TXT', fetch) if _txt(a).upper().startswith('V=DMARC1')]
    for label, vals in (('SPF', spf), ('DMARC', dmarc)):
        for v in vals:
            out.append(_f('txt', _clean(v, 500), f'politique {label}', 'vérifié', src, label))
        if not vals:
            out.append(_f('txt', f'{label} absent', 'configuration mail', 'possible', src, f'aucun {label} pour {dom}'))
    if any(dom == d or dom.endswith('.' + d) for d in DISPOSABLE):
        out.append(_f('alerte', 'domaine jetable', 'type de domaine', 'possible', 'liste locale',
                      f'{dom} figure parmi les domaines jetables connus'))
    return out


# --- Username : GitHub ---
def github(target, key, fetch):
    if not re.fullmatch(r'[A-Za-z0-9-]{1,39}', target):  # identifiants GitHub : pas de requête sinon
        return []
    d = _json(fetch, f'https://api.github.com/users/{_q(target)}', {'accept': 'application/vnd.github+json'},
              'api.github.com', empty404=True)
    if not isinstance(d, dict):
        return []
    s = 'GitHub'
    out = [_f('profil', f'https://github.com/{_q(target)}', 'profil GitHub', 'possible', s)]
    for field, kind, rel in (('name', 'nom', 'nom affiché'), ('blog', 'url', 'site déclaré'),
                             ('location', 'adresse', 'localisation déclarée'),
                             ('company', 'organisation', 'entreprise déclarée'),
                             ('created_at', 'date', 'compte créé le')):
        v = _clean(d.get(field))
        if field == 'created_at':
            v = v[:10]
        if field == 'blog' and v and not v.lower().startswith(('http://', 'https://')):
            v = 'https://' + v
        if v:
            out.append(_f(kind, v, rel, 'possible', s, f'champ « {field} », déclaré par la personne'))
    return out


# --- Téléphone : hors ligne ---
_CC = {
    '1': 'États-Unis / Canada (+1)', '7': 'Russie / Kazakhstan', '20': 'Égypte', '27': 'Afrique du Sud',
    '30': 'Grèce', '31': 'Pays-Bas', '32': 'Belgique', '33': 'France', '34': 'Espagne', '36': 'Hongrie',
    '39': 'Italie', '40': 'Roumanie', '41': 'Suisse', '43': 'Autriche', '44': 'Royaume-Uni', '45': 'Danemark',
    '46': 'Suède', '47': 'Norvège', '48': 'Pologne', '49': 'Allemagne', '51': 'Pérou', '52': 'Mexique',
    '54': 'Argentine', '55': 'Brésil', '56': 'Chili', '57': 'Colombie', '58': 'Venezuela', '60': 'Malaisie',
    '61': 'Australie', '62': 'Indonésie', '63': 'Philippines', '64': 'Nouvelle-Zélande', '65': 'Singapour',
    '66': 'Thaïlande', '81': 'Japon', '82': 'Corée du Sud', '84': 'Viêt Nam', '86': 'Chine', '90': 'Turquie',
    '91': 'Inde', '92': 'Pakistan', '98': 'Iran', '212': 'Maroc', '213': 'Algérie', '216': 'Tunisie',
    '218': 'Libye', '221': 'Sénégal', '225': "Côte d'Ivoire", '233': 'Ghana', '234': 'Nigéria',
    '237': 'Cameroun', '243': 'RD Congo', '251': 'Éthiopie', '254': 'Kenya', '351': 'Portugal',
    '352': 'Luxembourg', '353': 'Irlande', '354': 'Islande', '358': 'Finlande', '359': 'Bulgarie',
    '380': 'Ukraine', '385': 'Croatie', '420': 'Tchéquie', '421': 'Slovaquie', '961': 'Liban',
    '962': 'Jordanie', '966': 'Arabie saoudite', '971': 'Émirats arabes unis', '972': 'Israël'}


def phone(target, key, fetch):
    e164 = _e164(target)
    s, out = 'analyse locale', [_f('téléphone', e164, 'format international (E.164)', 'vérifié', 'analyse locale',
                                   'normalisé hors ligne')]
    for n in (1, 2, 3):
        c = _CC.get(e164[1:1 + n])
        if c:
            out.append(_f('pays', c, 'indicatif pays', 'possible', s,
                          f'indicatif +{e164[1:1 + n]} ; type de ligne (mobile / fixe) et opérateur non '
                          'disponibles hors ligne ; un numéro peut avoir été porté vers un autre pays'))
            break
    return out


# --- IP : PTR et ASN ---
def ptr(target, key, fetch):
    name = ipaddress.ip_address(target).reverse_pointer
    return [_f('domaine', _clean(a.get('data')).rstrip('.').lower(), 'nom inverse (PTR)', 'vérifié',
               'DNS (Cloudflare DoH)', f'PTR, TTL {a.get("TTL", "?")}') for a in _doh(name, 'PTR', fetch)]


def asn(target, key, fetch):
    ip = ipaddress.ip_address(target)
    rp = ip.reverse_pointer
    q = rp[:-len('.in-addr.arpa')] + '.origin.asn.cymru.com' if ip.version == 4 \
        else rp[:-len('.ip6.arpa')] + '.origin6.asn.cymru.com'
    s, out = 'Team Cymru (DNS)', []
    for a in _doh(q, 'TXT', fetch)[:1]:
        p = [x.strip() for x in _txt(a).split('|')]
        num = (p[0].split() or [''])[0]
        if len(p) < 3 or not num.isdigit():
            continue
        out.append(_f('asn', 'AS' + num, "appartient à l'AS", 'vérifié', s))
        out.append(_f('préfixe', _clean(p[1], 60), 'annoncé dans le préfixe', 'vérifié', s))
        if p[2]:
            out.append(_f('pays', _clean(p[2], 10), "pays d'enregistrement de l'AS", 'possible', s))
        for b in _doh(f'AS{num}.asn.cymru.com', 'TXT', fetch)[:1]:
            nm = [x.strip() for x in _txt(b).split('|')]
            if len(nm) >= 5 and nm[4]:
                out.append(_f('organisation', _clean(nm[4]), "nom de l'AS", 'vérifié', s, 'AS' + num))
    return out


# --- Domaine : technologies web ---
class _SameHost(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        a = urllib.parse.urlparse(req.full_url).hostname or ''
        b = urllib.parse.urlparse(newurl).hostname or ''
        u = urllib.parse.urlparse(newurl)
        if u.scheme not in ('http', 'https') or u.port is not None or \
                a.removeprefix('www.') != b.removeprefix('www.'):  # shortcut: www.x == x, autre hôte refusé
            raise EnrichError('Redirection vers un autre hôte refusée')
        _public(b)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _public(host):
    """Refuse un hôte qui résout vers une IP non publique (localhost, LAN, lien local...) : pas de SSRF."""
    try:
        ips = {i[4][0].split('%')[0] for i in socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)}
    except (OSError, UnicodeError):
        raise EnrichError('Domaine introuvable') from None
    # shortcut: vérif avant connexion, le rebinding DNS reste possible ; épingler l'IP si besoin
    if not ips or not all(ipaddress.ip_address(i).is_global for i in ips):
        raise EnrichError('Le domaine résout vers une adresse privée ou locale : requête refusée')


def _page_fetch(url, headers):
    """GET borné (200 Ko) ; renvoie (en-têtes en minuscules, corps)."""
    _public(urllib.parse.urlparse(url).hostname or '')
    req = urllib.request.Request(url, headers={'User-Agent': UA, **headers})
    with urllib.request.build_opener(_SameHost).open(req, timeout=20) as r:
        return {k.lower(): v for k, v in r.headers.items()}, r.read(200_000)


def webtech(target, key, fetch):
    r = _get(fetch or _page_fetch, f'https://{target}/', {}, target)
    hdr, body = r if isinstance(r, tuple) else ({}, r)
    hdr = {str(k).lower(): v for k, v in hdr.items()}
    out = []
    for h, rel in (('server', 'serveur web'), ('x-powered-by', 'propulsé par')):
        if hdr.get(h):
            out.append(_f('technologie', _clean(hdr[h], 100), rel, 'possible', 'en-tête HTTP', h))
    html = bytes(body or b'')[:200_000].decode('utf-8', 'replace')
    for tag in re.findall(r'<meta\s[^>]{0,500}>', html, re.I)[:200]:
        n = re.search(r'name\s*=\s*["\']generator["\']', tag, re.I)
        c = re.search(r'content\s*=\s*"([^"]{1,200})"|content\s*=\s*\'([^\']{1,200})\'', tag, re.I)
        if n and c:
            out.append(_f('technologie', _clean(c.group(1) or c.group(2), 100), 'générateur du site', 'possible',
                          'balise meta', 'meta generator'))
    return out


# --- Domaine : identifiants Google Analytics / Tag Manager / AdSense (page actuelle + archives Wayback) ---
# un même identifiant sur deux sites = souvent le même propriétaire (méthode Bellingcat)
RE_TRACK = re.compile(r'\b(UA-\d{4,10}-\d{1,4}|G-[A-Z0-9]{8,12}|GTM-[A-Z0-9]{5,9}|(?:ca-)?pub-\d{12,20})\b')
TRACK_KIND = (('UA-', 'Google Analytics (Universal)'), ('G-', 'Google Analytics 4'), ('GTM-', 'Google Tag Manager'))
ANALYTICS_SNAPS = 3  # archives lues, réparties sur toute la période


def _track_ids(body):
    return set(RE_TRACK.findall(bytes(body or b'')[:2_000_000].decode('utf-8', 'replace')))


def analytics(target, key, fetch):
    seen, errors = {}, 0  # identifiant -> où il a été vu
    try:
        r = _get(fetch or _page_fetch, f'https://{target}/', {}, target)
        for i in _track_ids(r[1] if isinstance(r, tuple) else r):
            seen.setdefault(i, []).append('page actuelle')
    except EnrichError:
        errors += 1  # site hors ligne : les archives suffisent
    try:
        d = _json(fetch, f'https://web.archive.org/cdx/search/cdx?url={_q(target)}&output=json&fl=timestamp'
                         '&filter=statuscode:200&collapse=timestamp:4&limit=60', {}, 'web.archive.org') or []
    except EnrichError:
        d, errors = [], errors + 1
    stamps = [str(r[0]) for r in (d if isinstance(d, list) else [])[1:] if isinstance(r, list) and r and str(r[0]).isdigit()]  # 1re ligne = en-têtes
    if len(stamps) > ANALYTICS_SNAPS:
        stamps = [stamps[round(k * (len(stamps) - 1) / (ANALYTICS_SNAPS - 1))] for k in range(ANALYTICS_SNAPS)]
    def snap(ts):
        try:
            return _track_ids(_get(fetch, f'https://web.archive.org/web/{ts}id_/https://{target}/', {}, 'web.archive.org'))
        except EnrichError:
            return set()

    with ThreadPoolExecutor(ANALYTICS_SNAPS) as ex:  # une seule vague (~10 s par archive) : tient le délai de 60 s
        for ts, ids in zip(stamps, ex.map(snap, stamps)):
            for i in ids:
                seen.setdefault(i, []).append(f'archive {ts[:4]}')
    if errors == 2:
        raise EnrichError('Site et archives injoignables')
    out = []
    for i, where in sorted(seen.items()):
        kind = next((k for p, k in TRACK_KIND if i.startswith(p)), 'Google AdSense')
        out.append(_f('identifiant', i, 'identifiant de suivi du site', 'vérifié', 'Analytics (page et Wayback)',
                      f'{kind} ; vu : {", ".join(dict.fromkeys(where))}'))
    if out:
        out.append(_f('url', f'https://builtwith.com/relationships/{target}', 'sites liés par ces identifiants',
                      'possible', 'BuiltWith (lien à ouvrir)'))
    return out


# --- Liens pré-remplis : aucune requête, l'utilisateur ouvre ceux qu'il veut (formats vérifiés le 2026-12-09) ---
def links(target, key, fetch):
    t, k = _norm(target)
    out = []

    def add(url, rel, src):
        out.append(_f('url', url, rel, 'possible', src, 'lien à ouvrir'))

    if k == 'crypto' and RE_ETH.match(t):
        add(f'https://etherscan.io/address/{t}', 'explorateur de la blockchain', 'Etherscan')
    elif k == 'crypto':
        add(f'https://mempool.space/address/{t}', 'explorateur de la blockchain', 'mempool.space')
        add(f'https://blockpath.com/search/addr?q={t}', 'graphe des transactions', 'Blockpath')
    elif k == 'ip':
        add(f'https://bgp.he.net/ip/{_q(t)}', 'réseau, AS et préfixes', 'bgp.he.net')
    elif k == 'domain':
        add(f'https://bgp.he.net/dns/{t}', 'IP, réseau et AS du domaine', 'bgp.he.net')
        add(f'https://sitereport.netcraft.com/?url=https://{t}', 'hébergeur, historique, technologies', 'Netcraft')
    elif _coords(t):
        y, x = _coords(t)
        lat, lon = f'{y:.6f}', f'{x:.6f}'  # jamais « 5e-05 » : notation décimale pour tous les sites
        d = 0.05  # demi-côté de la vue Worldview, en degrés (~5 km), bornée aux limites du globe
        box = (max(-180, x - d), max(-90, y - d), min(180, x + d), min(90, y + d))
        add(f'https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={lat},{lon}', 'vue au sol', 'Google Street View')
        add(f'https://earth.google.com/web/@{lat},{lon},0a,1000d,35y,0h,0t,0r', 'vue 3D, imagerie historique',
            'Google Earth')
        add(f'https://browser.dataspace.copernicus.eu/?zoom=14&lat={lat}&lng={lon}', 'images satellite Sentinel datées',
            'Copernicus Browser')
        add('https://worldview.earthdata.nasa.gov/?v=' + ','.join(f'{v:.4f}' for v in box),
            'images satellite quotidiennes', 'NASA Worldview')
        add(f'https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=17/{lat}/{lon}', 'carte', 'OpenStreetMap')
    return out


# --- Shodan InternetDB (sans clé : ports, CPE, failles connues ; données Shodan mises à jour chaque semaine) ---
def internetdb(target, key, fetch):
    d = _json(fetch, f'https://internetdb.shodan.io/{_q(target)}', {}, 'internetdb.shodan.io', empty404=True)
    if not isinstance(d, dict):
        return []
    s = 'Shodan InternetDB'
    out = [_f('port', p, 'port ouvert (InternetDB)', 'possible', s) for p in sorted(d.get('ports') or [])[:100]]
    out += [_f('alerte', _clean(v, 30), 'faille connue (CVE)', 'possible', s) for v in (d.get('vulns') or [])[:100]]
    out += [_f('service', _clean(c, 120), 'logiciel détecté (CPE)', 'possible', s) for c in (d.get('cpes') or [])[:50]]
    out += [_f('domaine', _clean(h, 253), 'nom d\'hôte', 'possible', s) for h in (d.get('hostnames') or [])[:50]]
    if d.get('tags'):
        out.append(_f('alerte', ', '.join(_clean(t, 30) for t in d['tags'][:10]), 'étiquettes Shodan', 'possible', s))
    return out


# --- Hudson Rock Cavalier (sans clé : machines infectées par un infostealer ; données masquées par le service) ---
def hudsonrock(target, key, fetch):
    by = 'email' if '@' in target else 'username'
    url = f'https://cavalier.hudsonrock.com/api/json/v2/osint-tools/search-by-{by}?{by}={_q(target)}'
    d = _json(fetch, url, {}, 'cavalier.hudsonrock.com', empty404=True)
    if not isinstance(d, dict):
        return []
    s, out = 'Hudson Rock', []
    for st in (d.get('stealers') or [])[:50]:
        date = _clean(st.get('date_compromised'), 10) or '?'
        out.append(_f('fuite', f'infostealer {date}', 'machine infectée liée à la cible', 'possible', s,
                      f'OS : {_clean(st.get("operating_system"), 80) or "?"} ; '
                      f'{st.get("total_user_services", 0)} identifiant(s) perso, '
                      f'{st.get("total_corporate_services", 0)} pro ; IP (masquée) : {_clean(st.get("ip"), 40) or "?"}'))
    return out


# --- Crypto : solde et activité d'une adresse BTC / ETH (BlockCypher, sans clé, quota limité) ---
def _amount(v, decimals):
    try:
        return format((decimal.Decimal(int(v)).scaleb(-decimals)).normalize(), 'f')
    except (TypeError, ValueError, decimal.InvalidOperation):
        return '?'


def crypto(target, key, fetch):
    chain, unit, dec = ('eth', 'ETH', 18) if RE_ETH.match(target) else ('btc', 'BTC', 8)
    d = _json(fetch, f'https://api.blockcypher.com/v1/{chain}/main/addrs/{_q(target)}/balance', {},
              'api.blockcypher.com', empty404=True)
    if not isinstance(d, dict) or not d.get('final_n_tx'):
        return []  # adresse inconnue ou jamais utilisée
    return [_f('solde', f'{_amount(d.get("final_balance"), dec)} {unit}', 'solde actuel', 'vérifié', 'BlockCypher',
               f'{d.get("final_n_tx")} transaction(s) ; reçu au total {_amount(d.get("total_received"), dec)} {unit} ; '
               f'envoyé au total {_amount(d.get("total_sent"), dec)} {unit}')]


def _obj(v):
    return v if isinstance(v, dict) else {}


def _objs(v):
    """Éléments dict d'une liste JSON (une API qui change de forme ne fait pas planter le module)."""
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


# --- IP : 2e source géo / opérateur (ipwho.is, sans clé) ---
def ipwhois(target, key, fetch):
    d = _obj(_json(fetch, f'https://ipwho.is/{_q(target)}', {}, 'ipwho.is'))
    if not d.get('success'):
        return []  # IP privée ou réservée
    c, s, out = _obj(d.get('connection')), 'ipwho.is', []
    place = ', '.join(_clean(d.get(k), 80) for k in ('city', 'region', 'country') if d.get(k))
    lat, lon = d.get('latitude'), d.get('longitude')
    rows = [('adresse', place, 'situé à (approximatif)'),
            ('coordonnées', f'{lat},{lon}' if isinstance(lat, (int, float)) and isinstance(lon, (int, float)) else '',
             'position approximative'),
            ('organisation', c.get('isp'), "fournisseur d'accès"),
            ('asn', f'AS{c["asn"]}' if str(c.get('asn', '')).isdigit() else '', "appartient à l'AS"),
            ('domaine', c.get('domain'), "domaine de l'opérateur")]
    if c.get('org') and c.get('org') != c.get('isp'):
        rows.append(('organisation', c['org'], 'organisation déclarée'))
    for kind, v, rel in rows:
        v = _clean(v, 120)
        if v and (kind != 'domaine' or RE_DOMAIN.match(v.lower())):
            out.append(_f(kind, v.lower() if kind == 'domaine' else v, rel, 'possible', s))
    return out


# --- IP : opérateur réel de l'AS (Team Cymru pour l'ASN, puis PeeringDB) ---
def peeringdb(target, key, fetch):
    num = next((f['value'][2:] for f in asn(target, key, fetch) if f['kind'] == 'asn'), '')
    if not num.isdigit():
        return []
    d = _obj(_json(fetch, f'https://www.peeringdb.com/api/net?asn={num}', {}, 'peeringdb.com'))
    out, s = [], 'PeeringDB'
    for n in _objs(d.get('data'))[:1]:
        name = _clean(n.get('name'), 120)
        if name:
            out.append(_f('organisation', name, "opérateur de l'AS", 'vérifié', s,
                          f'AS{num} ; type : {_clean(n.get("info_type"), 40) or "?"} ; '
                          f'portée : {_clean(n.get("info_scope"), 40) or "?"}'))
        web = _clean(n.get('website'), 300)
        if web.lower().startswith(('http://', 'https://')):
            out.append(_f('url', web, "site de l'opérateur", 'vérifié', s, f'AS{num}'))
    return out


# --- IP : relais Tor (Onionoo, Tor Project ; relais vus ces 7 derniers jours) ---
def _ip_eq(a, ip):
    try:
        return ipaddress.ip_address(str(a).strip('[]')) == ip
    except ValueError:
        return False


def torrelay(target, key, fetch):
    ip = ipaddress.ip_address(target)
    q = f'[{target}]' if ip.version == 6 else target
    d = _json(fetch, f'https://onionoo.torproject.org/details?search={_q(q)}'
                     '&fields=nickname,or_addresses,exit_addresses,first_seen,last_seen,running,flags',
              {}, 'onionoo.torproject.org')
    d = _obj(d)
    out = []
    for r in _objs(d.get('relays'))[:200]:  # la recherche Onionoo est un préfixe : on garde l'IP exacte
        addrs = [a.rsplit(':', 1)[0] for a in r.get('or_addresses') or []] + list(r.get('exit_addresses') or [])
        if not any(_ip_eq(a, ip) for a in addrs):
            continue
        flags = r.get('flags') or []
        out.append(_f('service', f'relais Tor {_clean(r.get("nickname"), 40) or "?"}',
                      'nœud de sortie Tor' if 'Exit' in flags else 'relais Tor', 'vérifié', 'Tor Project (Onionoo)',
                      f'vu du {_clean(r.get("first_seen"), 10)} au {_clean(r.get("last_seen"), 10)} ; '
                      f'{"actif" if r.get("running") else "inactif"} ; {", ".join(_clean(x, 20) for x in flags[:8])}'))
    return out


# --- Domaine : typosquatting (variantes dnstwister, puis résolution DNS de chacune) ---
TYPO_MAX = 150  # shortcut: ~300 variantes proposées, on résout les 150 plus probables ; dnstwist local si besoin de tout
# variantes les plus utilisées en hameçonnage d'abord ; homoglyphes et bitsquatting en dernier
TYPO_ORDER = ('Common TLDs', 'Omission', 'Transposition', 'Repetition', 'Hyphenation', 'Vowel swap', 'Replacement',
              'Addition', 'Insertion', 'Subdomain', 'Various', 'Bitsquatting', 'Homoglyph')


def typosquat(target, key, fetch):
    d = _json(fetch, f'https://dnstwister.report/api/fuzz/{target.encode().hex()}', {}, 'dnstwister.report') or {}
    cands = {}
    for x in _objs(_obj(d).get('fuzzy_domains')):
        name = _clean(x.get('domain'), 253).lower()
        if x.get('fuzzer') != 'Original' and name != target and RE_DOMAIN.match(name):
            cands.setdefault(name, _clean(x.get('fuzzer'), 40) or '?')
    rank = {f: i for i, f in enumerate(TYPO_ORDER)}
    todo = sorted(cands.items(), key=lambda c: rank.get(c[1], len(rank)))[:TYPO_MAX]

    def resolve(name):
        try:
            return [_clean(a.get('data'), 45) for a in _doh(name, 'A', fetch)]
        except EnrichError:
            return None

    names = [n for n, _ in todo]
    with ThreadPoolExecutor(4) as ex:  # 4 requêtes DNS à la fois : ~4 fois plus rapide, reste raisonnable
        res = list(ex.map(resolve, names[:4]))
        if names and all(r is None for r in res):  # DNS bloqué : on s'arrête là au lieu de 150 délais de 20 s
            raise EnrichError('Service injoignable : cloudflare-dns.com')
        res += list(ex.map(resolve, names[4:]))
    return [_f('domaine', name, 'domaine voisin enregistré (typosquatting)', 'possible', 'dnstwister + DNS',
               f'{fuzzer} ; résout vers {ips[0]}') for (name, fuzzer), ips in zip(todo, res) if ips]


# --- Domaine : pages archivées par Common Crawl (dernier index mensuel) ---
def commoncrawl(target, key, fetch):
    cols = _json(fetch, 'https://index.commoncrawl.org/collinfo.json', {}, 'index.commoncrawl.org')
    api = next((c['cdx-api'] for c in cols or [] if isinstance(c, dict)
                and str(c.get('cdx-api', '')).startswith('https://index.commoncrawl.org/')), None)
    if not api:
        raise EnrichError('Réponse invalide (index.commoncrawl.org)')
    url = f'{api}?url={_q("*." + target)}&output=json&limit=300&fl=url,timestamp,status'
    try:
        raw = _get(fetch, url, {}, 'index.commoncrawl.org', empty404=True)  # 404 = aucune capture
    except EnrichError as e:
        if 'HTTP 50' not in str(e):
            raise
        raw = _get(fetch, url, {}, 'index.commoncrawl.org', empty404=True)  # index souvent surchargé : un 2e essai
    out, seen = [], set()
    for line in (raw or b'').decode('utf-8', 'replace').splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        u = _clean(r.get('url') if isinstance(r, dict) else '', 500)
        if u.lower().startswith(('http://', 'https://')) and u not in seen and len(out) < 50:
            seen.add(u)
            out.append(_f('url', u, 'page archivée (Common Crawl)', 'vérifié', 'Common Crawl',
                          f'{_clean(r.get("timestamp"), 8)} ; HTTP {_clean(r.get("status"), 3)} ; {api.split("/")[-1]}'))
    return out


# --- Domaine : victime annoncée par un groupe ransomware (RansomLook) ---
def ransomlook(target, key, fetch):
    d = _json(fetch, f'https://www.ransomlook.io/api/search?q={_q(target)}', {}, 'ransomlook.io') or {}
    out = []
    for p in _objs(_obj(d).get('posts')):
        title = _clean(p.get('post_title'), 200)
        # la recherche est plein texte : on ne garde que les annonces dont le titre (ou le début) nomme le domaine
        if target not in title.lower() and not _clean(p.get('description'), 300).lower().startswith(target):
            continue
        out.append(_f('alerte', title, 'victime annoncée par un groupe ransomware', 'possible', 'RansomLook',
                      f'{_clean(p.get("discovered"), 10)} ; groupe : {_clean(p.get("group_name"), 60) or "?"}'))
        if len(out) >= 20:
            break
    return out


# --- Domaine / IP : signalé comme malveillant sur Twitter/X ce mois-ci (TweetFeed) ---
def tweetfeed(target, key, fetch):
    typ = 'ip' if _is_ip(target) else 'domain'
    d = _json(fetch, f'https://api.tweetfeed.live/v1/month/{typ}', {}, 'api.tweetfeed.live')
    out = []
    for x in d if isinstance(d, list) else []:
        v = str(x.get('value', '') if isinstance(x, dict) else '').lower()
        if v == target or (typ == 'domain' and v.endswith('.' + target)):
            out.append(_f('alerte', _clean(v, 253), 'signalé comme malveillant (Twitter/X)', 'possible', 'TweetFeed',
                          f'{_clean(x.get("date"), 10)} ; {" ".join(_clean(t, 30) for t in (x.get("tags") or [])[:6])} ; '
                          f'par @{_clean(x.get("user"), 40)}'))
            if len(out) >= 30:
                break
    return out


# --- Service caché .onion : déjà vu par AIL (CIRCL) ? ---
def onion(target, key, fetch):
    d = _json(fetch, f'https://onion.ail-project.org/api/lookup/{_q(target)}', {}, 'onion.ail-project.org',
              empty404=True)
    if not isinstance(d, dict) or d.get('error'):
        return []
    s = 'AIL onion-lookup'
    out = [_f('date', _clean(d.get(k), 10), rel, 'vérifié', s) for k, rel in
           (('first_seen', 'vu pour la première fois (AIL)'), ('last_seen', 'vu pour la dernière fois (AIL)')) if d.get(k)]
    out += [_f('titre', _clean(t, 150), 'titre de page', 'vérifié', s) for t in (d.get('titles') or [])[:10]]
    tags = [_clean(t, 60).replace('infoleak:automatic-detection=', '').strip('"') for t in (d.get('tags') or [])[:10]]
    if tags:
        out.append(_f('alerte', ', '.join(tags), 'contenus détectés (AIL)', 'possible', s))
    return out


# --- Lien YouTube : copies archivées de la vidéo, même supprimée (Find YouTube Video) ---
RE_YT = re.compile(r'^https?://(?:(?:www\.|m\.)?youtube\.com/(?:watch\?(?:[^#]*&)?v=|shorts/|embed/|live/)|youtu\.be/)'
                   r'([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])', re.I)


def _yt_id(t):
    m = RE_YT.match(t)
    return m.group(1) if m else None


def ytarchive(target, key, fetch):
    vid = _yt_id(target)
    d = _json(fetch, f'https://findyoutubevideo.thetechrobo.ca/api/v5/{vid}', {}, 'findyoutubevideo.thetechrobo.ca')
    out = []
    for k in (d.get('keys') if isinstance(d, dict) else None) or []:
        if not isinstance(k, dict) or not k.get('archived'):
            continue
        for a in (k.get('available') or [])[:1]:
            u = str(a.get('url') or '') if isinstance(a, dict) else ''
            host = (urllib.parse.urlparse(u).hostname or '').lower()
            # lien long = flux vidéo brut, discord = simple invitation : rien à consulter
            if u.lower().startswith(('http://', 'https://')) and len(u) <= 500 and host != 'discord.gg':
                yt = host in ('youtu.be', 'youtube.com', 'www.youtube.com')
                out.append(_f('url', _clean(u, 500), 'vidéo encore en ligne' if yt else 'copie de la vidéo', 'vérifié',
                              'Find YouTube Video', _clean(k.get('name'), 60)))
    return out


# --- Nom : entreprises françaises (API Recherche d'entreprises, data.gouv, sans clé) ---
def entreprise(target, key, fetch):
    d = _json(fetch, f'https://recherche-entreprises.api.gouv.fr/search?q={_q(target)}&per_page=5', {},
              'recherche-entreprises.api.gouv.fr') or {}
    s, out = "Recherche d'entreprises (data.gouv)", []
    for r in _objs(_obj(d).get('results')):
        nom = _clean(r.get('nom_complet'), 150)
        if not nom:
            continue
        etat = 'cessée' if r.get('etat_administratif') == 'C' else 'active'
        out.append(_f('organisation', nom, 'entreprise au nom proche (registre FR)', 'possible', s,
                      f'SIREN {_clean(r.get("siren"), 9)} ; créée le {_clean(r.get("date_creation"), 10) or "?"} ; '
                      f'{etat} ; activité {_clean(r.get("activite_principale"), 10) or "?"}'))
        adr = _clean(_obj(r.get('siege')).get('adresse'), 200)
        if adr:
            out.append(_f('adresse', adr, f'siège de {nom}', 'vérifié', s))
        for p in _objs(r.get('dirigeants'))[:5]:  # nom et rôle seulement : pas la date de naissance
            if p.get('type_dirigeant') == 'personne physique':
                who = _clean(f'{p.get("prenoms") or ""} {p.get("nom") or ""}', 120)
                if who:
                    out.append(_f('nom', who, f'dirigeant de {nom}', 'vérifié', s, _clean(p.get('qualite'), 60)))
            elif p.get('denomination'):
                out.append(_f('organisation', _clean(p['denomination'], 150), f'dirigeant (société) de {nom}',
                              'vérifié', s, _clean(p.get('qualite'), 60)))
    return out


def _holehe_scan(email, timeout=10):
    """Lance les modules holehe (Tools/holehe) comme sa CLI, sans les 4 modules à récupération de mot de passe (-NP)."""
    try:
        import httpx
        import trio
        from holehe.core import get_functions, import_submodules, launch_module
    except ImportError:
        raise EnrichError('holehe non installé (page Outils)') from None
    no_reset = type('Args', (), {'nopasswordrecovery': True})()
    sites, out = get_functions(import_submodules('holehe.modules'), no_reset), []

    async def main():
        client = httpx.AsyncClient(timeout=timeout)
        try:
            async with trio.open_nursery() as n:
                for site in sites:
                    n.start_soon(launch_module, site, email, client, out)
        finally:
            await client.aclose()

    trio.run(main)
    return out


def accounts(target, key, fetch):
    """Sites où l'email a un compte (holehe : formulaires d'inscription / connexion, sans alerter la cible)."""
    res = _holehe_scan(target)
    out = [_f('profil', _clean(r.get('domain'), 120), 'compte inscrit avec cet email', 'possible', 'holehe',
              '; '.join(f'{k} : {_clean(r[k], 80)}' for k in ('emailrecovery', 'phoneNumber') if r.get(k)))
           for r in res if r.get('exists') and r.get('domain')]
    blocked = sum(1 for r in res if r.get('rateLimit') or r.get('error'))
    if not out and res and blocked * 2 > len(res):  # « rien trouvé » serait trompeur : la plupart des sites ont refusé
        raise EnrichError(f'{blocked} sites sur {len(res)} ont bloqué la vérification, réessaie plus tard')
    return out


def service_of(name, target=None):
    """Service affiché dans la confirmation ; pour webtech : le domaine cible lui-même."""
    if name in ('webtech', 'analytics') and target:
        try:
            return _norm(target)[0] + (' + web.archive.org' if name == 'analytics' else '')
        except EnrichError:
            pass
    return MODULES[name]['service']


def derive(findings, target):
    """Liens évidents entre catégories (email->domaine, url->hôte). Renvoie les nouveaux findings, sans doublon."""
    have = {(f['kind'], f['value']) for f in findings}
    out = []

    def add(kind, value, rel):
        if (kind, value) not in have and value:
            have.add((kind, value))
            out.append(_f(kind, value, rel, 'vérifié', 'dérivé'))

    try:
        t, k = _norm(target)
    except EnrichError:
        t, k = '', ''
    if k == 'email':
        add('domaine', t.rsplit('@', 1)[1].lower(), 'domaine de')
    urls = ([t] if k == 'url' else []) + [f['value'] for f in findings
                                          if f['kind'] == 'url' and f['source'] != 'Wayback Machine']
    for u in urls:
        try:
            h = urllib.parse.urlparse(u).hostname or ''
        except ValueError:
            continue
        add('ip' if _is_ip(h) else 'domaine', h.lower(), "hôte de l'URL")
    return out


def ips_for_asn(findings, limit=3):
    """IP trouvées (DNS A/AAAA) que l'utilisateur peut ensuite passer aux modules ptr / asn."""
    return [f['value'] for f in findings if f['kind'] == 'ip' and _is_ip(f['value'])][:limit]


def pivots(findings, target, limit=5):
    """Valeurs trouvées qui peuvent être cherchées à leur tour (« chercher aussi », comme OSINT Industries).
    Jamais lancées seules : l'utilisateur clique, choisit les modules et confirme l'envoi."""
    try:
        seen = {_norm(target)[0]}
    except EnrichError:
        seen = set()
    out = []
    for f in findings:
        v = f['value']
        if f['kind'] not in ('ip', 'domaine', 'pseudo', 'email') or len(out) >= limit:
            continue
        try:
            n = _norm(v)[0]
        except EnrichError:
            continue
        if n not in seen and modules_for(v):
            seen.add(n)
            out.append(v)
    return out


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
    'leakcheck': {'label': 'Fuites de données (LeakCheck, public)', 'inputs': ('email', 'username'), 'key': None,
                  'service': 'leakcheck.io', 'fn': leakcheck},
    'emailrep': {'label': 'Réputation de l\'email (EmailRep)', 'inputs': ('email',), 'key': ('emailrep', 'api_key'),
                 'service': 'emailrep.io', 'fn': emailrep},
    'gravatar': {'label': 'Profil Gravatar', 'inputs': ('email',), 'key': None,
                 'service': 'api.gravatar.com', 'fn': gravatar},
    'urlscan': {'label': 'Analyses publiques du site (URLScan)', 'inputs': ('domain',), 'key': None,
                'service': 'urlscan.io', 'fn': urlscan},
    'otx': {'label': 'Menaces connues (AlienVault OTX)', 'inputs': ('domain', 'ip'), 'key': None,
            'service': 'otx.alienvault.com', 'fn': otx},
    'ipinfo': {'label': 'Localisation et opérateur de l\'IP (ipinfo)', 'inputs': ('ip',), 'key': None,
               'service': 'ipinfo.io', 'fn': ipinfo},
    'shodan': {'label': 'Shodan (ports exposés connus, sans scan)', 'inputs': ('ip',), 'key': ('shodan', 'api_key'),
               'service': 'api.shodan.io', 'fn': shodan},
    'nominatim': {'label': 'Adresse -> coordonnées (OpenStreetMap)', 'inputs': ('address', 'username'), 'key': None,
                  'service': 'nominatim.openstreetmap.org', 'fn': nominatim},
    'email_dns': {'label': "DNS du domaine de l'email (MX, SPF, DMARC, jetable)", 'inputs': ('email',),
                  'key': None, 'service': 'cloudflare-dns.com', 'fn': email_dns},
    'github': {'label': 'Profil GitHub public', 'inputs': ('username',), 'key': None,
               'service': 'api.github.com', 'fn': github},
    'phone': {'label': 'Numéro : format et pays (hors ligne)', 'inputs': ('phone',), 'key': None,
              'service': 'aucun (hors ligne)', 'fn': phone},
    'ptr': {'label': 'DNS inverse (PTR)', 'inputs': ('ip',), 'key': None,
            'service': 'cloudflare-dns.com', 'fn': ptr},
    'asn': {'label': 'ASN, préfixe et pays (Team Cymru via DNS)', 'inputs': ('ip',), 'key': None,
            'service': 'cloudflare-dns.com', 'fn': asn},
    'webtech': {'label': 'Technologies web (GET sur le site)', 'inputs': ('domain',), 'key': None,
                'service': 'le domaine cible', 'fn': webtech},
    'internetdb': {'label': 'Ports et failles connus (Shodan InternetDB, sans clé)', 'inputs': ('ip',), 'key': None,
                   'service': 'internetdb.shodan.io', 'fn': internetdb},
    'hudsonrock': {'label': 'Infostealers : machine infectée liée ? (Hudson Rock)', 'inputs': ('email', 'username'),
                   'key': None, 'service': 'cavalier.hudsonrock.com', 'fn': hudsonrock},
    'accounts': {'label': 'Comptes liés à l\'email (holehe, ~120 sites)', 'inputs': ('email',), 'key': None,
                 'service': 'environ 120 sites (holehe)', 'fn': accounts},
    'crypto': {'label': 'Adresse crypto : solde et transactions (BlockCypher)', 'inputs': ('crypto',), 'key': None,
               'service': 'api.blockcypher.com', 'fn': crypto},
    'ipwhois': {'label': "Localisation et opérateur de l'IP, 2e source (ipwho.is)", 'inputs': ('ip',), 'key': None,
                'service': 'ipwho.is', 'fn': ipwhois},
    'peeringdb': {'label': "Opérateur réel de l'AS (PeeringDB)", 'inputs': ('ip',), 'key': None,
                  'service': 'peeringdb.com', 'fn': peeringdb},
    'torrelay': {'label': 'Relais Tor ? (Tor Project, 7 derniers jours)', 'inputs': ('ip',), 'key': None,
                 'service': 'onionoo.torproject.org', 'fn': torrelay},
    'typosquat': {'label': 'Domaines voisins enregistrés (typosquatting, dnstwister)', 'inputs': ('domain',),
                  'key': None, 'service': 'dnstwister.report', 'fn': typosquat,
                  'when': lambda t: not t.endswith('.onion')},
    'commoncrawl': {'label': 'Archives Common Crawl (dernier mois)', 'inputs': ('domain',), 'key': None,
                    'service': 'index.commoncrawl.org', 'fn': commoncrawl, 'when': lambda t: not t.endswith('.onion')},
    'ransomlook': {'label': 'Victime de ransomware annoncée ? (RansomLook)', 'inputs': ('domain',), 'key': None,
                   'service': 'ransomlook.io', 'fn': ransomlook, 'when': lambda t: not t.endswith('.onion')},
    'tweetfeed': {'label': 'Signalé malveillant sur X ce mois-ci (TweetFeed)', 'inputs': ('domain', 'ip'),
                  'key': None, 'service': 'api.tweetfeed.live', 'fn': tweetfeed},
    'onion': {'label': 'Service .onion connu ? (AIL, CIRCL)', 'inputs': ('domain',), 'key': None,
              'service': 'onion.ail-project.org', 'fn': onion, 'when': lambda t: t.endswith('.onion')},
    'analytics': {'label': 'Identifiants Google Analytics / AdSense (page + archives)', 'inputs': ('domain',),
                  'key': None, 'service': 'le domaine cible + web.archive.org', 'fn': analytics,  # verrou propre : avec wayback, dépasserait 60 s
                  'when': lambda t: not t.endswith('.onion')},
    'ytarchive': {'label': 'Vidéo YouTube : copies archivées, même supprimée', 'inputs': ('url',), 'key': None,
                  'service': 'findyoutubevideo.thetechrobo.ca', 'fn': ytarchive, 'when': lambda t: bool(_yt_id(t))},
    'entreprise': {'label': 'Entreprises françaises (SIREN, siège, dirigeants)', 'inputs': ('address', 'username'),
                   'key': None, 'service': 'recherche-entreprises.api.gouv.fr', 'fn': entreprise,
                   'when': lambda t: not _coords(t)},
    'liens': {'label': 'Liens à ouvrir (explorateurs, cartes et satellites, BGP)',
              'inputs': ('crypto', 'ip', 'domain', 'address'), 'key': None, 'service': 'aucun (liens seulement)',
              'fn': links, 'when': lambda t: _norm(t)[1] != 'address' or bool(_coords(t))},
}


def _applies(m, target):
    """Le module accepte-t-il cette cible ? (type, puis filtre 'when' facultatif : .onion, lien YouTube...)"""
    try:
        t, k = _norm(target)
    except EnrichError:
        return False
    return k in m['inputs'] and m.get('when', lambda _: True)(t)


def modules_for(target):
    return [n for n, m in MODULES.items() if _applies(m, target)]


def run(name, target, key=None, fetch=None):
    m = MODULES.get(name)
    if not m:
        raise EnrichError(f'Module inconnu : {name}')
    t, k = _norm(target)
    if not _applies(m, t):
        raise EnrichError(f'Ce module ne s\'applique pas à cette cible ({k})')
    if m['key']:
        if not key:
            raise EnrichError(f'Clé API {m["key"][0]} manquante : à renseigner dans Paramètres')
        if RE_CTRL.search(key) or ' ' in key:
            raise EnrichError('Clé API invalide')
    return m['fn'](t, key, fetch)


CACHE_TTL = 24 * 3600  # une réponse d'API publique reste valable une journée


def run_cached(name, target, key=None, cache=None, ttl=CACHE_TTL):
    """run() avec un cache SQLite (fichier cache) : même module et même cible en moins de ttl secondes,
    pas de nouvelle requête. Modules à clé jamais mis en cache. Retourne (résultats, vrai si tirés du cache)."""
    if not cache or MODULES.get(name, {}).get('key'):
        return run(name, target, key), False
    t = _norm(target)[0]
    try:
        con = sqlite3.connect(cache, timeout=5)
        con.execute('CREATE TABLE IF NOT EXISTS enrich_cache (module TEXT, target TEXT, ts REAL, data TEXT, '
                    'PRIMARY KEY (module, target))')
        row = con.execute('SELECT ts, data FROM enrich_cache WHERE module=? AND target=?', (name, t)).fetchone()
    except sqlite3.Error:  # cache illisible : on interroge le service, sans bloquer
        return run(name, target, key), False
    try:
        if row and time.time() - row[0] < ttl:
            return json.loads(row[1]), True
        found = run(name, target, key)
        with con:
            con.execute('INSERT OR REPLACE INTO enrich_cache VALUES (?,?,?,?)', (name, t, time.time(), json.dumps(found)))
        return found, False
    finally:
        con.close()


TIMEOUT = 'Délai dépassé'
DEADLINE = 60  # secondes pour l'ensemble d'un lancement (OSINT Industries : 55 s)


def run_many(names, target, keys=None, cache=None, workers=8, deadline=DEADLINE):
    """Lance les modules en parallèle et rend (module, résultats, depuis_cache, erreur) dans l'ordre d'arrivée.
    Un seul appel à la fois par service ; passé `deadline` secondes, les modules pas finis rendent TIMEOUT."""
    keys = keys or {}
    locks = {MODULES[n]['service']: threading.Lock() for n in names}

    def one(n):
        with locks[MODULES[n]['service']]:  # jamais deux requêtes simultanées vers le même service
            return run_cached(n, target, keys.get(n), cache=cache)

    pool = ThreadPoolExecutor(max_workers=workers)
    futs = {pool.submit(one, n): n for n in names}
    left, end = set(futs), time.monotonic() + deadline
    try:
        while left:
            done, left = wait(left, timeout=max(0, end - time.monotonic()), return_when=FIRST_COMPLETED)
            if not done:
                break
            for fu in done:
                try:
                    found, cached = fu.result()
                    yield futs[fu], found, cached, None
                except Exception as e:  # EnrichError ou autre : le module suivant continue
                    yield futs[fu], None, False, str(e)
        for n in [n for n in names if any(futs[fu] == n for fu in left)]:
            yield n, None, False, TIMEOUT
    finally:
        pool.shutdown(wait=False, cancel_futures=True)  # les appels en cours finissent seuls (timeout HTTP 20 s)
