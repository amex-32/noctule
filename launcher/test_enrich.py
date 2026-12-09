import hashlib
import io
import json
import urllib.error

import enrich
from enrich import EnrichError, run, kind_of, modules_for

KEY = 'SECRET-KEY-123'
FIELDS = {'kind', 'value', 'relation', 'confidence', 'source', 'detail'}


def http(code):
    return urllib.error.HTTPError('http://x', code, 'err', {}, io.BytesIO(b''))


def fake(url, headers):
    if 'cloudflare-dns' in url:
        t = url.split('type=')[1]
        ans = {'A': [{'type': 1, 'data': '93.184.216.34', 'TTL': 60}],
               'MX': [{'type': 15, 'data': '10 mail.example.com.', 'TTL': 60}],
               'NS': [{'type': 2, 'data': 'ns1.example.com.', 'TTL': 60}],
               'TXT': [{'type': 16, 'data': '"v=spf1 -all"', 'TTL': 60}]}.get(t, [])
        return json.dumps({'Answer': ans}).encode()
    if 'rdap.org/domain' in url:
        return json.dumps({'entities': [{'roles': ['registrar'], 'vcardArray': ['vcard', [['fn', {}, 'text', 'Reg Inc']]]}],
                           'events': [{'eventAction': 'registration', 'eventDate': '1995-08-14T04:00:00Z'},
                                      {'eventAction': 'expiration', 'eventDate': '2030-08-13T04:00:00Z'}]}).encode()
    if 'rdap.org/ip' in url:
        return json.dumps({'country': 'US', 'name': 'NET'}).encode()
    if 'crt.sh' in url:
        return json.dumps([{'name_value': '*.example.com\nwww.example.com\nwww.example.com'},
                           {'name_value': 'mail.example.com'}]).encode()
    if 'web.archive.org' in url:
        return json.dumps([['timestamp', 'original'], ['20010101000000', 'http://example.com/'],
                           ['20240315120000', 'http://example.com/']]).encode()
    if 'haveibeenpwned' in url:
        assert headers['hibp-api-key'] == KEY
        return json.dumps([{'Name': 'Adobe', 'BreachDate': '2013-10-04', 'DataClasses': ['Emails', 'Passwords']}]).encode()
    if 'emailrep.io' in url:
        assert headers['Key'] == KEY
        return json.dumps({'reputation': 'high', 'suspicious': False, 'references': 3,
                           'details': {'profiles': ['twitter', 'github'], 'data_breach': True,
                                       'first_seen': '07/01/2008', 'last_seen': 'never'}}).encode()
    if 'gravatar' in url:
        if '/profiles/' + hashlib.sha256(b'absent@b.fr').hexdigest() in url:
            raise http(404)
        return json.dumps({'profile_url': 'https://gravatar.com/jd', 'display_name': 'J D', 'avatar_url': 'https://0.gravatar.com/avatar/x',
                           'verified_accounts': [{'url': 'https://x.com/jd', 'service_label': 'X', 'is_hidden': False},
                                                 {'url': 'javascript:alert(1)', 'service_label': 'Y'}]}).encode()
    if 'urlscan.io' in url:
        assert 'page.domain%3Aexample.com' in url
        return json.dumps({'results': [{'task': {'time': '2026-01-02T00:00:00Z'}, 'page': {'url': 'https://example.com/', 'ip': '1.2.3.4', 'server': 'nginx'}},
                                       {'task': {}, 'page': {'url': 'https://example.com/b', 'ip': '1.2.3.4'}}]}).encode()
    if 'otx.alienvault' in url:
        assert ('/IPv4/' in url) or ('/domain/' in url)
        return json.dumps({'pulse_info': {'pulses': [{'name': 'Phishing', 'created': '2025-01-01T00', 'tags': ['phish']}]}}).encode()
    if 'ipinfo.io' in url:
        if '10.0.0.1' in url:
            return b'{"ip": "10.0.0.1", "bogon": true}'
        return json.dumps({'hostname': 'h.example.com', 'city': 'Paris', 'country': 'FR', 'org': 'AS1 X', 'loc': '48.8,2.3'}).encode()
    if 'leakcheck.io' in url:
        if 'absent' in url:
            return b'{"success": false, "error": "Not found"}'
        if 'limite' in url:
            return b'{"success": false, "error": "Too many requests"}'
        return json.dumps({'success': True, 'found': 2, 'fields': ['username', 'password'],
                           'sources': [{'name': 'Adobe.com', 'date': '2013-10'}, {'name': 'X', 'date': ''}]}).encode()
    if 'internetdb.shodan.io' in url:
        if '10.9.9.9' in url:
            raise http(404)
        return json.dumps({'ports': [443, 22], 'vulns': ['CVE-2023-1234'], 'cpes': ['cpe:/a:nginx:nginx'],
                           'hostnames': ['h.example.com'], 'tags': ['cloud']}).encode()
    if 'hudsonrock' in url:
        if 'clean' in url:
            return b'{"stealers": []}'
        assert ('search-by-email?email=' in url) or ('search-by-username?username=' in url)
        return json.dumps({'stealers': [{'date_compromised': '2026-10-28T18:04:40.000Z', 'operating_system': 'Windows 10',
                                         'total_user_services': 12, 'total_corporate_services': 1, 'ip': '104.28.***.**'}]}).encode()
    if 'shodan' in url:
        return json.dumps({'ports': [443, 80], 'org': 'Org X', 'country_name': 'France', 'hostnames': ['h.example.com'],
                           'data': [{'port': 80, 'product': 'nginx'}]}).encode()
    if 'nominatim' in url:
        return json.dumps([{'lat': '48.85', 'lon': '2.35', 'display_name': 'Paris, France'}]).encode()
    raise AssertionError(url)


def check(name, target, key=None, minimum=1):
    r = run(name, target, key, fake)
    assert len(r) >= minimum, name
    for x in r:
        assert set(x) == FIELDS and x['confidence'] in ('vérifié', 'possible'), x
    return r


