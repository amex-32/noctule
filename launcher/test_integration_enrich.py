"""Intégration FACULTATIVE (lancée par `python run_tests.py --integration`, jamais par défaut).
Vrais appels aux API publiques sans clé de l'enrichissement, sur des cibles d'exemple (example.com, 1.1.1.1).
Vérifie le format réel des réponses, que les tests unitaires ne voient qu'à travers des réponses simulées.
Sans réseau : « SKIP » et code 0. Un service en panne est signalé sans faire échouer les autres."""
import socket

import enrich

try:
    socket.setdefaulttimeout(10)
    socket.getaddrinfo('example.com', 443)
except OSError:
    print('SKIP enrichissement : pas de réseau')
    raise SystemExit(0)

CASES = [('dns', 'example.com'), ('rdap', 'example.com'), ('crtsh', 'example.com'), ('wayback', 'example.com'),
         ('ptr', '1.1.1.1'), ('asn', '1.1.1.1'), ('rdap', '1.1.1.1'), ('internetdb', '1.1.1.1')]
broken = []
for name, target in CASES:
    try:
        found = enrich.run(name, target)
    except enrich.EnrichError as e:  # service injoignable ou limité : noté, pas bloquant
        print(f'PANNE {name} ({target}) : {e}')
        continue
    except Exception as e:  # format de réponse changé : c'est ce que ce test doit attraper
        broken.append(f'{name} ({target}) : {type(e).__name__} : {e}')
        continue
    assert isinstance(found, list) and all({'kind', 'value'} <= set(f) for f in found), (name, found[:3])
    print(f'OK {name} ({target}) : {len(found)} résultat(s)')
assert not broken, 'réponse inattendue :\n' + '\n'.join(broken)
print('test_integration_enrich OK')
