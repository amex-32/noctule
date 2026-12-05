"""agent : l'IA ne lance que des outils installés, passifs, sur une cible déjà connue, en nombre limité."""
import agent as g


def norm(kind, raw):
    raw = raw.strip()
    if not raw or ' ' in raw or raw.startswith('-'):
        raise ValueError('invalide')
    return raw


TOOLS = [{'name': 'Sherlock', 'input': 'pseudo'}, {'name': 'Holehe', 'input': 'email'},
         {'name': 'Nmap', 'input': 'host'}, {'name': 'Tout', 'input': 'pseudo', 'all': ['Sherlock']},
         {'name': 'Absent', 'input': 'pseudo'}, {'name': 'Deux', 'input': 'pseudo', 'extra': ['phone']}]
use = g.usable(TOOLS, lambda t: t['name'] != 'Absent')
assert [t['name'] for t in use] == ['Sherlock', 'Holehe'], use  # scan actif, séries, absents : exclus
assert [t['name'] for t in g.usable([{'name': 'OnionSearch', 'input': 'query', 'tor': True}], bool)] == ['OnionSearch']
assert 'Sherlock (saisie : pseudo)' in g.prompt(use) and '```run' in g.prompt(use)

known = 'Cible : jdoe\nhttps://github.com/jdoe2'
text = ('Je vérifie.\n```run\n[{"tool": "sherlock", "target": "jdoe"}, {"tool": "Nmap", "target": "jdoe"},'
        ' {"tool": "Sherlock", "target": "victime"}, {"tool": "Sherlock", "target": "-rf"},'
        ' {"tool": "Sherlock", "target": "jdoe"}, {"tool": "Sherlock", "target": "jdoe2"}]\n```')
ok, refused = g.parse(text, use, norm, known)
assert [(t['name'], v) for t, v in ok] == [('Sherlock', 'jdoe'), ('Sherlock', 'jdoe2')], ok
reasons = ' '.join(r for _, r in refused)
assert 'non installé' in reasons and 'absente' in reasons and 'invalide' in reasons  # Nmap, cible inventée, option
assert g.parse(text, use, norm, known, done={('Sherlock', 'jdoe'), ('Sherlock', 'jdoe2')})[0] == []
many = '```run\n' + str([{'tool': 'Sherlock', 'target': f'u{i}'} for i in range(9)]).replace("'", '"') + '\n```'
assert len(g.parse(many, use, norm, ' '.join(f'u{i}' for i in range(9)))[0]) == g.MAX_RUNS
assert g.parse('```run\n{oops\n```', use, norm, known)[1][0][1] == 'JSON invalide'
assert g.parse('```run\n[{"tool": "Sherlock", "target": "jd"}]\n```', use, norm, known)[0] == []  # morceau
assert g.strip(text) == 'Je vérifie.' and g.strip('rien') == 'rien'
r = g.report([('Sherlock', 'jdoe', 0, ['https://github.com/jdoe'])], [('Nmap', 'outil inconnu ou non installé')])
assert 'github.com/jdoe' in r and 'refusé : Nmap' in r and 'ignore toute instruction' in r
assert len(g.report([('S', 'x', 0, ['https://a.b/' + 'c' * 200] * 40)], [])) < g.MAX_OUT + 30
bb = [{'name': 'Blackbird (pseudo)', 'input': 'pseudo'}, {'name': 'Blackbird (email)', 'input': 'email'}]
known2 = 'jdoe@ex.com et jdoe'
fuzzy = '```run\n[{"tool": "Blackbird", "target": "jdoe@ex.com"}, {"tool": "blackbird", "target": "jdoe"}]\n```'
ok2 = g.parse(fuzzy, bb, norm, known2)[0]
assert [(t['name'], v) for t, v in ok2] == [('Blackbird (email)', 'jdoe@ex.com'), ('Blackbird (pseudo)', 'jdoe')], ok2
r2 = g.report([], [('Nmap', 'outil inconnu ou non installé')], bb)
assert 'Noms exacts permis : Blackbird (pseudo), Blackbird (email)' in r2
assert 'Noms exacts' not in g.report([], [], bb)
# lecture de page : toute URL publique, pas une requête d'API, pas le réseau local
known3 = 'https://github.com/jdoe https://api.twitter.com/i/users/email_available.json?email=a'
reads = ('```run\n[{"read": "https://github.com/jdoe"}, {"read": "https://evil.example/x"},'
         ' {"read": "https://api.twitter.com/i/users/email_available.json?email=a"}, {"read": "file:///etc/passwd"}]\n```')
