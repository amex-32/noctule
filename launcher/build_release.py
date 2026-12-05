"""Construit dist/sonar-<version>-<windows|mac|linux>.zip depuis `git ls-files` (stdlib seulement).
Usage : python launcher/build_release.py [windows|mac|linux ...] [--out dossier]
Seuls les fichiers suivis par git sont inclus : jamais config.ini, Data/, Reports/, Tools/, tor-data.
Mêmes exclusions par système que .github/workflows/branches-os.yml (et .github est retiré, comme dans ces branches)."""
import os
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# à garder identique à la section `case "$os"` de .github/workflows/branches-os.yml
EXCLUDE = {
    'windows': ['launcher/icon.icns', 'install.sh', 'Installer.command', 'launcher/noctule.sh', 'launcher/Noctule.command'],
    'mac': ['launcher/icon.ico', 'install.ps1', 'Installer.cmd', 'launcher/Noctule.bat', 'launcher/noctule.sh'],
    'linux': ['launcher/icon.ico', 'launcher/icon.icns', 'install.ps1', 'Installer.cmd', 'launcher/Noctule.bat',
              'Installer.command', 'launcher/Noctule.command'],
}
# jamais dans une archive, même si quelqu'un les suivait par erreur
FORBIDDEN = ('launcher/config.ini', 'launcher/tor-data/', 'Data/', 'Reports/', 'Tools/', '.env')
EXEC = ('.sh', '.command')  # .gitattributes : fins de ligne LF, bit exécutable


def version():
    with open(os.path.join(ROOT, 'VERSION'), encoding='utf-8') as f:
        return f.read().strip()


def files_for(os_name):
    out = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True, check=True).stdout
    names = [n for n in out.decode('utf-8').split('\0') if n]
    keep = [n for n in names if n not in EXCLUDE[os_name] and not n.startswith('.github/')]
    bad = [n for n in keep if n.startswith(FORBIDDEN)]
    if bad:
        raise SystemExit(f'Fichiers sensibles suivis par git, build refusé : {bad}')
    return keep


def build(os_name, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    ver = version()
    path = os.path.join(out_dir, f'sonar-{ver}-{os_name}.zip')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for name in files_for(os_name):
            src = os.path.join(ROOT, name)
            if not os.path.isfile(src):  # supprimé de l'arbre de travail, pas encore commité
                continue
            with open(src, 'rb') as f:
                data = f.read()
            info = zipfile.ZipInfo(f'sonar-{ver}/{name}', date_time=(2000, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            if name.endswith(EXEC):
                data = data.replace(b'\r\n', b'\n')
                info.external_attr = 0o755 << 16
            else:
                info.external_attr = 0o644 << 16
            z.writestr(info, data)
    return path


def main(argv):
    out = os.path.join(ROOT, 'dist')
    if '--out' in argv:
        i = argv.index('--out')
        out = os.path.abspath(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    targets = argv or list(EXCLUDE)
    for t in targets:
        if t not in EXCLUDE:
            raise SystemExit(f'Système inconnu : {t} (windows, mac, linux)')
        print(build(t, out))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
