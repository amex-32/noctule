"""Lance chaque test_*.py dans un sous-processus. Usage : python run_tests.py [--integration]

Les tests unitaires (test_*.py hors test_integration_*.py) n'utilisent pas Internet.
Les tests d'intégration (test_integration_*.py : réseau, vrai Ollama) ne sont lancés qu'avec --integration ;
un test d'intégration qui n'a pas ce qu'il lui faut affiche « SKIP » et sort avec le code 0."""
import glob
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = 600


def collect(integration=False):
    files = sorted(os.path.basename(p) for p in glob.glob(os.path.join(HERE, 'test_*.py')))
    return [f for f in files if integration or not f.startswith('test_integration_')]


def run(name):
    env = dict(os.environ, PYTHONUTF8='1', NOCTULE_LANG='fr')  # les tests attendent l'interface française
    t0 = time.time()
    try:
        p = subprocess.run([sys.executable, name], cwd=HERE, env=env, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=TIMEOUT)
        rc, out = p.returncode, (p.stdout + p.stderr)
    except subprocess.TimeoutExpired:
        rc, out = 1, f'délai de {TIMEOUT} s dépassé'
    return rc, out, time.time() - t0


def main(argv):
    integration = '--integration' in argv
    failed = []
    for name in collect(integration):
        rc, out, dt = run(name)
        print(f'{"OK  " if rc == 0 else "FAIL"} {name} ({dt:.1f} s)', flush=True)
        if rc != 0:
            failed.append(name)
            print('\n'.join('    ' + line for line in out.strip().splitlines()[-25:]), flush=True)
    print(f'\n{len(failed)} échec(s)' + (' : ' + ', '.join(failed) if failed else ' : tout est OK'))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