def err(fn):
    try:
        fn()
    except EnrichError as e:
        return str(e)
    raise AssertionError('EnrichError attendue')


# types
assert kind_of('a@b.fr') == 'email' and kind_of('1.2.3.4') == 'ip' and kind_of('::1') == 'ip'
assert kind_of('example.com') == 'domain' and kind_of('https://example.com/x') == 'url'
assert kind_of('10 rue de Paris') == 'address'
assert modules_for('example.com') == ['dns', 'rdap', 'crtsh', 'wayback', 'urlscan', 'otx', 'webtech', 'typosquat',
                                     'commoncrawl', 'ransomlook', 'tweetfeed', 'analytics', 'liens']
assert modules_for('a@b.fr') == ['hibp', 'leakcheck', 'emailrep', 'gravatar', 'email_dns', 'hudsonrock', 'accounts']
assert 'leakcheck' in modules_for('jdoe42')
r = check('emailrep', 'a@b.fr', KEY, minimum=4)
assert 'data_breach' in r[0]['detail'] and not any(x['value'] == 'never' for x in r)
assert 'manquante' in err(lambda: run('emailrep', 'a@b.fr', None, fake))
r = check('gravatar', 'a@b.fr', minimum=4)
assert r[0]['value'] == 'https://gravatar.com/jd' and not any('javascript' in x['value'] for x in r)
assert run('gravatar', 'absent@b.fr', None, fake) == []
r = check('urlscan', 'example.com', minimum=3)
assert [x['kind'] for x in r].count('ip') == 1  # IP dédoublonnée
assert check('otx', 'example.com')[0]['value'] == 'Phishing' and check('otx', '1.2.3.4')
assert len(check('ipinfo', '1.2.3.4', minimum=5)) == 5 and run('ipinfo', '10.0.0.1', None, fake) == []
r = check('leakcheck', 'a@b.fr', minimum=2)
assert r[0]['value'] == 'Adobe.com' and r[0]['source'] == 'LeakCheck' and 'password' in r[0]['detail']
assert run('leakcheck', 'absent@b.fr', None, fake) == []
assert 'Too many' in err(lambda: run('leakcheck', 'limite@b.fr', None, fake))

r = check('dns', 'example.com', minimum=4)
assert {x['kind'] for x in r} == {'ip', 'mx', 'ns', 'txt'} and all(x['confidence'] == 'vérifié' for x in r)
assert [x['value'] for x in r if x['kind'] == 'mx'] == ['mail.example.com']
r = check('rdap', 'example.com', minimum=3)
assert any(x['relation'] == 'enregistré par' and x['value'] == 'Reg Inc' for x in r)
assert check('rdap', '1.2.3.4')[0]['kind'] == 'pays'
r = check('crtsh', 'example.com', minimum=2)
assert sorted(x['value'] for x in r) == ['mail.example.com', 'www.example.com']
r = check('wayback', 'example.com', minimum=3)
assert r[0]['value'] == '2001-01-01' and r[1]['value'] == '2024-03-15' and '2 captures' in r[0]['detail']
assert check('wayback', 'https://example.com/x', minimum=3)
r = check('hibp', 'a@b.fr', KEY)
assert r[0]['value'] == 'Adobe' and r[0]['confidence'] == 'possible' and 'Passwords' in r[0]['detail']
r = check('shodan', '1.2.3.4', KEY, minimum=5)
assert {x['kind'] for x in r} >= {'port', 'service', 'organisation', 'pays', 'domaine'}
r = check('nominatim', '10 rue de Paris')
assert r[0]['value'] == '48.85,2.35' and r[0]['confidence'] == 'possible'

# validation
for bad in ('bad_domain!', '-x', '-example.com', 'a b.com'):
    err(lambda b=bad: run('dns', b, None, fake))
err(lambda: run('dns', 'a@b.fr', None, fake))
err(lambda: run('nominatim', '-x', None, fake))
err(lambda: run('nominatim', 'x' * 201, None, fake))
err(lambda: run('nominatim', 'rue\x00x', None, fake))
err(lambda: run('inconnu', 'example.com', None, fake))
m = err(lambda: run('hibp', 'a@b.fr', None, fake))
assert 'manquante' in m and 'Paramètres' in m
m = err(lambda: run('shodan', '1.2.3.4', '', fake))
assert 'manquante' in m


# erreurs HTTP / réseau
def raising(exc):
    def f(url, headers):
        raise exc
    return f


assert run('hibp', 'a@b.fr', KEY, raising(http(404))) == []
assert run('shodan', '1.2.3.4', KEY, raising(http(404))) == []
assert 'refusée' in err(lambda: run('hibp', 'a@b.fr', KEY, raising(http(401))))
assert 'refusée' in err(lambda: run('shodan', '1.2.3.4', KEY, raising(http(403))))
assert 'Trop de requêtes' in err(lambda: run('dns', 'example.com', None, raising(http(429))))
assert 'HTTP 500' in err(lambda: run('crtsh', 'example.com', None, raising(http(500))))
m = err(lambda: run('crtsh', 'example.com', None, raising(urllib.error.URLError('boom http://crt.sh/x'))))
assert 'crt.sh' in m and 'boom' not in m
assert 'invalide' in err(lambda: run('dns', 'example.com', None, lambda u, h: b'pas du json'))

# la clé ne fuit jamais (URL Shodan contient la clé)
for exc in (http(401), http(429), http(500), urllib.error.URLError('x ' + KEY), OSError(KEY)):
    assert KEY not in err(lambda e=exc: run('shodan', '1.2.3.4', KEY, raising(e)))
    assert KEY not in err(lambda e=exc: run('hibp', 'a@b.fr', KEY, raising(e)))

# --- phase 13 ---
import urllib.parse as up

