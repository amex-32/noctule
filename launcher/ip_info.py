"""Localisation et opérateur d'une IP via ipinfo.io (sans clé, quota limité).
Usage : python ip_info.py 8.8.8.8   (un domaine est d'abord résolu en IP)
"""
import socket
import sys

import enrich


def resolve(target):
    """IP telle quelle ; domaine -> sa première IPv4. Lève ValueError pour une plage ou un nom introuvable."""
    target = target.strip()
    if '/' in target:
        raise ValueError('Une plage ne convient pas ici : donne une seule IP ou un domaine.')
    if enrich._is_ip(target):
        return target
    try:
        return socket.gethostbyname(target)
    except OSError:
        raise ValueError(f'Domaine introuvable : {target}') from None


def main(target, fetch=None):
    ip = resolve(target)
    if ip != target.strip():
        print(f'{target} -> {ip}')
    found = enrich.ipinfo(ip, None, fetch)
    if not found:
        print(f'{ip} : adresse privée ou réservée, rien à localiser.')
    for f in found:
        print(f"{f['relation']} : {f['value']}")
    print('Source : ipinfo.io')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        main(sys.argv[1])
    except (ValueError, enrich.EnrichError) as e:
        sys.exit(str(e))
