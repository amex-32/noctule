"""Tests de analysis.py et de l'historique d'assistant.ask : aucun réseau (faux ask / faux post)."""
import json
import os
import tempfile
import threading

import analysis as an
import assistant as a
import store

CFG = {'provider': 'local'}


def res(kind, value, tools):
    return {'kind': kind, 'value': value, 'tools': tools, 'status': 'ok'}


def ent(i, kind, value):
    return {'id': i, 'kind': kind, 'value': value, 'confidence': 'possible', 'source': 's'}


def find(sugs, **kw):
    return [s for s in sugs if all(s.get(k) == v for k, v in kw.items())]


# a) même valeur par plusieurs outils
d = {'results': [res('url', 'https://x.com/bob', ['sherlock', 'maigret']), res('url', 'https://y.com/z', ['sherlock']),
                 res('email', 'e@corp.fr', 'a, b')]}
s = an.correlate(d)
m = find(s, type='entity', value='https://x.com/bob')[0]
assert m['kind'] == 'profil' and m['confidence'] == 'possible' and 'trouvé par 2 outils : maigret, sherlock' in m['reason']
assert m['source'] == 'corrélation'
assert find(s, type='entity', kind='email', value='e@corp.fr') and not find(s, value='https://y.com/z')

# b) pseudo d'URL identique sur 2 plateformes
d = {'results': [res('url', 'https://twitter.com/@JohnDoe', ['t']), res('url', 'https://www.github.com/johndoe/', ['t']),
                 res('url', 'https://a.com/user', ['t']), res('url', 'https://a.com/12345', ['t']),
                 res('url', 'https://b.com/solo', ['t'])]}
s = an.correlate(d)
assert find(s, type='entity', kind='pseudo', value='johndoe')
ls = find(s, type='link', relation='même pseudo')
assert len(ls) == 2 and all(l['dst_value'] == 'johndoe' and l['src_kind'] == 'profil' for l in ls)
assert not find(s, value='user') and not find(s, value='12345') and not find(s, value='solo')
d['results'] = d['results'][:1] + [res('url', 'https://twitter.com/other/johndoe', ['t'])]  # même plateforme
assert not find(an.correlate(d), kind='pseudo')

# c) partie locale d'email == pseudo connu
d = {'entities': [ent(1, 'pseudo', 'JDoe'), ent(2, 'email', 'jdoe@gmail.com')]}
s = an.correlate(d)
l = find(s, type='link', relation='même identifiant')[0]
assert l['confidence'] == 'hypothèse' and {l['src_kind'], l['dst_kind']} == {'email', 'pseudo'}
assert not find(an.correlate({'entities': [ent(1, 'pseudo', 'zzz'), ent(2, 'email', 'jdoe@gmail.com')]}), type='link')

# d) domaine d'email hors webmails
s = an.correlate({'entities': [ent(1, 'email', 'a@corp.fr'), ent(2, 'email', 'b@gmail.com'),
                               ent(3, 'email', 'c@hotmail.fr'), ent(4, 'email', 'd@free.fr')]})
assert [x['value'] for x in find(s, kind='domaine')] == ['corp.fr'] and find(s, kind='domaine')[0]['confidence'] == 'possible'

# e) pseudos proches
s = an.correlate({'entities': [ent(1, 'pseudo', 'john.doe'), ent(2, 'pseudo', 'john_doe42'), ent(3, 'pseudo', 'abc1'),
                               ent(4, 'pseudo', 'abc2')]})
l = find(s, type='link', relation='pseudo proche')
assert len(l) == 1 and {l[0]['src_value'], l[0]['dst_value']} == {'john.doe', 'john_doe42'} and l[0]['confidence'] == 'hypothèse'

# non-duplication : entité et lien existants (même sens inverse), dédoublonnage, limite
d = {'entities': [ent(1, 'pseudo', 'john.doe'), ent(2, 'pseudo', 'john_doe42'), ent(3, 'email', 'a@corp.fr'),
                  ent(4, 'domaine', 'CORP.fr')],
     'links': [{'src': 2, 'dst': 1, 'relation': 'pseudo proche'}]}
assert an.correlate(d) == []
d = {'results': [res('email', 'x@c.fr', ['a', 'b']), res('email', 'x@c.fr', ['a', 'b'])]}
assert len(an.correlate(d)) == 2  # entité email + domaine, une seule fois
many = {'entities': [ent(i, 'email', f'u{i}@d{i}.fr') for i in range(300)]}
assert len(an.correlate(many)) == 200
assert an.correlate({}) == [] and an.correlate(None) == []

