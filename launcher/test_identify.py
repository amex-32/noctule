"""identify : formats reconnus hors ligne (motifs pyWhat + IBAN + empreintes) et effet sur la recherche rapide."""
import json

import identify as I
import osint_launcher as L

JWT = ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.'
       'SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c')
cases = {
    'FR76 3000 6000 0112 3456 7890 189': 'IBAN (FR)',
    'DE89370400440532013000': 'IBAN (DE)',
    '5f4dcc3b5aa765d61d8327deb882cf99': 'Empreinte MD5 ou NTLM',
    'e' * 64: 'Empreinte SHA-256',
    '$2b$12$' + 'a' * 53: 'Empreinte bcrypt',
    'ghp_' + 'a' * 36: 'GitHub Personal Access Token',
    'AKIAIOSFODNN7EXAMPLE': 'Amazon Web Services Access Key',
    '4111 1111 1111 1111': 'Visa Card Number',
    JWT: 'JSON Web Token (JWT)',
}
for text, name in cases.items():
    assert name in I.identify(text), (text, I.identify(text))
# faux positifs : textes ordinaires, clé IBAN fausse, carte qui échoue à Luhn, formats déjà reconnus par Noctule
for text in ('jdupont92', 'Jean Dupont', 'password', '123456', 'dupont', 'FR76 3000 6000 0112 3456 7890 188',
             '4111111111111112', 'jean@gmail.com', '8.8.8.8', 'https://example.com/x', '', 'a' * 3000):
    assert I.identify(text) == [], (text, I.identify(text))
assert I.luhn('79927398713') and not I.luhn('79927398710')

# fichier de motifs : source et licence notées, tous compilables, chargés une fois
data = json.load(open(I.DATA, encoding='utf-8'))
assert data['license'].startswith('MIT') and 'pyWhat' in data['source'] and len(I._load()) == len(data['patterns']) > 100

# recherche rapide : un secret reconnu ne propose aucun outil (il partirait vers des sites tiers)
for secret in ('ghp_' + 'a' * 36, 'FR76 3000 6000 0112 3456 7890 189', '5f4dcc3b5aa765d61d8327deb882cf99'):
    assert L.tools_for(secret, L.TOOLS)[1] == [], secret  # pris sinon pour un pseudo ou un nom
assert L.tools_for('jdupont92', L.TOOLS)[1]
assert 'YouTube' in ' '.join(t['name'] for t in L.tools_for('https://youtu.be/dQw4w9WgXcQ', L.TOOLS)[1])
assert not any(t['input'] == 'video' for t in L.tools_for('https://example.com/x', L.TOOLS)[1])
print('OK - identification hors ligne (pyWhat, IBAN, empreintes)')

# relecture : motif tiers lent retiré (gel de l'interface à chaque frappe), IBAN exigeant pays + longueur
import time  # noqa: E402
t0 = time.time()
for probe in ('N1°' + '1' * 1990 + '!', '1' * 1999 + '!', 'eyJ' + 'a' * 1990 + '!'):
    I.identify(probe)
assert time.time() - t0 < 1, time.time() - t0
for user in ('jd81dupontmartin', 'mr12dupontmartin', 'jd46johnsmith99'):
    assert I.identify(user) == [] and L.tools_for(user, L.TOOLS)[1], user
print('OK - identification rapide et sans faux IBAN')
