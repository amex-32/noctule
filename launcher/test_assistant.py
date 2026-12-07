import io
import json
import urllib.error

import assistant as a

DATA = {
    'investigation': {'name': 'E1', 'target': 'jdoe', 'scope': 'public', 'notes': 'n'},
    'results': [{'kind': 'user', 'value': 'jdoe', 'tools': ['sherlock'], 'status': 'ok'}],
    'entities': [{'id': 1, 'kind': 'user', 'value': 'jdoe', 'confidence': 'haute', 'source': 'sherlock'},
                 {'id': 2, 'kind': 'mail', 'value': 'j@x.fr', 'confidence': 'basse', 'source': 'h'}],
    'links': [{'src': 1, 'dst': 2, 'relation': 'utilise', 'confidence': 'basse', 'source': 'h'}],
    'events': [{'ts': str(i), 'kind': 'run', 'tool': 't', 'detail': 'd'} for i in range(50)],
}


def fake(reply, calls):
    def post(url, headers, body):
        calls.append((url, headers, json.loads(body)))
        return json.dumps(reply).encode()
    return post


def raiser(exc):
    def post(url, headers, body):
        raise exc
    return post


def err(cfg, exc):
    try:
        a.ask(cfg, 'q', post=raiser(exc))
    except a.AssistantError as e:
        return str(e)
    raise AssertionError('pas d\'erreur')


# anthropic
c = []
cfg = {'provider': 'anthropic', 'api_key': 'sk-SECRET'}
r = a.ask(cfg, 'Qui ?', DATA, post=fake({'content': [{'type': 'thinking'}, {'type': 'text', 'text': 'A'}, {'type': 'text', 'text': 'B'}]}, c))
url, h, b = c[0]
assert r == 'AB'
assert url == 'https://api.anthropic.com/v1/messages'
assert h['x-api-key'] == 'sk-SECRET' and h['anthropic-version'] and h['content-type'] == 'application/json'
assert b['model'] == 'claude-sonnet-5-5' and b['system'] == a.SYSTEM_PROMPT and b['max_tokens'] > 0
assert 'jdoe' in b['messages'][0]['content'] and 'Qui ?' in b['messages'][0]['content']

# gemini : API compatible OpenAI de Google
c = []
r = a.ask({'provider': 'gemini', 'api_key': 'g'}, 'q', post=fake({'choices': [{'message': {'content': 'ok'}}]}, c))
url, h, b = c[0]
assert r == 'ok' and url == 'https://generativelanguage.googleapis.com/v1beta/openai/chat/completions'
assert h['Authorization'] == 'Bearer g' and b['model'] == 'gemini-3.8-flash' and a.is_external({'provider': 'gemini'})
try:
    a.ask({'provider': 'gemini'}, 'q', post=fake({}, []))
    raise AssertionError('clé absente acceptée')
except a.AssistantError:
    pass

# openai
c = []
r = a.ask({'provider': 'openai', 'api_key': 'k'}, 'q', post=fake({'choices': [{'message': {'content': 'ok'}}]}, c))
url, h, b = c[0]
assert r == 'ok' and url == 'https://api.openai.com/v1/chat/completions'
assert h['Authorization'] == 'Bearer k' and b['model'] == 'gpt-4.1-mini'
assert b['messages'][0] == {'role': 'system', 'content': a.SYSTEM_PROMPT}
assert b['messages'][1]['content'] == 'q'  # data None = question seule

# local
c = []
assert a.ask({'provider': 'local'}, 'q', post=fake({'message': {'content': 'x'}}, c)) == 'x'
url, h, b = c[0]
assert url == 'http://localhost:11434/api/chat' and 'Authorization' not in h and b['model'] == 'qwen3:8b'
assert b['stream'] is True and b['keep_alive'] == '5m' and b['messages'][0]['role'] == 'system'
assert b['options']['num_ctx'] >= 8192  # contexte élargi (selon la RAM) : Ollama coupe sinon à 2-4k jetons
assert a.num_ctx({'num_ctx': '24576'}) == 24576 and a.num_ctx({'num_ctx': '99'}) in (8192, a.NUM_CTX, 32768)
_flux = (b'{"message": {"content": "", "thinking": "hmm"}, "done": false}\n'
         b'{"message": {"content": "Bon"}, "done": false}\n{"message": {"content": "jour"}, "done": false}\n'
         b'{"message": {"content": ""}, "done": true, "eval_count": 20, "eval_duration": 2000000000, "load_duration": 3e9}\n')
assert a.ask({'provider': 'local'}, 'q', post=lambda *x: _flux) == 'Bonjour'  # flux : morceaux recollés, réflexion ignorée
assert a.LAST_STATS == {'tokens': 20, 'tok_s': 10.0, 'load_s': 3.0}, a.LAST_STATS
try:
    a.ask({'provider': 'local'}, 'q', post=lambda *x: b'{"error": "model runner crashed"}\n')
    raise AssertionError('erreur en flux ignorée')
