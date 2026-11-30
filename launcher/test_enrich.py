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
assert modules_for('example.com') == ['dns', 'rdap', 'crtsh', 'wayback']
assert modules_for('a@b.fr') == ['hibp']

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

print('OK - enrichissement')