assert kind_of('999.999.999.999') == 'address' and kind_of('1.2.3') == 'address'
assert run('phone', '06 12 34 56 78')[0]['value'] == '+33612345678'
assert kind_of('johndoe') == 'username' and kind_of('john_doe-1') == 'username' and kind_of('a') == 'address'
assert kind_of('+33 6 12 34 56 78') == 'phone' and kind_of('0033-6.12.34.56.78') == 'phone'
assert kind_of('+123') == 'address' and kind_of('0612345678') == 'phone' and kind_of('06 12 34 56 78') == 'phone' and kind_of('fe80::1%eth0') != 'ip'
assert modules_for('johndoe') == ['leakcheck', 'nominatim', 'github', 'hudsonrock', 'entreprise'] and modules_for('+33612345678') == ['phone']
assert modules_for('1.2.3.4') == ['rdap', 'otx', 'ipinfo', 'shodan', 'ptr', 'asn', 'internetdb', 'ipwhois', 'peeringdb',
                                   'torrelay', 'tweetfeed', 'liens']
assert len(enrich._CC) >= 60 and {'33', '32', '41', '1', '44', '49', '34', '39', '212', '213', '216'} <= set(enrich._CC)

DNS13 = {
    ('example.com', 'MX'): [{'type': 15, 'data': '10 mx1.example.com.', 'TTL': 5}],
    ('example.com', 'TXT'): [{'type': 16, 'data': '"google-site=x"'},
                             {'type': 16, 'data': '"v=spf1 include:_s.example.com ~all"'}],
    ('_dmarc.example.com', 'TXT'): [{'type': 16, 'data': '"v=DMARC1; p=reject"'}],
    ('4.3.2.1.in-addr.arpa', 'PTR'): [{'type': 12, 'data': 'host.example.com.', 'TTL': 9}],
    ('4.3.2.1.origin.asn.cymru.com', 'TXT'):
        [{'type': 16, 'data': '"15169 36040 | 1.2.3.0/24 | US | arin | 2000-01-01"'}],
    ('AS15169.asn.cymru.com', 'TXT'): [{'type': 16, 'data': '"15169 | US | arin | 2000-03-30 | GOOGLE, US"'}],
    ('1.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.8.b.d.0.1.0.0.2.origin6.asn.cymru.com', 'TXT'):
        [{'type': 16, 'data': '"64496 | 2001:db8::/32 | ZZ | x | 2000-01-01"'}],
}
CALLS = []


def fake13(url, headers):
    CALLS.append(url)
    if 'cloudflare-dns' in url:
        q = up.parse_qs(up.urlparse(url).query)
        ans = DNS13.get((q['name'][0], q['type'][0]), [])
        return json.dumps({'Answer': ans} if ans else {'Status': 3}).encode()
    if 'api.github.com/users/octocat' in url:
        return json.dumps({'name': 'The Octocat\x00', 'blog': 'octo.example.com', 'location': 'SF', 'company': '@gh',
                           'created_at': '2011-01-25T18:44:36Z'}).encode()
    if 'api.github.com/users/' in url:
        raise http(404)
    if url == 'https://example.com/':
        return ({'Server': 'nginx/1.25', 'X-Powered-By': 'PHP/8.2'},
                b'<html><meta charset="utf-8"><META content="WordPress 6.4" NAME="generator"><meta name="x" content="y">')
    raise AssertionError(url)


def chk(name, target, minimum=1):
    r = run(name, target, None, fake13)
    assert len(r) >= minimum, (name, r)
    for x in r:
        assert set(x) == FIELDS and x['confidence'] in ('vérifié', 'possible', 'hypothèse'), x
    return r


r = chk('email_dns', 'Bob@Example.com', 4)
assert r[0]['kind'] == 'domaine' and r[0]['value'] == 'example.com' and r[0]['relation'] == 'domaine de' \
    and r[0]['confidence'] == 'vérifié'
assert [x['value'] for x in r if x['kind'] == 'mx'] == ['mx1.example.com']
assert any(x['relation'] == 'politique SPF' and x['value'].startswith('v=spf1') for x in r)
assert any(x['relation'] == 'politique DMARC' and 'p=reject' in x['value'] for x in r)
assert not any(x['kind'] == 'alerte' for x in r)
r = chk('email_dns', 'x@mailinator.com', 3)
assert any(x['kind'] == 'alerte' and x['confidence'] == 'possible' for x in r)
assert {x['value'] for x in r} >= {'SPF absent', 'DMARC absent'}
assert any(x['kind'] == 'alerte' for x in chk('email_dns', 'x@sub.yopmail.com', 3))

r = chk('github', 'octocat', 5)
assert {x['kind'] for x in r} >= {'profil', 'nom', 'url', 'adresse', 'organisation', 'date'}
assert all(x['confidence'] == 'possible' for x in r)
assert [x['value'] for x in r if x['kind'] == 'nom'] == ['The Octocat']
assert [x['value'] for x in r if x['kind'] == 'url'] == ['https://octo.example.com']
assert [x['value'] for x in r if x['kind'] == 'date'] == ['2011-01-25']
assert run('github', 'nobody', None, fake13) == []
n = len(CALLS)
assert run('github', 'john_doe', None, fake13) == [] and len(CALLS) == n  # jeton invalide pour GitHub : aucune requête
err(lambda: run('github', '-x', None, fake13))
err(lambda: run('github', 'a@b.fr', None, fake13))


def nonet(u, h):
    raise AssertionError('réseau !')


r = run('phone', '+33 6 12-34.56(78)', None, nonet)
assert r[0]['value'] == '+33612345678' and r[0]['kind'] == 'téléphone'
assert r[1]['value'] == 'France' and r[1]['confidence'] == 'possible' and 'type de ligne' in r[1]['detail']
assert run('phone', '0032 470 12 34 56', None, nonet)[1]['value'] == 'Belgique'
assert run('phone', '+1 202 555 0100', None, nonet)[1]['value'].startswith('États-Unis')
assert run('phone', '+212612345678', None, nonet)[1]['value'] == 'Maroc'
assert len(run('phone', '+999 123 456 78', None, nonet)) == 1  # indicatif inconnu : normalisation seule
assert enrich.MODULES['phone']['service'] == 'aucun (hors ligne)'