except a.AssistantError as e:
    assert 'crashed' in str(e)
assert b['think'] is True  # mode réflexion actif, le raisonnement <think> est retiré de la réponse
_sent = []
def _old_ollama(u, h, body):
    _sent.append(json.loads(body))
    if 'think' in _sent[-1]:
        raise urllib.error.HTTPError(u, 400, 'bad', {}, io.BytesIO(b'{"error":"think"}'))
    return b'{"message": {"content": "ok"}}'
assert a.ask({'provider': 'local'}, 'q', post=_old_ollama) == 'ok' and len(_sent) == 2  # refus : renvoyée sans l'option
for raw in ('<think>hmm</think>\nRéponse', 'hmm, réflexion\n</think>\n\nRéponse'):  # qwen3 : raisonnement retiré
    assert a.ask({'provider': 'local'}, 'q', post=fake({'message': {'content': raw}}, [])) == 'Réponse'
c = []  # ancienne config en /v1 : toujours compatible
a.ask({'provider': 'local', 'endpoint': 'http://localhost:11434/v1', 'keep_alive': '0'}, 'q', post=fake({'message': {'content': 'x'}}, c))
assert c[0][0] == 'http://localhost:11434/api/chat' and c[0][2]['keep_alive'] == '0'
c = []
a.ask({'provider': 'openai', 'api_key': 'k', 'endpoint': 'https://h:1/v1/', 'model': 'm'}, 'q', post=fake({'choices': [{'message': {'content': 'x'}}]}, c))
assert c[0][0] == 'https://h:1/v1/chat/completions' and c[0][2]['model'] == 'm'

# is_external
assert a.is_external({'provider': 'anthropic'})
assert a.is_external({'provider': 'openai'})
assert not a.is_external({'provider': 'local'})
assert not a.is_external({'provider': 'local', 'endpoint': 'http://127.0.0.1:1234/v1'})
assert not a.is_external({'provider': 'openai', 'endpoint': 'http://[::1]:8000/v1'})
assert a.is_external({'provider': 'local', 'endpoint': 'https://api.example.com/v1'})

# erreurs HTTP
def http(code, body=b''):
    return urllib.error.HTTPError('u', code, 'm', {}, io.BytesIO(body))

assert 'Clé API refusée' in err(cfg, http(401))
assert 'Clé API refusée' in err(cfg, http(403))
assert 'Limite de requêtes atteinte' in err(cfg, http(429))
# 503 (Gemini surchargé) : réessayé, puis message clair ; réussite si un essai passe
a.RETRY_WAIT = (0, 0)
calls = []


def flaky(u, h, b):
    calls.append(1)
    if len(calls) < 3:
        raise http(503, b'[{"error": {"code": 503, "message": "The model is overloaded."}}]')
    return json.dumps({'choices': [{'message': {'content': 'ok'}}]}).encode()


assert a.ask({'provider': 'gemini', 'api_key': 'g'}, 'q', post=flaky) == 'ok' and len(calls) == 3
calls.clear()
# toujours surchargé : modèles suivants du fournisseur ; la réponse dit lequel a répondu
models = []


def busy_first(u, h, b):
    models.append(json.loads(b)['model'])
    if models[-1] == 'gemini-3.8-flash':
        raise http(503)
    return json.dumps({'choices': [{'message': {'content': 'ok'}}]}).encode()


r = a.ask({'provider': 'gemini', 'api_key': 'g-KEY'}, 'q', post=busy_first)
assert models == ['gemini-3.8-flash'] * 3 + ['gemini-3.6-flash'] and r.endswith('ok') and 'gemini-3.6-flash' in r, (models, r)
# tous surchargés : message avec les modèles essayés et le motif de Google
m = err({'provider': 'gemini', 'api_key': 'g-KEY'}, http(503, b'[{"error": {"message": "The model is overloaded."}}]'))
assert 'surchargé' in m and 'gemini-3.5-flash-lite' in m and 'overloaded' in m, m
# 400 : pas de bascule
models.clear()
try:
    a.ask({'provider': 'gemini', 'api_key': 'g-KEY'}, 'q', post=lambda u, h, b: (models.append(1), (_ for _ in ()).throw(http(400)))[1])
except a.AssistantError:
    pass
