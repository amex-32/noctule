"""Heretic : détection et commandes construites, sans rien installer ni lancer."""
import json
import os
import subprocess
import tempfile

import heretic as h

assert h.engine({}) == 'ollama' and h.engine({'engine': 'BOTH'}) == 'both' and h.engine({'engine': 'x'}) == 'ollama'

# détection : PyTorch simulé (aucun import réel)
def fake(out):
    return lambda *a, **k: subprocess.CompletedProcess(a, 0, out, '')
assert h.detect(fake('2.6.0 True False'))['gpu'] == 'cuda'
d = h.detect(fake('2.6.0 False False'))
assert d['torch'] == '2.6.0' and 'gpu' in d['problems']
assert 'torch' in h.detect(fake(''))['problems']
def boom(*a, **k):
    raise OSError('x')
assert 'torch' in h.detect(boom)['problems']

# commandes : jamais de shell, entrées validées
assert h.install_args('py') == ['py', '-m', 'pip', 'install', '-U', 'heretic-llm']
assert h.prepare_args('Qwen/Qwen3-4B-Instruct-2507', 'her') == ['her', 'Qwen/Qwen3-4B-Instruct-2507']
for bad in ('', 'qwen', '../x/y', 'a/b; rm -rf /', 'https://x/y'):
    try:
        h.prepare_args(bad, 'her')
        raise AssertionError(bad)
    except ValueError:
        pass

with tempfile.TemporaryDirectory() as tmp:
    assert h.check_folder(tmp)[1] == 'config'
    with open(os.path.join(tmp, 'config.json'), 'w') as f:
        json.dump({'architectures': ['Qwen3ForCausalLM']}, f)
    assert h.check_folder(tmp) == ('Qwen3ForCausalLM', 'weights')
    open(os.path.join(tmp, 'model.safetensors'), 'wb').close()
    assert h.check_folder(tmp) == ('Qwen3ForCausalLM', '')
    with open(os.path.join(tmp, 'config.json'), 'w') as f:
        json.dump({'architectures': ['FalconForCausalLM']}, f)
    assert h.check_folder(tmp)[1] == 'arch'
    args, mf = h.import_args(tmp, 'qwen3-heretic:4b', 'ollama', tmp=tmp)
    assert args == ['ollama', 'create', 'qwen3-heretic:4b', '-q', 'q4_K_M', '-f', mf]
    assert open(mf, encoding='utf-8').read() == f'FROM {os.path.abspath(tmp)}\n'
    for bad in ('', 'Qwen', 'a b', 'x;y'):
        try:
            h.import_args(tmp, bad, 'ollama', tmp=tmp)
            raise AssertionError(bad)
        except ValueError:
            pass
print('OK - heretic')