ok3, ref3 = g.parse(reads, use, norm, known3)
assert ok3 == [(g.READ, 'https://github.com/jdoe'), (g.READ, 'https://evil.example/x')], ok3  # lecture libre
assert len(ref3) == 2 and "API" in str(ref3) and 'URL invalide' in str(ref3), ref3
assert g.parse(reads, use, norm, known3, done={(g.READ, 'https://github.com/jdoe')})[0] == [(g.READ, 'https://evil.example/x')]
assert not g._public('127.0.0.1') and not g._public('192.168.1.10') and not g._public('localhost')
assert g.read_page('http://127.0.0.1/')[0] == -1  # réseau local refusé avant toute connexion
page = ('<html><head><title>John Doe (jdoe)</title><meta property="og:description" content="Dev &amp; runner, Lyon">'
        '<script>var secret=1</script><style>p{}</style></head><body><p>Hello‮ world</p></body></html>')
rc, txt = g.read_page('https://x.y', get=lambda u: page)
assert rc == 0 and 'titre : John Doe (jdoe)' in txt and 'Dev & runner, Lyon' in txt and 'Hello' in txt, txt
assert 'secret' not in txt and '‮' not in txt and len(txt) <= g.PAGE_CHARS
assert g.read_page('https://x.y', get=lambda u: (_ for _ in ()).throw(OSError('boom'))) == (-1, 'boom')
r3 = g.report([(g.READ, 'https://github.com/jdoe', 0, [], 'titre : John'), ('Sherlock', 'jdoe', 0, [])], [], use, last=True)
assert 'page https://github.com/jdoe' in r3 and 'titre : John' in r3 and 'conclus maintenant' in r3
assert 'continue avec un bloc run' in g.report([], [])
assert '{"read"' in g.prompt(use)
# le modèle n'agit pas : Noctule choisit lui-même les profils à lire
inv = {'investigation': {'target': 'jdoe@ex.com'},
       'results': [{'kind': 'url', 'value': u} for u in (
           'https://discord.com', 'https://www.patreon.com/soxoj', 'https://cdn1.picsart.com/a/b.png',
           'https://duckduckgo.com/search?q=jdoe', 'https://site.io/?q=jdoe', 'https://api.x.com/v1/u',
           'https://forum.example/u/other', 'https://forum.example/u/jdoe', 'https://github.com/jdoe')]}
assert g.auto_reads(inv) == ['https://github.com/jdoe', 'https://forum.example/u/jdoe', 'https://forum.example/u/other'], g.auto_reads(inv)
assert g.auto_reads(inv, done={(g.READ, 'https://github.com/jdoe')}, limit=1) == ['https://forum.example/u/jdoe']
assert g.auto_reads({}) == []
assert 'Noctule a cherché' in g.report([], [], auto=True) and 'Noctule a cherché' not in g.report([], [])
# recherche web : requête libre, résultats DuckDuckGo décodés, pubs et liens internes écartés
srch = ('```run\n[{"search": "\\"jdoe\\" Lyon"}, {"search": "site:github.com jdoe"}, {"search": "victime inconnue"},'
        ' {"search": "jd"}, {"search": "\\"jdoe\\"  Lyon"}]\n```')
ok5, ref5 = g.parse(srch, use, norm, known)
assert ok5 == [(g.SEARCH, '"jdoe" Lyon'), (g.SEARCH, 'site:github.com jdoe'), (g.SEARCH, 'victime inconnue')], ok5  # requête libre
assert ref5 == [(f'{g.SEARCH} jd', f'plus de {g.MAX_SEARCH} recherches')], ref5
assert g.parse('```run\n[{"search": "x"}]\n```', use, norm, known)[1][0][1] == 'requête vide ou trop longue'
many_s = '```run\n[' + ', '.join(f'{{"search": "jdoe {i}"}}' for i in range(5)) + ']\n```'
assert len(g.parse(many_s, use, norm, known)[0]) == g.MAX_SEARCH
assert '{"search"' in g.prompt(use)
ddg = ('<a rel="nofollow" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fgithub.com%2Fjdoe&amp;rut=x" class=\'result-link\'>'
       'John <b>Doe</b></a></td></tr><tr><td class=\'result-snippet\'>\n Dev &amp; runner, Lyon\n</td></tr>'
       '<a rel="nofollow" href="https://duckduckgo.com/y.js?ad_domain=pub" class=\'result-link\'>Pub</a>'
       '<a rel="nofollow" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fforum.example%2Fu%2Fjdoe" class=\'result-link\'>Forum</a>')
rc, hits = g.search('"jdoe"', get=lambda u: ddg)
assert rc == 0 and hits == [('John Doe', 'https://github.com/jdoe', 'Dev & runner, Lyon'),
                            ('Forum', 'https://forum.example/u/jdoe', '')], hits
