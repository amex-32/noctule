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
print('OK - agent')