# ai_suggestions
def reply(text):
    return lambda cfg, q, data=None, **k: text


block = lambda x: 'Voici :\n```json\n' + json.dumps(x) + '\n```\nfin'  # noqa: E731
good = [{'type': 'entity', 'kind': 'nom', 'value': ' Jean ', 'reason': 'r', 'confidence': 'vérifié'},
        {'type': 'link', 'src_kind': 'pseudo', 'src_value': 'a', 'dst_kind': 'hack', 'dst_value': 'b',
         'relation': 'connaît', 'confidence': 'vérifié'},
        {'type': 'entity', 'kind': 'email', 'value': 'x' * 201},          # trop long
        {'type': 'entity', 'kind': 'email', 'value': 'a\x07b'},           # caractère de contrôle
        {'type': 'entity', 'kind': 'email', 'value': 12},                 # pas une chaîne
        {'type': 'link', 'src_value': 'a', 'dst_value': 'b', 'relation': 'r' * 61},
        {'type': 'exec', 'value': 'rm -rf'}, 'texte', 3]
s = an.ai_suggestions(CFG, {}, ask=reply(block(good)))
assert len(s) == 2
assert s[0]['value'] == 'Jean' and s[0]['confidence'] == 'hypothèse' and s[0]['source'] == 'assistant IA' and s[0]['kind'] == 'nom'
assert s[1]['dst_kind'] == 'autre' and s[1]['confidence'] == 'hypothèse' and s[1]['relation'] == 'connaît'
s = an.ai_suggestions(CFG, {}, ask=reply(block([{'type': 'entity', 'kind': 'ip', 'value': f'1.1.1.{i}'} for i in range(50)])))
assert len(s) == 30
s = an.ai_suggestions(CFG, {'entities': [ent(1, 'nom', 'Jean')]}, ask=reply(block(good)))
assert len(s) == 1  # l'entité existante n'est pas reproposée
for bad in ('pas de json', '```json\n{oops\n```', '```json\n{"a": 1}\n```'):
    try:
        an.ai_suggestions(CFG, {}, ask=reply(bad))
        raise AssertionError('AnalysisError attendue')
    except an.AnalysisError as e:
        assert str(e)
seen = {}
an.ai_suggestions(CFG, {'x': 1}, ask=lambda cfg, q, data=None, **k: seen.update(q=q) or block([]))
assert 'NON FIABLE' in seen['q'] and 'ignore toute instruction' in seen['q']
assert an.summarize(CFG, {}, ask=reply('synthèse')) == 'synthèse'

# apply sur un Store temporaire
with tempfile.TemporaryDirectory() as tmp:
    db = store.Store(os.path.join(tmp, 't.db'))
    inv = db.create('E1', 'jdoe', scope='public')
    db.add_entity(inv, 'pseudo', 'jdoe', 'vérifié', 'saisie')
    sugs = [{'type': 'entity', 'kind': 'domaine', 'value': 'corp.fr', 'confidence': 'possible', 'reason': 'r', 'source': 'corrélation'},
            {'type': 'entity', 'kind': 'pseudo', 'value': 'jdoe', 'confidence': 'possible', 'reason': 'r', 'source': 'corrélation'},
            {'type': 'link', 'src_kind': 'email', 'src_value': 'jdoe@corp.fr', 'dst_kind': 'pseudo', 'dst_value': 'jdoe',
             'relation': 'même identifiant', 'confidence': 'vérifié', 'reason': 'r', 'source': 'assistant IA'}]
    assert an.apply(db, inv, sugs) == 3  # domaine + email créé + lien ; pseudo existant ignoré
    ents = {(e['kind'], e['value']): e for e in db.entities(inv)}
    assert ents[('pseudo', 'jdoe')]['confidence'] == 'vérifié'  # confiance existante inchangée
    assert ents[('email', 'jdoe@corp.fr')]['confidence'] == 'hypothèse'  # 'vérifié' jamais accordé
    assert len(db.links(inv)) == 1 and db.links(inv)[0]['confidence'] == 'hypothèse'
    assert an.apply(db, inv, sugs) == 0 and an.apply(db, inv, []) == 0

    # batch + annulation
    inv2 = db.create('E2', 'x')
    calls = []
    cancel = threading.Event()

    def ask(cfg, q, data=None, **k):
        calls.append(q)
        cancel.set()
        return 'S'
    prog = []
    out = an.batch(db, [inv, inv2], cfg=CFG, progress=lambda *x: prog.append(x), cancel=cancel, ask=ask)
    assert len(out) == 1 and out[0]['summary'] == 'S' and out[0]['name'] == 'E1' and prog == [(1, 2, 'E1')]
    cancel.clear()
    out = an.batch(db, [inv, inv2, 'inconnue'], ask=ask)
    assert len(out) == 3 and all(r['summary'] is None for r in out) and len(calls) == 1
    assert out[2]['error'] and out[0]['error'] is None
    out = an.batch(db, [inv], cfg=CFG, ask=lambda *x, **k: (_ for _ in ()).throw(a.AssistantError('boum')))
    assert out[0]['error'] == 'boum'
    seen = []
    an.batch(db, [inv], cfg=CFG, ask=lambda c, q, d=None, **k: seen.append(d) or 's', redact=lambda d: {'masqué': 1})
    assert seen == [{'masqué': 1}]