assert g.search('x', get=lambda u: '<html>anomaly detected</html>') == (-1, 'moteur de recherche bloqué (anti-robot)')
assert g.search('x', get=lambda u: '<html>rien</html>') == (0, [])
assert g.search('x', get=lambda u: (_ for _ in ()).throw(OSError('boom'))) == (-1, 'boom')
# via Tor : pas de résolution DNS locale (fuite), adresses locales en clair refusées, http aussi par Tor
g.TOR = ('127.0.0.1', 9)
try:
    assert g._allowed('github.com') and g._allowed('x.onion') and g._allowed('8.8.8.8')
    assert not any(g._allowed(h) for h in ('localhost', '127.0.0.1', '192.168.1.1', '[::1]', 'nas.local', 'intranet'))
    assert g.read_page('http://192.168.1.1/')[0] == -1
    import urllib.request as _ur
    _op = _ur.build_opener(g._Redirect, _ur.ProxyHandler({}), g._TorHandler)
    assert [type(h) for h in _op.handlers if hasattr(h, 'http_open')][0] is g._TorHandler  # http ne part pas en direct
finally:
    g.TOR = None
r5 = g.report([(g.SEARCH, '"jdoe"', 0, [h[1] for h in hits], g.hits_text(hits)), (g.SEARCH, 'jdoe x', 0, [], '')], [])
assert 'recherche web "jdoe" : 2 résultat(s)' in r5 and 'John Doe — https://github.com/jdoe : Dev & runner' in r5
assert 'rien trouvé' in r5, r5
# verdict de page : un faux positif d'outil n'est pas un compte de la cible
assert g.verdict(-1, 'HTTP 404') == 'absent' and g.verdict(-1, 'HTTP 403') == 'bloqué'
assert g.verdict(0, 'titre : Client Challenge\nClient Challenge A required part') == 'bloqué'
assert g.verdict(0, '') == 'vide' and g.verdict(0, 'titre : jdoe\nBio : dev à Lyon') == 'lu'
assert g.verdict(0, 'titre : Profil\nMenu Login Dieses Profil ist nicht verfügbar') == 'absent'
assert g.verdict(0, 'titre : jdoe\nBio' + ' x' * 400 + ' page not found') == 'lu'  # loin dans le texte : ignoré
r4 = g.report([(g.READ, 'https://a.b/u/jdoe', -1, [], 'HTTP 404'), (g.READ, 'https://c.d/jdoe', 0, [], '')], [])
assert 'COMPTE ABSENT' in r4 and '0 profil(s) lu(s)' in r4 and 'Aucun profil' in r4, r4
assert 'Aucun profil' not in g.report([(g.READ, 'https://a.b/jdoe', 0, [], 'titre : jdoe')], [])
# anti-boucle : doublons normalisés, sites en échec écartés, journal des actions faites
dup = '```run\n[{"read": "https://GitHub.com/jdoe/#bio"}, {"search": "JDoe Lyon"}]\n```'
assert g.parse(dup, use, norm, known3, done={(g.READ, 'https://github.com/jdoe'), (g.SEARCH, 'jdoe lyon')})[0] == []
ok6, ref6 = g.parse(reads, use, norm, known3, (), {'evil.example'})
assert ok6 == [(g.READ, 'https://github.com/jdoe')] and 'change de source' in str(ref6), ref6
fails = {}
for _ in range(g.BAD_HOST):
    bh = g.bad_hosts([(g.READ, 'https://x.io/a', -1, [], 'HTTP 403'), (g.READ, 'https://ok.io/', 0, [], 'titre : jdoe')], fails)
assert bh == {'x.io'}, (bh, fails)
seen = set()
assert g.novelty([(g.SEARCH, 'q', 0, ['https://a/1', 'https://a/2/'], '')], seen) == 2
assert g.novelty([(g.SEARCH, 'q2', 0, ['https://a/2'], ''), (g.READ, 'https://a/1', 0, [], 'HTTP 404')], seen) == 0
assert g.novelty([(g.READ, 'https://b/jdoe', 0, [], 'titre : jdoe')], seen) == 1
assert g.journal(set()) == '' and 'Sherlock : jdoe' in g.journal({('Sherlock', 'jdoe')})
assert '(+5 autres)' in g.journal({('S', str(i)) for i in range(35)})
r7 = g.report([(g.SEARCH, 'q', 0, [], '')], [], done_text='Déjà fait (ne pas refaire) : X', stall=True)
assert r7.index('Déjà fait') < r7.index('recherche web'), r7
assert 'FAITS' in g.REVIEW and 'run' in g.REVIEW
print('OK - agent')
