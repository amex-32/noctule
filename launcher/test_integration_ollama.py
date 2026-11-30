"""Intégration FACULTATIVE (lancée par `python run_tests.py --integration`, jamais par défaut).
Lecture seule : vrai Ollama sur localhost si présent (version, modèles installés, modèles chargés),
résolution DNS réelle. Sans Ollama ou sans réseau : « SKIP » et code 0."""
import socket

import local_ai

v = local_ai.version()
if v is None:
    print('SKIP ollama : aucun service sur', local_ai.DEFAULT_BASE)
else:
    assert isinstance(v, str) and v
    models = local_ai.installed()
    assert all(m['name'] for m in models)
    assert isinstance(local_ai.running(), list)
    print(f'ollama {v} : {len(models)} modèle(s) installé(s)')

try:
    socket.setdefaulttimeout(5)
    assert socket.getaddrinfo('example.com', 443)
    print('dns : example.com résolu')
except OSError:
    print('SKIP dns : pas de réseau')
print('OK')