# InternetDB et Hudson Rock (sans clé)
r = check('internetdb', '1.2.3.4', minimum=5)
assert {'port', 'alerte', 'service', 'domaine'} <= {x['kind'] for x in r} and any('CVE-2023-1234' == x['value'] for x in r)
assert run('internetdb', '10.9.9.9', None, fake) == []
r = check('hudsonrock', 'a@b.fr')
assert r[0]['kind'] == 'fuite' and '2026-10-28' in r[0]['value'] and '104.28.***' in r[0]['detail']
check('hudsonrock', 'jdoe42')
assert run('hudsonrock', 'clean@b.fr', None, fake) == []
err(lambda: run('phone', 'example.com', None, nonet))

r = chk('ptr', '1.2.3.4')
assert r[0]['value'] == 'host.example.com' and r[0]['relation'] == 'nom inverse (PTR)'
assert run('ptr', '1.2.3.9', None, fake13) == []
r = chk('asn', '1.2.3.4', 4)
assert {(x['kind'], x['value']) for x in r} >= {('asn', 'AS15169'), ('préfixe', '1.2.3.0/24'), ('pays', 'US'),
                                                 ('organisation', 'GOOGLE, US')}
r = chk('asn', '2001:db8::1', 3)
assert ('asn', 'AS64496') in {(x['kind'], x['value']) for x in r}
assert run('asn', '9.9.9.9', None, fake13) == []
err(lambda: run('asn', 'example.com', None, fake13))

r = chk('webtech', 'example.com', 3)
assert [(x['relation'], x['value']) for x in r] == [('serveur web', 'nginx/1.25'), ('propulsé par', 'PHP/8.2'),
                                                    ('générateur du site', 'WordPress 6.4')]
assert all(x['kind'] == 'technologie' and x['confidence'] == 'possible' for x in r)
assert run('webtech', 'example.com', None, lambda u, h: b'<html></html>') == []  # sans en-têtes
assert enrich.service_of('webtech', 'Example.COM') == 'example.com'
assert enrich.service_of('dns', 'example.com') == 'cloudflare-dns.com'
err(lambda: run('webtech', 'a@b.fr', None, fake13))

# redirection : même hôte (ou www) acceptée, autre hôte refusée
import urllib.request as ur
h = enrich._SameHost()
rq = ur.Request('https://example.com/')
assert h.redirect_request(rq, None, 301, 'm', {}, 'https://www.example.com/fr') is not None
assert 'autre hôte' in err(lambda: h.redirect_request(rq, None, 301, 'm', {}, 'https://evil.test/'))
err(lambda: h.redirect_request(rq, None, 301, 'm', {}, 'file:///etc/passwd'))

# gros corps : meta bornées, pas de blocage (ReDoS)
big = b'<meta ' + b'a ' * 100000
assert run('webtech', 'example.com', None, lambda u, h: ({}, big)) == []

# derive
fl = [{'kind': 'url', 'value': 'https://blog.example.org/x', 'source': 'GitHub'},
      {'kind': 'url', 'value': 'https://web.archive.org/web/1/x', 'source': 'Wayback Machine'},
      {'kind': 'ip', 'value': '93.184.216.34', 'source': 'DNS'}, {'kind': 'ip', 'value': 'pas-une-ip', 'source': 'x'}]
d = enrich.derive(fl, 'a@b.fr')
assert [(x['kind'], x['value'], x['relation'], x['confidence']) for x in d] == [
    ('domaine', 'b.fr', 'domaine de', 'vérifié'), ('domaine', 'blog.example.org', "hôte de l'URL", 'vérifié')]
assert enrich.derive(d + fl, 'a@b.fr') == []  # pas de doublon
assert enrich.derive([], 'http://1.2.3.4/p')[0]['kind'] == 'ip' and enrich.derive([], '-x') == []
assert enrich.ips_for_asn(fl) == ['93.184.216.34']

print('OK - enrichissement')

# --- revue sécurité phase 13 ---
# SSRF : hôte local refusé avant toute connexion ; redirection avec port explicite refusée
assert 'privée ou locale' in err(lambda: enrich._page_fetch('https://localhost/', {}))
assert 'autre hôte' in err(lambda: h.redirect_request(rq, None, 301, 'm', {}, 'https://example.com:8080/'))
# bidi / C1 / zéro-largeur retirés des valeurs collectées
assert enrich._clean('ab‮cd​\x85e') == 'ab cd  e'
# GitHub 403 sans clé = limite de débit, pas « Clé API refusée »
import urllib.error as ue
def f403(u, hd):
    raise ue.HTTPError(u, 403, 'x', {}, None)
m = err(lambda: run('github', 'octocat', None, f403))
assert 'Limite' in m and 'Clé' not in m
# confirmation : phone ne contacte aucun service
assert enrich.service_of('phone', '+33612345678') == 'aucun (hors ligne)'
# service_of ne plante pas sur une cible invalide (domaine > 200 caractères)
assert enrich.service_of('webtech', 'a' * 63 + '.' + 'b' * 63 + '.' + 'c' * 63 + '.' + 'd' * 20 + '.com') == 'le domaine cible'

print('OK - revue phase 13')

# cache 24 h : 2e appel sans requête, cache périmé = nouvelle requête, modules à clé jamais en cache
import os as _os, tempfile as _tf, time as _time
_cache = _os.path.join(_tf.mkdtemp(), 'c.db')
_calls = []
_orig = enrich.MODULES['dns']['fn']
enrich.MODULES['dns']['fn'] = lambda t, k, f: _calls.append(t) or [{'kind': 'ip', 'value': '203.0.113.5'}]
try:
    a = enrich.run_cached('dns', 'Example.com', cache=_cache)
    b = enrich.run_cached('dns', 'example.com', cache=_cache)
    assert a == ([{'kind': 'ip', 'value': '203.0.113.5'}], False) and b[1] is True and len(_calls) == 1, (a, b, _calls)
    assert enrich.run_cached('dns', 'example.com', cache=_cache, ttl=0)[1] is False and len(_calls) == 2
