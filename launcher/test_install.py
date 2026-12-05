"""Installateurs vérifiés SANS les exécuter : syntaxe (bash -n, analyseur PowerShell), chemins référencés,
aucune écriture de config.ini, aucun « curl | sh ». Une vérification impossible (bash ou PowerShell absent)
est affichée « SKIP » (jamais comptée comme réussie)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(rel):
    with open(os.path.join(ROOT, rel), encoding='utf-8-sig') as f:
        return f.read()


SCRIPTS = ['install.sh', 'install.ps1', 'Installer.cmd', 'Installer.command', 'launcher/Noctule.bat',
           'launcher/noctule.sh', 'launcher/Noctule.command']
skipped = []
missing = [s for s in SCRIPTS if not os.path.isfile(os.path.join(ROOT, s))]
# les branches windows / mac / linux n'ont qu'une partie des fichiers : on teste ceux qui existent
present = [s for s in SCRIPTS if s not in missing]
assert present, 'aucun installateur trouvé'

# --- chemins référencés par les installateurs
refs = {'install.sh': ['requirements.txt', 'launcher/noctule.sh', 'launcher/icon.png', 'launcher/icon.icns'],
        'install.ps1': ['requirements.txt', 'launcher/icon.ico', 'launcher/Noctule.bat'],
        'Installer.cmd': ['install.ps1'], 'Installer.command': ['install.sh'],
        'launcher/Noctule.bat': ['launcher/osint_launcher.py'], 'launcher/noctule.sh': ['launcher/osint_launcher.py'],
        'launcher/Noctule.command': ['launcher/osint_launcher.py']}
for script, paths in refs.items():
    if script not in present:
        continue
    text = read(script)
    for p in paths:
        base = os.path.basename(p)
        if base in text:  # le fichier est cité par le script : il doit exister (sauf sur une branche d'un autre système)
            other_os = base in ('icon.icns', 'noctule.sh') and not os.path.isfile(os.path.join(ROOT, p))
            assert os.path.isfile(os.path.join(ROOT, p)) or other_os, f'{script} cite {p}, absent'
assert os.path.isfile(os.path.join(ROOT, 'requirements.txt'))

# --- sûreté : pas de config.ini, pas d'exécution de code téléchargé
for s in present:
    text = read(s)
    assert 'config.ini' not in text, f'{s} touche config.ini'
    assert not re.search(r'(curl|wget)[^\n|]*\|\s*(sudo\s+)?(ba|z)?sh\b', text), f'{s} : curl | sh'
    assert not re.search(r'\b(iex|Invoke-Expression)\b', text, re.I), f'{s} : Invoke-Expression'

# --- syntaxe bash (copie en LF : un checkout Windows peut avoir des CRLF)
bash = shutil.which('bash')
sh_files = [s for s in ('install.sh', 'Installer.command', 'launcher/noctule.sh', 'launcher/Noctule.command') if s in present]
if bash and sh_files:
    with tempfile.TemporaryDirectory() as d:
        for s in sh_files:
            tmp = os.path.join(d, os.path.basename(s))
            with open(tmp, 'wb') as f:
                f.write(open(os.path.join(ROOT, s), 'rb').read().replace(b'\r\n', b'\n'))
            r = subprocess.run([bash, '-n', tmp], capture_output=True, text=True)
            assert r.returncode == 0, f'bash -n {s} : {r.stderr}'
else:
    skipped.append('bash -n')

# --- syntaxe PowerShell (analyse seulement, rien n'est exécuté)
ps = shutil.which('pwsh') or shutil.which('powershell')
if ps and 'install.ps1' in present:
    cmd = ('$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('
           '$env:NOCTULE_PS1,[ref]$t,[ref]$e); if($e.Count){$e|ForEach-Object{$_.Message};exit 1}')
    r = subprocess.run([ps, '-NoProfile', '-NonInteractive', '-Command', cmd], capture_output=True, text=True,
                       env=dict(os.environ, NOCTULE_PS1=os.path.join(ROOT, 'install.ps1')))
    assert r.returncode == 0, f'install.ps1 : {r.stdout} {r.stderr}'
elif 'install.ps1' in present:
    skipped.append('analyse PowerShell')

for s in skipped:
    print('SKIP', s, ': outil absent', file=sys.stderr)
print('OK' + (f' (SKIP : {", ".join(skipped)})' if skipped else ''))
