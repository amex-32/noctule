"""build_release : les 3 archives se construisent dans un dossier temporaire, sans fichier sensible, avec les mêmes
exclusions par système que branches-os.yml. Nécessite git et un dépôt (sinon « SKIP », code 0)."""
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

import build_release as br

if not shutil.which('git') or subprocess.run(['git', 'rev-parse'], cwd=br.ROOT, capture_output=True).returncode:
    print('SKIP : git ou dépôt absent')
    sys.exit(0)

# les exclusions du script suivent celles du workflow (le workflow n'est pas modifié par ce test)
wf = os.path.join(br.ROOT, '.github', 'workflows', 'branches-os.yml')
if os.path.isfile(wf):
    with open(wf, encoding='utf-8') as f:
        text = f.read()
    for os_name, excl in br.EXCLUDE.items():
        line = [ln for ln in text.splitlines() if ln.strip().startswith(os_name + ')')]
        assert line and all(e in line[0] for e in excl) and len(line[0].split('--')[-1].replace(';;', '').split()) == len(excl), os_name

with tempfile.TemporaryDirectory() as d:
    for os_name in br.EXCLUDE:
        path = br.build(os_name, d)
        assert os.path.basename(path) == f'sonar-{br.version()}-{os_name}.zip'
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None
            names = [n.split('/', 1)[1] for n in z.namelist()]
            assert len(set(names)) == len(names)
            assert 'launcher/osint_launcher.py' in names and 'requirements.txt' in names
            for n in names:
                assert not n.startswith(br.FORBIDDEN) and not n.startswith('.github/'), n
                assert not n.endswith('.pyc') and '__pycache__' not in n, n
            for e in br.EXCLUDE[os_name]:
                assert e not in names, (os_name, e)
            for sh in (n for n in names if n.endswith(br.EXEC)):
                assert b'\r' not in z.read(f'sonar-{br.version()}/{sh}'), sh
    assert sorted(os.listdir(d)) == sorted(f'sonar-{br.version()}-{o}.zip' for o in br.EXCLUDE)
print('OK')
