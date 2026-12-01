"""Détection du matériel et recommandation de modèle (stdlib, chaque commande limitée à 5 s)."""
import ctypes
import os
import platform
import re
import shutil
import subprocess
import sys

from i18n import tr

WIN, MAC = sys.platform == 'win32', sys.platform == 'darwin'
NO_WINDOW = 0x08000000 if WIN else 0
GB = 1024 ** 3


def _run(args):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=5, creationflags=NO_WINDOW)
        return r.stdout if r.returncode == 0 else ''
    except (OSError, subprocess.SubprocessError):
        return ''


def memory():
    """(total, libre) en octets, ou (None, None)."""
    try:
        if WIN:
            class MS(ctypes.Structure):
                _fields_ = [('len', ctypes.c_ulong), ('load', ctypes.c_ulong), ('total', ctypes.c_ulonglong),
                            ('avail', ctypes.c_ulonglong), ('tp', ctypes.c_ulonglong), ('ap', ctypes.c_ulonglong),
                            ('tv', ctypes.c_ulonglong), ('av', ctypes.c_ulonglong), ('ae', ctypes.c_ulonglong)]
            m = MS()
            m.len = ctypes.sizeof(MS)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                return m.total, m.avail
        elif MAC:
            total = int(_run(['sysctl', '-n', 'hw.memsize']).strip() or 0) or None
            vm = _run(['vm_stat'])
            page = int((re.search(r'page size of (\d+)', vm) or [0, 4096])[1])
            pages = sum(int(n) for k, n in re.findall(r'Pages (free|inactive|speculative):\s+(\d+)', vm))
            return total, (pages * page if vm else None)
        else:
            info = parse_meminfo(open('/proc/meminfo').read())
            return info.get('MemTotal'), info.get('MemAvailable')
    except Exception:
        pass
    return None, None


def parse_meminfo(text):
    out = {}
    for k, v in re.findall(r'^(\w+):\s+(\d+) kB', text, re.M):
        out[k] = int(v) * 1024
    return out


def parse_nvidia(text):
    """Sortie 'nom, mémoire Mo' de nvidia-smi -> [(nom, octets)]."""
    gpus = []
    for line in text.splitlines():
        name, _, mem = line.rpartition(',')
        if name.strip() and mem.strip().isdigit():
            gpus.append((name.strip(), int(mem.strip()) * 1024 * 1024))
    return gpus


def gpus():
    """[{'name', 'vram' (octets ou None), 'kind'}]."""
    smi = shutil.which('nvidia-smi')
    if smi:
        found = parse_nvidia(_run([smi, '--query-gpu=name,memory.total', '--format=csv,noheader,nounits']))
        if found:
            return [{'name': n, 'vram': v, 'kind': 'nvidia'} for n, v in found]
    if MAC and platform.machine() == 'arm64':
        return [{'name': 'Apple Silicon (mémoire unifiée)', 'vram': None, 'kind': 'unified'}]
    names = []
    if WIN:
        out = _run(['powershell', '-NoProfile', '-NonInteractive', '-Command',
                    '(Get-CimInstance Win32_VideoController).Name'])
        names = [l.strip() for l in out.splitlines() if l.strip()]
    elif not MAC and shutil.which('lspci'):
        names = [l.split(': ', 1)[-1] for l in _run(['lspci']).splitlines() if re.search(r'VGA|3D|Display', l)]
    return [{'name': n, 'vram': None, 'kind': 'other'} for n in names]


def detect(models_path=None):
    total, free = memory()
    disk = None
    try:
        p = models_path or os.path.expanduser('~')
        while not os.path.exists(p) and os.path.dirname(p) != p:
            p = os.path.dirname(p)
        disk = shutil.disk_usage(p).free
    except OSError:
        pass
    return {'os': platform.system(), 'arch': platform.machine(), 'cpu': platform.processor() or platform.machine(),
            'cores': os.cpu_count() or 1, 'ram_total': total, 'ram_free': free, 'gpus': gpus(), 'disk_free': disk}


def budget_gb(info):
    """Mémoire utilisable par un modèle (estimation prudente)."""
    vram = max((g['vram'] or 0 for g in info.get('gpus') or []), default=0)
    ram = (info.get('ram_total') or 0) / GB
    unified = any(g['kind'] == 'unified' for g in info.get('gpus') or [])
    return max(vram / GB * 0.9, ram * (0.6 if unified else 0.5))


def recommend(info, catalog):
    """(modèle conseillé ou None, raison). Le plus gros modèle qui tient dans le budget et sur le disque."""
    budget = budget_gb(info)
    disk = (info.get('disk_free') or 0) / GB
    vram = max((g['vram'] or 0 for g in info.get('gpus') or []), default=0) / GB * 0.9
    unified = any(g['kind'] == 'unified' for g in info.get('gpus') or [])
    fast = budget if unified else vram  # un modèle avancé n'est conseillé que s'il tient en mémoire GPU
    fits = [m for m in catalog if not m.get('uncensored') and m['ram_gb'] <= budget and (not disk or m['download_gb'] * 1.2 <= disk)
            and (m['tier'] != 'ADVANCED' or m['ram_gb'] <= fast)]
    if not fits:
        return None, tr("Mémoire estimée disponible pour l'IA : {budget:.0f} Go. Aucun modèle conseillé ne tient ; préférez l'IA externe ou « Sans IA ».", budget=budget)
    pref = {'LITE': 0, 'STANDARD': 1, 'ADVANCED': 2}
    best = max(fits, key=lambda m: (pref[m['tier']], m['tag'] == 'qwen3:8b', -m['ram_gb']))
    return best, tr("Estimation : environ {budget:.0f} Go utilisables pour l'IA, {v} demande ~{v2} Go.", budget=budget, v=best['tag'], v2=best['ram_gb'])