finally:
    enrich.MODULES['dns']['fn'] = _orig
try:
    enrich.run_cached('hibp', 'a@example.com', None, cache=_cache)
except enrich.EnrichError as e:
    assert 'manquante' in str(e)  # module à clé : passe par run(), pas de cache
print('OK - cache enrichissement')

# run_many : modules en parallèle, ordre d'arrivée, délai global, un seul appel à la fois par service
import threading  # noqa: E402
import time  # noqa: E402

saved = dict(enrich.MODULES)
active, peak, lock = {}, {}, threading.Lock()


def slow(delay, service):
    def fn(t, key, fetch):
        with lock:
            active[service] = active.get(service, 0) + 1
            peak[service] = max(peak.get(service, 0), active[service])
        time.sleep(delay)
        with lock:
            active[service] -= 1
        return [enrich._f('ip', '1.1.1.1', 'test', 'vérifié', service)]
    return fn


def boom(t, key, fetch):
    raise EnrichError('panne')


try:
    enrich.MODULES.clear()
    enrich.MODULES.update({
        'lent': {'inputs': ('domain',), 'key': None, 'service': 's1', 'fn': slow(0.4, 's1')},
        'vite': {'inputs': ('domain',), 'key': None, 'service': 's2', 'fn': slow(0.05, 's2')},
        'meme1': {'inputs': ('domain',), 'key': None, 'service': 's3', 'fn': slow(0.1, 's3')},
        'meme2': {'inputs': ('domain',), 'key': None, 'service': 's3', 'fn': slow(0.1, 's3')},
        'casse': {'inputs': ('domain',), 'key': None, 'service': 's4', 'fn': boom},
        'bloque': {'inputs': ('domain',), 'key': None, 'service': 's5', 'fn': slow(3, 's5')},
    })
    t0 = time.monotonic()
    out = list(enrich.run_many(list(enrich.MODULES), 'example.com', deadline=1))
    took = time.monotonic() - t0
    names = [o[0] for o in out]
    assert sorted(names) == sorted(enrich.MODULES), names
    assert names.index('vite') < names.index('lent'), names  # ordre d'arrivée, pas ordre de la liste
    assert names[-1] == 'bloque' and out[-1][3] == enrich.TIMEOUT, out[-1]
    assert dict((o[0], o[3]) for o in out)['casse'] == 'panne'
    assert all(o[1] and o[3] is None for o in out if o[0] in ('lent', 'vite', 'meme1', 'meme2'))
    assert peak['s3'] == 1, peak  # même service : jamais en même temps
    assert took < 2, took  # parallèle + délai global respecté (séquentiel : > 3,6 s)
finally:
    enrich.MODULES.clear()
    enrich.MODULES.update(saved)
print('OK - run_many')

# accounts (holehe) : seuls les sites « exists » ; blocage massif = erreur, pas « rien trouvé »
saved_scan = enrich._holehe_scan
try:
    enrich._holehe_scan = lambda e: [
        {'name': 'github', 'domain': 'github.com', 'exists': True, 'rateLimit': False, 'error': False,
         'emailrecovery': 'j***@g***.com', 'phoneNumber': None},
        {'name': 'x', 'domain': 'x.com', 'exists': False, 'rateLimit': False, 'error': False}]
    r = run('accounts', 'jean@example.com')
    assert [f['value'] for f in r] == ['github.com'] and set(r[0]) == FIELDS and 'j***' in r[0]['detail'], r
    enrich._holehe_scan = lambda e: [{'domain': f'{i}.com', 'exists': False, 'rateLimit': True} for i in range(5)]
    try:
        run('accounts', 'jean@example.com')
        raise AssertionError('blocage non signalé')
    except EnrichError as e:
        assert '5 sites sur 5' in str(e)
    enrich._holehe_scan = lambda e: [{'domain': 'a.com', 'exists': False, 'rateLimit': False, 'error': False}]
    assert run('accounts', 'jean@example.com') == []
    assert 'accounts' in modules_for('jean@example.com') and 'accounts' not in modules_for('jdoe42')
finally:
    enrich._holehe_scan = saved_scan
print('OK - accounts (holehe)')

# pivots : valeurs à relancer, sans la cible elle-même, sans doublon, seulement si un module s'applique
F = lambda k, v: enrich._f(k, v, 'r', 'vérifié', 's')
pv = enrich.pivots([F('domaine', 'Example.com'), F('ip', '93.184.216.34'), F('ip', '93.184.216.34'),
                    F('domaine', 'example.com'), F('service', 'nginx'), F('pseudo', 'jdoe42')], 'jean@example.com')
assert pv == ['Example.com', '93.184.216.34', 'jdoe42'], pv
assert enrich.pivots([F('ip', '10.0.0.%d' % i) for i in range(9)], 'x.com') == ['10.0.0.%d' % i for i in range(5)]
assert enrich.pivots([F('domaine', 'x.com')], 'x.com') == []
print('OK - pivots')

# crypto : détection (somme de contrôle Base58Check), solde BlockCypher
BTC, ETH = '1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa', '0xde0B295669a9FD93d5F28D9Ec85E40f4cb697BAe'
assert kind_of(BTC) == 'crypto' and kind_of('3J98t1WpEZ73CNmQviecrnyiWrnqRhWNLy') == 'crypto'
assert kind_of(ETH) == 'crypto' and kind_of('bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq') == 'crypto'
assert kind_of(BTC[:-1] + 'b') == 'username'  # somme de contrôle fausse : pas une adresse
assert kind_of('0x1234') != 'crypto' and modules_for(BTC) == ['crypto', 'liens']