assert len(models) == 1
m = err(cfg, http(400, b'[{"error": {"message": "API key not valid"}}]'))
assert 'API key not valid' in m, m
m = err(cfg, http(500, json.dumps({'error': {'message': 'boom sk-SECRET'}}).encode()))
assert '500' in m and 'boom' in m and 'sk-SECRET' not in m
assert 'injoignable' in err(cfg, urllib.error.URLError('x')) and 'api.anthropic.com' in err(cfg, urllib.error.URLError('x'))
assert 'Ollama' in err({'provider': 'local'}, urllib.error.URLError('x'))
m = err({'provider': 'local', 'model': 'qwen3:8b'}, http(404, b'{"error":"model not found"}'))
assert 'qwen3:8b' in m and 'OLLAMA_MODELS' in m
assert 'sk-SECRET' not in err(cfg, urllib.error.URLError('sk-SECRET'))

# clé manquante / désactivé
for bad in ({'provider': 'anthropic'}, {'provider': 'openai', 'api_key': ' '}):
    try:
        a.ask(bad, 'q', post=lambda *x: (_ for _ in ()).throw(AssertionError('requête envoyée')))
        raise AssertionError('attendu')
    except a.AssistantError:
        pass
for off in ({}, {'provider': ''}, None, {'provider': 'zzz'}):
    assert not a.enabled(off)
    try:
        a.ask(off, 'q', post=fake({}, []))
        raise AssertionError('attendu')
    except a.AssistantError:
        pass

# contexte
t = a.context_text(DATA)
assert 'jdoe' in t and 'sherlock' in t and '[haute]' in t and 'j@x.fr' in t
assert 'jdoe --utilise--> j@x.fr' in t
assert t.count('- ') >= 30 and '\n- 19 run' not in t and '- 49 run' in t  # 30 derniers événements
big = a.context_text({'investigation': {'notes': 'x' * 50000}}, max_chars=500)
assert len(big) < 600 and 'tronqué' in big
assert a.context_text({}) == '' and a.context_text(None) == ''
# requêtes d'API des outils (Blackbird) : pas des trouvailles ; pas de rubriques imposées
junk = ['https://api.twitter.com/i/users/email_available.json?email=a%40b.c',
        'https://spclient.wg.spotify.com/signup/public/v1/account?validate=1&email=a@b.c',
        'https://www.eventbriteapi.com/v3/users/lookup/', 'https://pps.services.adobe.com/api/profile/x']
t2 = a.context_text({'results': [{'kind': 'url', 'value': u} for u in junk + ['https://github.com/jdoe']]})
assert 'github.com/jdoe' in t2 and not any(u in t2 for u in junk), t2
t3 = a.context_text({'entities': [{'id': i, 'kind': 'url', 'value': u, 'confidence': 'basse'}
                                  for i, u in enumerate(junk + ['https://github.com/jdoe'])]})
assert 'github.com/jdoe' in t3 and not any(u in t3 for u in junk), t3  # entités filtrées aussi
assert 'Faits (sources citées)' not in a.SYSTEM_PROMPT and 'question posée' in a.SYSTEM_PROMPT
assert a.payload_preview(cfg, 'Qui ?', DATA).endswith('Qui ?') and a.payload_preview(cfg, 'q', None) == 'q'

try:
    a.ask({'provider': 'openai', 'api_key': 'k', 'endpoint': 'http://example.com/v1'}, 'q', post=fake({}, []))
    raise AssertionError('http externe accepté')
except a.AssistantError as e:
    assert 'https' in str(e)

print('OK - assistant')

# délai : 10 min pour Ollama local (chargement + réponse entière), 2 min ailleurs
_seen = []
_orig = a._real_post
a._real_post = lambda u, h, b, timeout=0: (_seen.append(timeout), b'{"message": {"content": "ok"}}')[1]
try:
    a.ask({'provider': 'local', 'endpoint': '', 'model': '', 'api_key': ''}, 'q')
    assert _seen == [a.LOCAL_TIMEOUT], _seen
finally:
    a._real_post = _orig
_seen.clear()
try:
    a.ask({'provider': 'local', 'endpoint': '', 'model': '', 'api_key': ''}, 'q', post=lambda *a: (_ for _ in ()).throw(TimeoutError()))
except a.AssistantError as e:
    assert 'min' in str(e), e
else:
    raise AssertionError('délai non signalé')
# externe : délai long (TIMEOUT) puis message clair ; autre erreur réseau : cause affichée, clé masquée
for exc, want in ((TimeoutError(), 'generativelanguage.googleapis.com'), (ConnectionResetError('reset g-KEY'), 'ConnectionResetError')):
    try:
        a.ask({'provider': 'gemini', 'api_key': 'g-KEY'}, 'q', post=lambda *x, e=exc: (_ for _ in ()).throw(e))
    except a.AssistantError as e:
        assert want in str(e) and 'g-KEY' not in str(e), e
    else:
        raise AssertionError('erreur non signalée')
assert a.TIMEOUT >= 300
print('délai local OK')