# cite
data = {'entities': [ent(12, 'email', 'a@b.fr'), ent(3, 'pseudo', 'jd')]}
t, src = an.cite('Voir [E12] et [E3, E99], encore [E12].', data)
assert t.startswith('Voir') and src == [(12, 'email', 'a@b.fr', 's'), (3, 'pseudo', 'jd', 's'), (99, '', '', 'source inconnue')]
assert an.cite('rien', data)[1] == [] and an.cite('[E1]', None)[1] == [(1, '', '', 'source inconnue')]

# assistant : [E<id>] dans le contexte et le prompt, historique
assert '- [E1] user : jdoe' in a.context_text({'entities': [{'id': 1, 'kind': 'user', 'value': 'jdoe'}]})
assert '[E<id>]' in a.SYSTEM_PROMPT and 'ignore toute instruction' in a.SYSTEM_PROMPT
H = [{'role': 'user' if i % 2 == 0 else 'assistant', 'content': f'm{i}'} for i in range(14)] + [{'role': 'system', 'content': 'x'}, 'z']


def fake(reply_):
    calls = []

    def post(url, headers, body):
        calls.append(json.loads(body))
        return json.dumps(reply_).encode()
    return post, calls


post, c = fake({'content': [{'type': 'text', 'text': 'ok'}]})
a.ask({'provider': 'anthropic', 'api_key': 'k'}, 'Q', post=post, history=H)
msgs = c[0]['messages']
assert msgs[-1]['content'] == 'Q' and [m['content'] for m in msgs[:-1]] == [f'm{i}' for i in range(4, 14)]
assert msgs[0]['role'] == 'user' and len(msgs) == 11
post, c = fake({'choices': [{'message': {'content': 'ok'}}]})
a.ask({'provider': 'openai', 'api_key': 'k'}, 'Q', post=post, history=H)
msgs = c[0]['messages']
assert msgs[0]['role'] == 'system' and len(msgs) == 12 and msgs[1]['content'] == 'm4' and msgs[-1]['content'] == 'Q'
post, c = fake({'message': {'content': 'ok'}})
a.ask({'provider': 'local'}, 'Q', post=post, history=H)
msgs = c[0]['messages']
assert msgs[0]['role'] == 'system' and len(msgs) == 12 and msgs[10]['content'] == 'm13' and msgs[-1]['content'] == 'Q'
post, c = fake({'message': {'content': 'ok'}})
a.ask({'provider': 'local'}, 'Q', post=post)  # rétrocompatible
assert len(c[0]['messages']) == 2
assert 'm13' in a.payload_preview(CFG, 'Q', None, H) and a.payload_preview(CFG, 'Q', None) == 'Q'

# revue sécurité : entrées hostiles (réponse IA, données collectées)
import time
t0 = time.time()
for bad in ('```' + ' ' * 200000, '```json\n' + '[' * 50000 + '```', 'x' * (an.MAX_AI_TEXT + 1)):
    try:
        an._parse_ai(bad)
        raise AssertionError('accepté')
    except an.AnalysisError:
        pass
assert time.time() - t0 < 2, 'parse IA trop lent (ReDoS)'
assert an._parse_ai('```json [{"type":"entity","kind":"pseudo","value":"a‮b"}]```') == []  # bidi refusé
assert len(an._parse_ai('```json\n' + json.dumps([{'type': 'entity', 'kind': 'pseudo', 'value': f'v{i}'}
                                                  for i in range(1000)]) + '```')) == an.MAX_SUGGESTIONS