def fake_crypto(url, headers):
    if '/btc/main/addrs/1A1zP' in url:
        return json.dumps({'final_balance': 10780157894, 'total_received': 10780157894, 'total_sent': 0,
                           'final_n_tx': 67827}).encode()
    if '/eth/main/addrs/' in url:
        return json.dumps({'final_balance': 4774557507143609233781, 'total_received': 10 ** 18, 'total_sent': 0,
                           'final_n_tx': 3}).encode()
    if '/btc/main/addrs/' in url:
        return json.dumps({'final_balance': 0, 'final_n_tx': 0}).encode()
    raise AssertionError(url)


r = run('crypto', BTC, None, fake_crypto)
assert r[0]['value'] == '107.80157894 BTC' and '67827 transaction' in r[0]['detail'] and set(r[0]) == FIELDS, r
r = run('crypto', ETH, None, fake_crypto)
assert r[0]['value'] == '4774.557507143609233781 ETH' and 'reçu au total 1 ETH' in r[0]['detail'], r
assert run('crypto', '3J98t1WpEZ73CNmQviecrnyiWrnqRhWNLy', None, fake_crypto) == []  # jamais utilisée
assert 'ne s\'applique pas' in err(lambda: run('crypto', 'jdoe42', None, fake_crypto))
print('OK - crypto')

# IP : ipwho.is, PeeringDB (ASN via Team Cymru), relais Tor (Onionoo, IP exacte seulement)
def fake_ip(url, headers):
    if 'ipwho.is/10.' in url:
        return b'{"success": false, "message": "Reserved range"}'
    if 'ipwho.is' in url:
        return json.dumps({'success': True, 'city': 'Paris', 'country': 'France', 'latitude': 48.8, 'longitude': 2.3,
                           'connection': {'asn': 64500, 'isp': 'FAI X', 'org': 'FAI X', 'domain': 'fai.example'}}).encode()
    if 'origin.asn.cymru.com' in url:
        return json.dumps({'Answer': [{'type': 16, 'data': '"64500 | 203.0.113.0/24 | FR | ripe | 2001-01-01"'}]}).encode()
    if 'asn.cymru.com' in url:
        return json.dumps({'Answer': []}).encode()
    if 'peeringdb.com/api/net?asn=64500' in url:
        return json.dumps({'data': [{'name': 'Opérateur X', 'info_type': 'NSP', 'info_scope': 'Europe',
                                     'website': 'javascript:alert(1)'}]}).encode()
    if 'onionoo.torproject.org' in url:
        assert 'search=203.0.113.5' in url or 'search=%5B2001%3Adb8%3A%3A5%5D' in url, url
        return json.dumps({'relays': [
            {'nickname': 'proche', 'or_addresses': ['203.0.113.50:9001'], 'flags': ['Running']},
            {'nickname': 'exact', 'or_addresses': ['203.0.113.5:9001', '[2001:db8::5]:9001'], 'running': True,
             'first_seen': '2024-01-01 00:00:00', 'last_seen': '2026-12-01 00:00:00', 'flags': ['Exit', 'Running']}]}).encode()
    raise AssertionError(url)


r = run('ipwhois', '203.0.113.5', None, fake_ip)
assert [x['kind'] for x in r] == ['adresse', 'coordonnées', 'organisation', 'asn', 'domaine'], r  # org == isp : pas de doublon
assert run('ipwhois', '10.0.0.1', None, fake_ip) == []
r = run('peeringdb', '203.0.113.5', None, fake_ip)
assert [x['value'] for x in r] == ['Opérateur X'] and 'AS64500' in r[0]['detail'], r  # lien javascript: écarté
r = run('torrelay', '203.0.113.5', None, fake_ip)
assert [x['value'] for x in r] == ['relais Tor exact'] and r[0]['relation'] == 'nœud de sortie Tor', r
assert [x['value'] for x in run('torrelay', '2001:db8::5', None, fake_ip)] == ['relais Tor exact']
assert {'ipwhois', 'peeringdb', 'torrelay'} <= set(modules_for('203.0.113.5'))
print('OK - modules IP (ipwho.is, PeeringDB, Tor)')

# Domaine : typosquatting, Common Crawl, RansomLook, TweetFeed ; .onion : AIL
CC_API = 'https://index.commoncrawl.org/CC-MAIN-2026-47-index'
cc_calls = []


def fake_dom(url, headers):
    if 'dnstwister.report/api/fuzz/' + 'example.com'.encode().hex() in url:
        return json.dumps({'fuzzy_domains': [
            {'domain': 'example.com', 'fuzzer': 'Original'}, {'domain': 'exampel.com', 'fuzzer': 'Transposition'},
            {'domain': 'exanple.com', 'fuzzer': 'Bitsquatting'}, {'domain': 'example.net', 'fuzzer': 'Common TLDs'},
            {'domain': 'exam ple.com', 'fuzzer': 'Various'}, {'domain': 'libre.com'}]}).encode()
    if 'cloudflare-dns.com' in url:
        hit = any(f'name={d}&' in url for d in ('exampel.com', 'exanple.com', 'example.net'))
        return json.dumps({'Answer': [{'type': 1, 'data': '203.0.113.7'}] if hit else []}).encode()
    if url.endswith('collinfo.json'):
        return json.dumps([{'id': 'CC-MAIN-2026-47', 'cdx-api': CC_API}]).encode()
    if url.startswith(CC_API):
        cc_calls.append(url)
        if 'vide.org' in url:
            raise http(404)
        if 'lent.org' in url and len(cc_calls) == 1:
            raise http(504)
        return (b'{"url": "https://example.com/", "timestamp": "20261106154953", "status": "200"}\n'
                b'{"url": "https://example.com/", "timestamp": "20261107000000", "status": "200"}\n'
                b'{"url": "javascript:alert(1)"}\nnot json\n')
    if 'ransomlook.io/api/search' in url:
        return json.dumps({'posts': [
            {'post_title': 'Example Corp', 'description': 'example.com Revenue $1M', 'discovered': '2026-10-11 00:00',
             'group_name': 'grp'},
            {'post_title': 'Autre', 'description': 'clients : Example, example.com, ...', 'group_name': 'x'},
            {'post_title': 'www.example.com leak', 'description': '', 'group_name': 'y'}]}).encode()
    if 'tweetfeed.live/v1/month/domain' in url:
        return json.dumps([{'value': 'example.com', 'date': '2026-11-09 00:00', 'tags': ['#phishing'], 'user': 'u1'},
                           {'value': 'login.example.com', 'date': '2026-11-10', 'tags': [], 'user': 'u2'},
                           {'value': 'notexample.com', 'date': '2026-11-10', 'tags': [], 'user': 'u3'}]).encode()
    if 'tweetfeed.live/v1/month/ip' in url:
        return json.dumps([{'value': '203.0.113.5', 'date': '2026-11-09', 'tags': ['#c2'], 'user': 'u'}]).encode()
    if 'onion.ail-project.org' in url:
        if 'a' * 56 in url:
            return b'{"error": "domain not found"}'
        return json.dumps({'first_seen': '2023-05-05', 'last_seen': '2026-11-01', 'titles': ['Accueil'],
                           'tags': ['infoleak:automatic-detection="mail"']}).encode()
    raise AssertionError(url)


