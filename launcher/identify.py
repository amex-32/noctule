"""Reconnaît ce qu'est un texte collé dans la recherche rapide : IBAN, empreinte (hash), clé d'API, portefeuille...
Hors ligne. Motifs de pyWhat (fichier pywhat_regex.json, licence MIT) plus IBAN et empreintes, absents de pyWhat."""
import json
import os
import re

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pywhat_regex.json')
MAX_LEN = 2000  # au-delà : pas d'analyse (texte collé par erreur)
# longueur exacte de l'IBAN par pays (registre SWIFT) : sans elle, un pseudo sur 97 passerait la clé de contrôle
IBAN_LEN = {'AD': 24, 'AE': 23, 'AL': 28, 'AT': 20, 'AZ': 28, 'BA': 20, 'BE': 16, 'BG': 22, 'BH': 22, 'BR': 29, 'BY': 28,
            'CH': 21, 'CR': 22, 'CY': 28, 'CZ': 24, 'DE': 22, 'DK': 18, 'DO': 28, 'EE': 20, 'EG': 29, 'ES': 24, 'FI': 18,
            'FO': 18, 'FR': 27, 'GB': 22, 'GE': 22, 'GI': 23, 'GL': 18, 'GR': 27, 'GT': 28, 'HR': 21, 'HU': 28, 'IE': 22,
            'IL': 23, 'IQ': 23, 'IS': 26, 'IT': 27, 'JO': 30, 'KW': 30, 'KZ': 20, 'LB': 28, 'LC': 32, 'LI': 21, 'LT': 20,
            'LU': 20, 'LV': 21, 'LY': 25, 'MA': 28, 'MC': 27, 'MD': 24, 'ME': 22, 'MK': 19, 'MR': 27, 'MT': 31, 'MU': 30,
            'NL': 18, 'NO': 15, 'PK': 24, 'PL': 28, 'PS': 29, 'PT': 25, 'QA': 29, 'RO': 24, 'RS': 22, 'SA': 24, 'SC': 31,
            'SE': 24, 'SI': 19, 'SK': 24, 'SM': 27, 'ST': 25, 'SV': 28, 'TL': 23, 'TN': 24, 'TR': 26, 'UA': 29, 'VA': 22,
            'VG': 24, 'XK': 20}
HASHES = {32: 'MD5 ou NTLM', 40: 'SHA-1', 64: 'SHA-256', 96: 'SHA-384', 128: 'SHA-512'}
_patterns = None


def _load():
    global _patterns
    if _patterns is None:
        try:
            with open(DATA, encoding='utf-8') as f:
                raw = json.load(f)['patterns']
            _patterns = [(re.compile(p['Regex']), p['Name'], p['Rarity'], p.get('Validator')) for p in raw]
        except (OSError, ValueError, KeyError, re.error):
            _patterns = []  # fichier absent ou abîmé : seules les règles intégrées restent
    return _patterns


def luhn(digits):
    d = [int(c) for c in digits if c.isdigit()][::-1]
    return len(d) > 1 and sum(x if i % 2 == 0 else (x * 2 - 9 if x > 4 else x * 2) for i, x in enumerate(d)) % 10 == 0


def iban_ok(text):
    s = re.sub(r'\s', '', text).upper()
    if not re.fullmatch(r'[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}', s) or IBAN_LEN.get(s[:2]) != len(s):
        return False
    return int(''.join(str(int(c, 36)) for c in s[4:] + s[:4])) % 97 == 1


def identify(text):
    """Noms des formats reconnus, les plus spécifiques d'abord (au plus 3)."""
    t = text.strip()
    if not t or len(t) > MAX_LEN:
        return []
    found = []  # (rareté, nom)
    if iban_ok(t):
        found.append((1, f'IBAN ({re.sub(r"[^A-Za-z]", "", t)[:2].upper()})'))
    if re.fullmatch(r'[0-9a-fA-F]+', t) and len(t) in HASHES:
        found.append((0.9, f'Empreinte {HASHES[len(t)]}'))
    if re.fullmatch(r'\$2[abyx]\$\d\d\$[./A-Za-z0-9]{53}', t):
        found.append((1, 'Empreinte bcrypt'))
    for rx, name, rarity, validator in _load():
        if rx.fullmatch(t) and (validator != 'luhn' or luhn(t)):
            found.append((rarity, name))
    found.sort(key=lambda x: -x[0])
    return list(dict.fromkeys(n for _, n in found))[:3]