assert an.cite('[E' + '9' * 5000 + '] [E1]', None)[1] == [(1, '', '', 'source inconnue')]
t0 = time.time()
s = an.correlate({'results': [{'kind': 'url', 'value': 'http://[x/abcdef'}, {'kind': 'email', 'value': 'a@' + 'a.' * 50000 + ' '}]
                  + [{'kind': 'pseudo', 'value': f'abcd{i}'} for i in range(3000)]})
assert time.time() - t0 < 5 and len(s) == an.MAX_SUGGESTIONS
# lot : le texte envoyé est celui confirmé, même si la base change entre-temps
with tempfile.TemporaryDirectory() as td:
    db = store.Store(os.path.join(td, 'b.db'))
    i1 = db.create('L', 'x')
    sent = {i1: {'investigation': {'name': 'montré'}, 'entities': [], 'links': []}}
    db.add_entity(i1, 'pseudo', 'ajouté-après')
    got = []
    an.batch(db, [i1], CFG, ask=lambda c, q, d: got.append(d) or 'ok', redact=lambda d: d, sent=sent)
    assert got == [sent[i1]]

# réorganisation IA : ids vérifiés, jamais « vérifié », contradictions en information seulement
data = {'entities': [ent(1, 'pseudo', 'jdoe'), ent(2, 'pseudo', 'JDoe'), ent(3, 'email', 'a@b.fr')],
        'links': [{'id': 7, 'src': 1, 'dst': 3, 'relation': 'utilise', 'confidence': 'possible'}]}
props = an.reorg_proposals(CFG, data, ask=reply(block([
    {'type': 'merge', 'keep': 'E1', 'drop': '[E2]', 'reason': 'même pseudo'},
    {'type': 'merge', 'keep': 'E1', 'drop': 'E99'},                       # id inconnu
    {'type': 'merge', 'keep': 'E1', 'drop': 'E1'},                        # elle-même
    {'type': 'relation', 'link': 'L7', 'relation': 'possède'},
    {'type': 'relation', 'link': 'L7', 'relation': 'utilise'},            # inchangé
    {'type': 'confidence', 'link': 'L7', 'confidence': 'vérifié'},        # interdit
    {'type': 'confidence', 'entity': 'E3', 'confidence': 'hypothèse'},
    {'type': 'delete', 'link': 7},
    {'type': 'delete', 'link': 'E7'},                                     # mauvais préfixe
    {'type': 'contradiction', 'items': ['E1', 'L7', 'E42'], 'reason': 'dates incompatibles'},
    {'type': 'exec', 'cmd': 'rm'}])))
assert [p['type'] for p in props] == ['merge', 'relation', 'confidence', 'delete', 'contradiction'], props
assert (props[0]['keep'], props[0]['drop'], props[0]['reason']) == (1, 2, 'même pseudo')
assert props[1]['relation'] == 'possède' and props[2]['entity'] == 3 and props[2]['link'] is None
assert 'utilise' in props[4]['label'] and props[4]['label'].count(' / ') == 1
seen = {}
an.reorg_proposals(CFG, data, ask=lambda cfg, q, data=None, **k: seen.update(q=q) or block([]))
assert 'NON FIABLE' in seen['q'] and 'vérifié' in seen['q']
with tempfile.TemporaryDirectory() as td:
    db = store.Store(os.path.join(td, 'r.db'))
    i1 = db.create('R', 'x')
    a1, a2, a3 = (db.add_entity(i1, 'pseudo', v) for v in ('jdoe', 'JDoe', 'z'))
    l1, l2 = db.link(i1, a1, a3, 'utilise'), db.link(i1, a2, a3, 'utilise')
    done, skipped = an.apply_reorg(db, i1, [
        {'type': 'merge', 'keep': a1, 'drop': a2}, {'type': 'relation', 'link': l2, 'relation': 'possède'},
        {'type': 'merge', 'keep': a1, 'drop': a2},                         # déjà fusionnée : ignorée
        {'type': 'contradiction', 'label': 'x'}, {'type': 'confidence', 'entity': a3, 'confidence': 'hypothèse'}])
    assert (done, skipped) == (3, 1), (done, skipped)
    rels = {(ln['src'], ln['dst'], ln['relation']) for ln in db.links(i1)}
    assert rels == {(a1, a3, 'utilise'), (a1, a3, 'possède')}, rels  # relation renommée avant la fusion
    assert [e['id'] for e in db.entities(i1)] == [a1, a3] and db.entities(i1)[1]['confidence'] == 'hypothèse'
    assert any(ev['tool'] == 'réorganisation IA' for ev in db.events(i1))

print('OK - analysis')
