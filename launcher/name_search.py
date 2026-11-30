"""Recherche par nom et prénom : pseudos probables et liens de recherche prêts à ouvrir.
Usage : python name_search.py "Jean Dupont"
"""
import sys
import unicodedata
from urllib.parse import quote_plus


def split_name(name):
    """(prénom, nom) en minuscules sans accents. Le dernier mot est le nom, le reste le prénom."""
    # shortcut: nom composé avec espace (« Le Gall ») mal coupé ; l'écrire « Le-Gall » ne suffit pas non plus
    plain = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().lower()
    words = plain.replace("'", '').replace('-', ' ').replace('.', ' ').split()
    if len(words) < 2:
        raise ValueError('Il faut un prénom et un nom.')
    return ''.join(words[:-1]), words[-1]


def variants(name):
    """Pseudos probables, du plus courant au moins courant, sans doublon."""
    first, last = split_name(name)
    found = [first + last, f'{first}.{last}', f'{first}_{last}', f'{first}-{last}', first[0] + last,
             f'{first[0]}.{last}', last + first, f'{last}.{first}', last + first[0]]
    return list(dict.fromkeys(found))


def links(name):
    """(libellé, URL) des recherches utiles sur le nom exact."""
    exact = quote_plus(f'"{name}"')
    plain = quote_plus(name)
    google = 'https://www.google.com/search?q='
    return [
        ('Google', google + exact),
        ('Google Images', f'https://www.google.com/search?tbm=isch&q={exact}'),
        ('Google : documents PDF', google + exact + quote_plus(' filetype:pdf')),
        ('Bing', 'https://www.bing.com/search?q=' + exact),
        ('DuckDuckGo', 'https://duckduckgo.com/?q=' + exact),
        ('LinkedIn', google + exact + quote_plus(' site:linkedin.com/in')),
        ('Facebook', 'https://www.facebook.com/search/people/?q=' + plain),
        ('Instagram', google + exact + quote_plus(' site:instagram.com')),
        ('X / Twitter', 'https://x.com/search?f=user&q=' + plain),
        ('TikTok', google + exact + quote_plus(' site:tiktok.com')),
        ('GitHub', 'https://github.com/search?type=users&q=' + plain),
        ('Pages Blanches', 'https://www.pagesjaunes.fr/pagesblanches/recherche?quoiqui=' + plain),
        ('Pappers (dirigeants)', 'https://www.pappers.fr/recherche?q=' + plain),
        ('Societe.com', 'https://www.societe.com/cgi-bin/search?champs=' + plain),
    ]


def main(name):
    print(f'Recherche : {name}\n')
    print('Pseudos probables (à tester avec Sherlock, Maigret...) :')
    print('  ' + ', '.join(variants(name)) + '\n')
    print('Liens de recherche :')
    for label, url in links(name):
        print(f'  {label} : {url}')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