r = run('typosquat', 'example.com', None, fake_dom)
assert [x['value'] for x in r] == ['example.net', 'exampel.com', 'exanple.com'], r  # trié : TLD, puis transposition...
assert 'résout vers 203.0.113.7' in r[0]['detail']
r = run('commoncrawl', 'example.com', None, fake_dom)
assert [x['value'] for x in r] == ['https://example.com/'] and 'CC-MAIN-2026-47' in r[0]['detail'], r
assert run('commoncrawl', 'vide.org', None, fake_dom) == []
cc_calls.clear()
assert len(run('commoncrawl', 'lent.org', None, fake_dom)) == 1 and len(cc_calls) == 2  # 504 puis 2e essai réussi
r = run('ransomlook', 'example.com', None, fake_dom)
assert [x['value'] for x in r] == ['Example Corp', 'www.example.com leak'] and 'grp' in r[0]['detail'], r
r = run('tweetfeed', 'example.com', None, fake_dom)
assert [x['value'] for x in r] == ['example.com', 'login.example.com'], r
assert len(run('tweetfeed', '203.0.113.5', None, fake_dom)) == 1 and run('tweetfeed', '203.0.113.6', None, fake_dom) == []
ON = 'duckduckgogg42xjoc72x3sjasowoarfbgcmvfimaftt6twagswzczad.onion'
r = run('onion', ON, None, fake_dom)
assert [x['kind'] for x in r] == ['date', 'date', 'titre', 'alerte'] and r[3]['value'] == 'mail', r
assert run('onion', 'a' * 56 + '.onion', None, fake_dom) == []
assert 'onion' in modules_for(ON) and 'onion' not in modules_for('example.com')
assert 'typosquat' not in modules_for(ON) and 'ne s\'applique pas' in err(lambda: run('onion', 'example.com', None, fake_dom))
print('OK - modules domaine (typosquatting, Common Crawl, RansomLook, TweetFeed, .onion)')

# Lien YouTube : copies archivées ; nom : entreprises françaises
def fake_misc(url, headers):
    if 'findyoutubevideo' in url:
        assert url.endswith('/api/v5/dQw4w9WgXcQ'), url
        return json.dumps({'keys': [
            {'name': 'YouTube', 'archived': True, 'available': [{'url': 'https://youtu.be/dQw4w9WgXcQ'}]},
            {'name': 'GhostArchive', 'archived': True, 'available': [{'url': 'https://ghostarchive.org/varchive/dQw4w9WgXcQ'}]},
            {'name': 'Discord', 'archived': True, 'available': [{'url': 'https://discord.gg/abc'}]},
            {'name': 'Wayback', 'archived': True, 'available': [{'url': 'https://web.archive.org/' + 'x' * 600}]},
            {'name': 'Absent', 'archived': False, 'available': []}]}).encode()
    if 'recherche-entreprises.api.gouv.fr' in url:
        assert 'q=Exemple%20SAS' in url, url
        return json.dumps({'results': [{
            'nom_complet': 'EXEMPLE SAS', 'siren': '123456789', 'date_creation': '2001-02-03', 'etat_administratif': 'C',
            'activite_principale': '62.01Z', 'siege': {'adresse': '1 RUE DE LA PAIX 75002 PARIS'},
            'dirigeants': [{'type_dirigeant': 'personne physique', 'prenoms': 'JEAN', 'nom': 'DUPONT', 'qualite': 'Président',
                            'date_de_naissance': '1970-01'},
                           {'type_dirigeant': 'personne morale', 'denomination': 'HOLDING X', 'qualite': 'Commissaire'}]}]}).encode()
    raise AssertionError(url)


YT = 'https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10'
assert enrich._yt_id(YT) == enrich._yt_id('https://youtu.be/dQw4w9WgXcQ') == 'dQw4w9WgXcQ'
assert enrich._yt_id('https://example.com/watch?v=dQw4w9WgXcQ') is None and enrich._yt_id('https://youtu.be/abc') is None
r = run('ytarchive', YT, None, fake_misc)
assert [(x['value'], x['relation']) for x in r] == [('https://youtu.be/dQw4w9WgXcQ', 'vidéo encore en ligne'),
                                                    ('https://ghostarchive.org/varchive/dQw4w9WgXcQ', 'copie de la vidéo')], r
assert 'ytarchive' in modules_for(YT) and 'ytarchive' not in modules_for('https://example.com/x')
r = run('entreprise', 'Exemple SAS', None, fake_misc)
assert [(x['kind'], x['value']) for x in r] == [('organisation', 'EXEMPLE SAS'), ('adresse', '1 RUE DE LA PAIX 75002 PARIS'),
                                                ('nom', 'JEAN DUPONT'), ('organisation', 'HOLDING X')], r
assert 'SIREN 123456789' in r[0]['detail'] and 'cessée' in r[0]['detail'] and not any('1970' in x['detail'] for x in r)
assert 'entreprise' in modules_for('Exemple SAS') and 'entreprise' in modules_for('michelin')
print('OK - modules YouTube archivé et entreprises FR')


