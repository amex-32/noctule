"""Tests du moteur local, du matériel et du catalogue. Faux serveur Ollama local : aucun réseau externe."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import hardware as hw
import local_ai as la
import model_catalog as mc

CALLS = []


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('content-type', 'application/json')
        self.send_header('content-length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _body(self):
        n = int(self.headers.get('content-length') or 0)
        return json.loads(self.rfile.read(n) or b'{}')

    def do_GET(self):
        if self.path == '/api/version':
            self._send({'version': '0.9.0'})
        elif self.path == '/api/tags':
            self._send({'models': [{'name': 'qwen3:8b', 'size': 5_200_000_000, 'modified_at': 't', 'details': {}}]})
        elif self.path == '/api/ps':
            self._send({'models': [{'name': 'qwen3:8b', 'size': 6, 'size_vram': 0, 'expires_at': 'e'}]})

    def do_DELETE(self):
        b = self._body()
        CALLS.append(('delete', b))
        self._send({} if b.get('model') == 'qwen3:8b' else {'error': 'model not found'}, 200 if b.get('model') == 'qwen3:8b' else 404)

    def do_POST(self):
        b = self._body()
        CALLS.append((self.path, b))
        if self.path == '/api/generate':
            self._send({'response': ' OK ', 'done': True})
        elif self.path == '/api/chat':
            self._send({'message': {'role': 'assistant', 'content': 'R'}})
        elif self.path == '/api/pull':
            self.send_response(200)
            self.send_header('content-type', 'application/x-ndjson')
            self.end_headers()
            lines = [{'status': 'pulling manifest'}]
            for c in (0, 50, 100):
                lines.append({'status': 'pulling a', 'digest': 'a', 'total': 100, 'completed': c})
            lines.append({'status': 'pulling b', 'digest': 'b', 'total': 20, 'completed': 20})
            if b['model'] == 'bad':
                lines.append({'error': 'pull model manifest: file does not exist'})
            elif b['model'] != 'cut':
                lines += [{'status': 'verifying sha256 digest'}, {'status': 'success'}]
            try:
                for l in lines:
                    self.wfile.write(json.dumps(l).encode() + b'\n')
                    self.wfile.flush()
            except ConnectionError:
                pass  # client qui annule


srv = ThreadingHTTPServer(('127.0.0.1', 0), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'

# adresse du service
assert la.base_url('') == la.DEFAULT_BASE
assert la.base_url('http://localhost:11434/v1/') == 'http://localhost:11434'
for bad in ('https://api.example.com', 'http://10.0.0.2:11434'):
    try:
        la.base_url(bad)
        raise AssertionError('hôte distant accepté')
    except la.OllamaError:
        pass

# état
assert la.version(B) == '0.9.0'
assert la.version('http://127.0.0.1:1') is None
assert la.installed(B)[0]['name'] == 'qwen3:8b'
assert la.running(B)[0]['name'] == 'qwen3:8b'

# téléchargement : progression agrégée par couche
seen = []
assert la.pull(B, 'qwen3:8b', seen.append)
assert seen[-1]['status'] == 'success' and seen[-1]['completed'] == 120 and seen[-1]['total'] == 120
assert any(p['completed'] == 50 and p['total'] == 100 for p in seen)
for model, word in (('bad', 'does not exist'), ('cut', 'reprendra')):
    try:
        la.pull(B, model)
        raise AssertionError
    except la.OllamaError as e:
        assert word in str(e), e
ev = threading.Event()
ev.set()
try:
    la.pull(B, 'qwen3:8b', cancel=ev)
    raise AssertionError
except la.Cancelled:
    pass

# supprimer, libérer, tester
la.delete(B, 'qwen3:8b')
try:
    la.delete(B, 'absent')
    raise AssertionError
except la.OllamaError as e:
    assert '404' in str(e) and 'not found' in str(e)
la.unload(B, 'qwen3:8b')
assert ('/api/generate', {'model': 'qwen3:8b', 'keep_alive': 0}) in CALLS
txt, sec = la.test(B, 'qwen3:8b', keep_alive='0')
assert txt == 'OK' and sec >= 0 and CALLS[-1][1]['keep_alive'] == '0' and CALLS[-1][1]['stream'] is False

# un proxy configuré ne doit jamais recevoir le trafic local (moteur et assistant)
import os
import assistant
os.environ['http_proxy'] = os.environ['HTTP_PROXY'] = 'http://127.0.0.1:1'
try:
    assert la.version(B) == '0.9.0'
    assert assistant.ask({'provider': 'local', 'endpoint': B, 'model': 'qwen3:8b'}, 'q') == 'R'
finally:
    os.environ.pop('http_proxy', None)
    os.environ.pop('HTTP_PROXY', None)
srv.shutdown()

# téléchargement d'installateur : seulement https et hôtes officiels
assert la._trusted('https://ollama.com/download/OllamaSetup.exe')
for u in ('http://ollama.com/x', 'https://ollama.com.evil.io/x', 'https://evil.io/ollama.com', 'file:///c:/x'):
    assert not la._trusted(u), u
    try:
        la.download(u, 'x')
        raise AssertionError
    except la.OllamaError:
        pass
assert la.parse_authenticode('Valid|CN=Ollama Inc., O=Ollama Inc.')
assert la.parse_authenticode('Valid|CN="Ollama, Inc.", O="Ollama, Inc.", L=Palo Alto, C=US')
assert not la.parse_authenticode('Valid|CN=Evil, O=Inc.')
assert not la.parse_authenticode('NotSigned|')
assert not la.parse_authenticode('Valid|CN=Evil Corp')
assert not la.parse_authenticode('HashMismatch|CN=Ollama Inc.')
assert not la.parse_authenticode('Valid|CN=Evil, O=ollama-mirror')  # « ollama » dans le nom ne suffit pas
assert not la.parse_authenticode('Valid|CN=Not Ollama Inc.')
# chaque redirection est vérifiée (pas seulement l'adresse finale)
try:
    la._SafeRedirect().redirect_request(None, None, 302, 'Found', {}, 'http://evil.io/OllamaSetup.exe')
    raise AssertionError
except la.OllamaError:
    pass
# dossier des modèles : choix > OLLAMA_MODELS > défaut ; transmis au service démarré par Noctule
import subprocess
import tempfile
assert la.models_dir('D:/m') == 'D:/m'
os.environ['OLLAMA_MODELS'] = 'E:/env'
assert la.models_dir() == 'E:/env'
del os.environ['OLLAMA_MODELS']
assert la.models_dir().endswith(os.path.join('.ollama', 'models'))
with tempfile.TemporaryDirectory() as d:
    assert la.check_models_dir(os.path.join(d, 'a', 'b')) == os.path.join(d, 'a', 'b')
    open(os.path.join(d, 'f'), 'w').close()
    for bad in ('', '  ', os.path.join(d, 'f')):
        try:
            la.check_models_dir(bad)
            raise AssertionError(bad)
        except la.OllamaError:
            pass
got = []
real_popen, real_version = subprocess.Popen, la.version
subprocess.Popen = lambda args, **kw: got.append((args, kw))
la.version = lambda *a: None
try:
    la.start('/x/ollama', 'D:/m')
    la.start('/x/ollama')
finally:
    subprocess.Popen, la.version = real_popen, real_version
assert got[0][1]['env']['OLLAMA_MODELS'] == 'D:/m' and got[1][1]['env'] is None
assert la.install_plan()['url'].startswith('https://ollama.com/')
assert la.human(5_200_000_000) == '4.8 Go' and la.human(512) == '512 o'

# matériel
assert hw.parse_meminfo('MemTotal:       16384000 kB\nMemAvailable:    8192000 kB\n') == \
    {'MemTotal': 16384000 * 1024, 'MemAvailable': 8192000 * 1024}
assert hw.parse_nvidia('NVIDIA GeForce RTX 4070, 12282\n') == [('NVIDIA GeForce RTX 4070', 12282 * 1024 * 1024)]
assert hw.parse_nvidia('') == []
info = hw.detect()
assert info['cores'] >= 1 and info['arch'] and isinstance(info['gpus'], list)
assert info['ram_total'] is None or info['ram_total'] > 0

G = hw.GB
def rec(ram, vram=None, disk=500, kind='nvidia'):
    gp = [{'name': 'g', 'vram': vram * G, 'kind': kind}] if vram else []
    return hw.recommend({'ram_total': ram * G, 'gpus': gp, 'disk_free': disk * G}, mc.CATALOG)[0]

assert rec(4) is None                                 # 4 Go de RAM : rien de sûr
assert rec(8)['tier'] == 'LITE'                       # 8 Go -> ~4 Go utilisables
assert rec(16)['tag'] == 'qwen3:8b'                   # 16 Go -> modèle standard conseillé
assert rec(16, vram=24)['tier'] == 'ADVANCED'         # gros GPU
assert rec(32, vram=8)['tier'] == 'STANDARD'          # 32 Go + petit GPU : pas de gros modèle lent
assert rec(64)['tier'] == 'STANDARD'                  # sans GPU : avancé jamais conseillé
assert rec(32, disk=3)['download_gb'] * 1.2 <= 3      # disque presque plein : petit modèle
assert rec(16, disk=1) is None

# catalogue
assert {m['tier'] for m in mc.CATALOG} == set(mc.TIERS)
for m in mc.CATALOG:
    assert m['tag'] and m['license'] and m['license_url'].startswith('https://') and m['download_gb'] > 0
assert mc.by_tag(mc.DEFAULT_TAG)['tier'] == 'STANDARD'
for m in mc.CATALOG:  # « sans restriction » : signalé dans l'usage, jamais conseillé d'office
    assert bool(m.get('uncensored')) == m['use'].startswith('SANS RESTRICTION'), m['tag']
assert not any(rec(r, vram=v).get('uncensored') for r, v in ((8, None), (16, None), (16, 24), (32, 8), (64, 48)) if rec(r, vram=v))
# dossier de l'IA locale : models_dir explicite prioritaire, sinon <home>/models
assert la.models_dir('', 'D:/ia') == os.path.join('D:/ia', 'models')
assert la.models_dir('D:/m', 'D:/ia') == 'D:/m'
assert la.models_dir('', '').endswith(os.path.join('.ollama', 'models'))


def mk(root, files):
    for rel, data in files.items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(data)


F = {os.path.join('manifests', 'r', 'm', 'x', 'latest'): b'{}', os.path.join('blobs', 'sha256-a'): b'a' * 100,
     os.path.join('blobs', 'sha256-b'): b'b' * 50}
with tempfile.TemporaryDirectory() as d:
    src, dst = os.path.join(d, 's'), os.path.join(d, 'd')
    mk(src, F)
    assert la.has_models(src) and not la.has_models(dst) and la.migration_source(dst, [src]) == src
    assert sum(s for _, s in la.model_files(src)) == 152
    prog = []
    r = la.move_models(src, dst, prog.append)
    assert r == {'moved': 3, 'skipped': 0, 'bytes': 152}, r
    assert prog and prog[-1]['completed'] == 152
    for rel, data in F.items():
        assert open(os.path.join(dst, rel), 'rb').read() == data
    assert not la.model_files(src) and la.migration_source(dst, [src]) is None
    # réglage « Model location » de l'application Ollama, lu sans écrire
    import sqlite3
    db = os.path.join(d, 'db.sqlite')
    con = sqlite3.connect(db)
    con.execute('create table settings (id integer, models text)')
    con.execute("insert into settings values (1, ?)", (r'D:\x\models',))
    con.commit()
    con.close()
    assert la.app_models_dir(db) == r'D:\x\models'
    assert la.app_models_dir(os.path.join(d, 'absent.sqlite')) == ''
    open(os.path.join(d, 'bad.sqlite'), 'w').write('pas une base')
    assert la.app_models_dir(os.path.join(d, 'bad.sqlite')) == ''
    assert la.same_dir('C:/a/b', 'c:/A/b/') if la.WIN else la.same_dir('/a/b', '/a/b/')
    # Ollama récent : manifests-v2 et metadata suivent les modèles
    v2 = {os.path.join('manifests-v2', 'r', 'x', 'latest'): b'{}', os.path.join('metadata', 'x'): b'm',
          os.path.join('blobs', 'sha256-c'): b'c' * 10}
    s3, d3 = os.path.join(d, 's3'), os.path.join(d, 'd3')
    mk(s3, v2)
    assert la.has_models(s3)
    assert la.move_models(s3, d3)['moved'] == 3 and not la.model_files(s3)
    for rel, data in v2.items():
        assert open(os.path.join(d3, rel), 'rb').read() == data
    # conflit (taille différente) : refus avant tout déplacement, source intacte, destination intacte
    s2 = os.path.join(d, 's2')
    mk(s2, F)
    mk(os.path.join(d, 'd2'), {os.path.join('blobs', 'sha256-b'): b'zz'})
    try:
        la.move_models(s2, os.path.join(d, 'd2'))
        raise AssertionError
    except la.OllamaError:
        pass
    assert len(la.model_files(s2)) == 3 and open(os.path.join(d, 'd2', 'blobs', 'sha256-b'), 'rb').read() == b'zz'
    assert not os.path.exists(os.path.join(d, 'd2', 'blobs', 'sha256-a'))
    # même taille déjà présente (reprise) : ignorée, source gardée
    mk(os.path.join(d, 'd3'), {os.path.join('blobs', 'sha256-b'): b'c' * 50})
    r = la.move_models(s2, os.path.join(d, 'd3'))
    assert r['skipped'] == 1 and r['moved'] == 2 and os.path.exists(os.path.join(s2, 'blobs', 'sha256-b'))
    # autre disque simulé (os.replace échoue) : copie vérifiée puis suppression de la source
    s4 = os.path.join(d, 's4')
    mk(s4, F)
    real = la.os.replace
    la.os.replace = lambda a, b: (_ for _ in ()).throw(OSError('cross')) if not a.endswith('.part') else real(a, b)
    try:
        assert la.move_models(s4, os.path.join(d, 'd4'))['moved'] == 3
        assert not la.model_files(s4) and open(os.path.join(d, 'd4', 'blobs', 'sha256-a'), 'rb').read() == b'a' * 100
        # échec en cours de copie : la source garde le fichier, pas de .part laissé
        s5 = os.path.join(d, 's5')
        mk(s5, F)
        real_size = la.os.path.getsize
        la.os.path.getsize = lambda p: 1 if p.endswith('.part') else real_size(p)
        try:
            la.move_models(s5, os.path.join(d, 'd5'))
            raise AssertionError
        except la.OllamaError:
            pass
        finally:
            la.os.path.getsize = real_size
        assert len(la.model_files(s5)) == 3
        assert not [n for _, _, ns in os.walk(os.path.join(d, 'd5')) for n in ns if n.endswith('.part')]
    finally:
        la.os.replace = real
    # annulation : Cancelled, rien perdu
    ev = threading.Event()
    ev.set()
    s6 = os.path.join(d, 's6')
    mk(s6, F)
    try:
        la.move_models(s6, os.path.join(d, 'd6'), cancel=ev)
        raise AssertionError
    except la.Cancelled:
        pass
    assert len(la.model_files(s6)) == 3
    try:
        la.move_models(s6, s6)
        raise AssertionError
    except la.OllamaError:
        pass
print('test_local_ai OK')