# --- identifiants Google Analytics / AdSense : page actuelle + archives Wayback, réseau simulé ---
def fake_ga(url, headers):
    if url == 'https://ex.fr/':
        return ({}, b'<script>gtag("config","G-ABCD123456");</script> pub-1234567890123456')
    if 'cdx/search' in url:
        assert 'url=ex.fr' in url
        return json.dumps([['timestamp']] + [[f'20{y:02d}0101000000'] for y in range(10, 25)]).encode()
    if '/web/2010' in url:
        return b"_gaq.push(['_setAccount', 'UA-1234567-1']); GTM-ABC123"
    if '/web/' in url:
        assert 'id_/https://ex.fr/' in url
        return b'<html>G-ABCD123456</html>'
    raise AssertionError(url)


r = run('analytics', 'ex.fr', None, fake_ga)
ids = {x['value']: x['detail'] for x in r if x['kind'] == 'identifiant'}
assert set(ids) == {'G-ABCD123456', 'pub-1234567890123456', 'UA-1234567-1', 'GTM-ABC123'}, ids
assert 'page actuelle' in ids['G-ABCD123456'] and 'archive 2024' in ids['G-ABCD123456'] and 'AdSense' in ids['pub-1234567890123456']
assert 'archive 2010' in ids['UA-1234567-1'] and 'Tag Manager' in ids['GTM-ABC123']
assert r[-1]['value'] == 'https://builtwith.com/relationships/ex.fr'
calls = []
run('analytics', 'ex.fr', None, lambda u, h: calls.append(u) or fake_ga(u, h))
assert sum('/web/' in u for u in calls) == enrich.ANALYTICS_SNAPS  # archives réparties, pas les 15


def down(url, headers):
    raise urllib.error.URLError('hors ligne')


err(lambda: run('analytics', 'ex.fr', None, down))  # site et archives injoignables : erreur claire
assert run('analytics', 'ex.fr', None, lambda u, h: b'[]' if 'cdx' in u else b'<html></html>') == []
assert 'analytics' not in modules_for('abc.onion') and enrich.service_of('analytics', 'ex.fr') == 'ex.fr + web.archive.org'
print('OK - module identifiants Analytics')


# --- liens pré-remplis : aucune requête (fetch qui échoue si appelé), coordonnées, latitude négative ---
def no_net(url, headers):
    raise AssertionError('aucune requête attendue : ' + url)


assert enrich._coords('48.8584, 2.2945') == (48.8584, 2.2945) and enrich._coords('-33.8568 151.2153') == (-33.8568, 151.2153)
assert enrich._coords('91.0, 2.0') is None and enrich._coords('48.8, 200.0') is None and enrich._coords('12 rue de Paris') is None
for plain in ('12 3', '1, 2', '10 75', '1.5 2'):  # nombres ordinaires : pas des coordonnées
    assert enrich._coords(plain) is None, plain
assert kind_of('0.0123 32.5678') == 'address' and 'liens' in modules_for('0.0123 32.5678')  # pas un téléphone
L = lambda t: {x['source']: x['value'] for x in run('liens', t, None, no_net)}  # noqa: E731
g = L('-33.8568,151.2153')
assert g['Google Street View'].endswith('viewpoint=-33.856800,151.215300') and 'lat=-33.856800&lng=151.215300' in g['Copernicus Browser']
assert g['NASA Worldview'].endswith('?v=151.1653,-33.9068,151.2653,-33.8068'), g['NASA Worldview']
assert 'e-' not in ' '.join(L('0.00005, -0.00003').values())  # pas de notation scientifique
assert L('89.99 179.99')['NASA Worldview'].endswith('?v=179.9400,89.9400,180.0000,90.0000')  # vue bornée au globe
assert set(L('1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa')) == {'mempool.space', 'Blockpath'}
assert set(L('0xde0B295669a9FD93d5F28D9Ec85E40f4cb697BAe')) == {'Etherscan'}
assert L('8.8.8.8') == {'bgp.he.net': 'https://bgp.he.net/ip/8.8.8.8'}
assert L('Example.com')['Netcraft'] == 'https://sitereport.netcraft.com/?url=https://example.com'
assert 'liens' not in modules_for('Jean Dupont') and 'entreprise' not in modules_for('48.8584, 2.2945')
err(lambda: run('liens', '-rf', None, no_net))  # tiret initial refusé sauf coordonnées
assert all(x['confidence'] == 'possible' for x in run('liens', 'example.com', None, no_net))
print('OK - liens pré-remplis (crypto, IP, domaine, coordonnées)')


# --- relecture : formes JSON inattendues, DNS bloqué, budget analytics ---
for name, tgt in (('ipwhois', '8.8.8.8'), ('ransomlook', 'example.com'), ('entreprise', 'michelin'),
                  ('torrelay', '8.8.8.8')):
    for shape in (b'[]', b'"x"', b'{"data": "x", "relays": [1, "a"], "posts": [3], "results": ["r", {"siege": 4}]}'):
        res = run(name, tgt, None, lambda u, h, s=shape: s)
        assert isinstance(res, list), (name, shape)
doh_calls = []


def blocked_dns(url, headers):
    if 'dnstwister' in url:
        return json.dumps({'fuzzy_domains': [{'fuzzer': 'Addition', 'domain': f'example{i}.com'} for i in range(50)]}).encode()
    doh_calls.append(url)
    raise urllib.error.URLError('bloqué')


err(lambda: run('typosquat', 'example.com', None, blocked_dns))
assert len(doh_calls) == 4, len(doh_calls)  # arrêt après la 1re vague au lieu de 50 délais
for name in ('analytics', 'wayback'):  # CDX de forme inattendue
    for shape in (b'{}', b'5', b'{"a": 1}'):
        assert isinstance(run(name, 'example.com', None, lambda u, h, s=shape: s), list), (name, shape)
print('OK - robustesse des modules (JSON, DNS bloqué)')
