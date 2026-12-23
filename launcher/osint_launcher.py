"""Noctule : choisir un outil, entrer uniquement la cible (pseudo, email, numéro, IP...),
la commande se remplit, s'exécute dans la fenêtre, et le rapport est rangé dans noctule\\Reports\\<cible>.
Si l'outil sait faire son propre rapport PDF, c'est celui-là qui est gardé.
"""
import collections
import importlib
import logging
import os
import queue
import re
import shlex
import shutil
import socket
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
import zipfile
from tkinter import ttk, messagebox

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import enrich  # noqa: E402
import identify  # noqa: E402
import name_search as ns  # noqa: E402
import plugins  # noqa: E402
import report_runner as rr  # noqa: E402
import security  # noqa: E402
import settings  # noqa: E402
import store  # noqa: E402
import theme  # noqa: E402
from i18n import tr  # noqa: E402
import dashboard  # noqa: E402
import updater  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.abspath(os.path.join(HERE, '..', 'Tools'))
REPORT_DIR = rr.REPORT_DIR
CONFIG_FILE = os.path.join(HERE, 'config.ini')
WIN = os.name == 'nt'
EXE = '.exe' if WIN else ''
# Windows : lancé via pythonw (sans console), les outils doivent tourner avec python.exe
PYTHON = os.path.join(os.path.dirname(sys.executable), 'python.exe') if WIN else sys.executable
CREATE_NO_WINDOW = 0x08000000 if WIN else 0
CREATE_NEW_CONSOLE = 0x00000010 if WIN else 0
def find_tor():
    """Chemin de tor ; lancé depuis le Finder, le PATH ne contient pas Homebrew : on regarde aussi ses dossiers."""
    if WIN:
        return os.path.expandvars(r'%USERPROFILE%\Desktop\Tor Browser\Browser\TorBrowser\Tor\tor.exe')
    for p in (shutil.which('tor'), '/opt/homebrew/bin/tor', '/usr/local/bin/tor', '/usr/bin/tor',
              '/Applications/Tor Browser.app/Contents/MacOS/Tor/tor'):
        if p and os.path.isfile(p):
            return p
    return '/usr/bin/tor'


TOR_EXE = find_tor()
TOR_PAGE = 'https://www.torproject.org/download/'
TOR_PORT = 9050
MAX_SCREEN_LINES = 5000
DEFAULT_TIMEOUT = 30 * 60  # secondes ; un outil bloqué est arrêté (clé 'timeout' par outil, None = jamais)
IDLE_TIMEOUT = 10 * 60  # outil muet aussi longtemps : arrêté (clé 'idle_timeout' ; jamais si 'timeout' vaut None)
LOG_FILE = os.path.join(store.DATA_DIR, 'logs', 'noctule.log')
log = logging.getLogger('noctule')
log.addHandler(logging.NullHandler())  # tests : pas de trace sur la console
CONSENT = (tr("Nouvelle investigation sur « {} ».\n\n"
           "Confirmez-vous agir dans un cadre légal : sur vous-même, avec l'autorisation explicite de la personne "
           "ou du propriétaire de la cible, ou dans le cadre d'une mission autorisée ?\n\n"
           "Votre réponse est enregistrée dans la chronologie de l'investigation."))
ACTIVE_WARN = tr("Scan actif sur « {} » : l'outil contacte directement la cible.\n\n"
                 "Scanner un système sans autorisation est puni par la loi (Code pénal, art. 323-1). "
                 "Lancez-le seulement sur un système qui vous appartient ou avec une autorisation écrite.\n\n"
                 "Continuer ?")
CONSENSUS_DIR = os.path.join(TOOLS_DIR, 'Consensus')  # paquet d'installation ; l'appli s'installe dans le profil
CONSENSUS_CMD = os.path.join(os.path.expanduser('~'), '.local', 'share', 'consensus-app', 'bin',
                             'consensus.cmd' if WIN else 'consensus')

# type de saisie -> (libellé, exemple, regex, aide)
INPUTS = {
    'email': (tr('Email'), 'jean.dupont@gmail.com',
              r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}', tr("Un email complet.")),
    'pseudo': (tr('Pseudo'), 'jdupont92', r'[A-Za-z0-9._\-]{1,60}', tr("Le pseudo seul, sans @ ni espace.")),
    'phone': (tr('Numéro'), '+33612345678', r'\+[0-9]{6,15}',
              tr("Format international (+33...). Un 06/07 français est converti automatiquement.")),
    'host': (tr('IP ou domaine'), 'scanme.nmap.org', r'[A-Za-z0-9.\-:/]{1,100}',
             tr("Une IP, une plage (192.168.1.0/24) ou un domaine. Ne scannez que ce que vous avez le droit de scanner.")),
    'port': (tr('Port local'), '8080', r'[0-9]{1,5}', tr("Le numéro du port local à exposer.")),
    'domain': (tr('Domaine'), 'example.com', r'[A-Za-z0-9.\-]{1,100}\.[A-Za-z]{2,}',
               tr("Le domaine seul, sans http:// ni chemin.")),
    'name': (tr('Nom complet'), 'Jean Dupont', r"[^\W\d_][^\W\d_ .'\-]*(?:[ .'\-][^\W\d_]+)*",
             tr("Prénom et nom, comme affichés sur le profil.")),
    'email_hint': (tr('Email masqué'), 'j*****t@gmail.com', r'[A-Za-z0-9*._%+\-]+@[A-Za-z0-9*.\-]+',
                   tr("L'email tel qu'Instagram l'affiche à la récupération de compte (avec les *).")),
    'phone_hint': (tr('Tél. masqué'), '+33 * ** ** ** 78', r'\+?[0-9* ]{4,25}',
                   tr("Le numéro tel qu'Instagram l'affiche (avec les *).")),
    'query': (tr('Mot-clé'), 'leak database', r"[^\x00-\x1f\"<>|&;`$]{2,100}",
              tr("Un ou plusieurs mots à chercher sur le dark web.")),
    'url': (tr('URL'), 'http://2gzyxa5ihm7nsggfxnu52rck2vv4rvmdlkiu3zzui5du4xyclen53wid.onion', r"https?://[A-Za-z0-9.\-]+(?::\d+)?(?:/[\w./\-?=&%~+]*)?",
            tr("Adresse complète avec http:// (.onion ou site classique).")),
    'video': (tr('Lien YouTube'), 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
              r"https?://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?(?:[\w.%\-]+=[\w.%\-]*&)*v=|shorts/|embed/|live/)|youtu\.be/)"
              r"[\w\-]{11}(?:[?&][\w.%\-]+=[\w.%\-]*)*",
              tr("Lien d'une vidéo YouTube (youtube.com/watch?v=..., youtu.be/..., /shorts/...).")),
}

CATEGORIES = ['Email', 'Pseudo', 'Nom / Prénom','Réseaux sociaux', 'Téléphone', 'Domaine / Web', 'Réseau',
              'Vidéo', 'Dark web', 'Bibliothèques']

# Outils sans __main__ : appel de leur fonction main avec les arguments passés après le code
HOLEHE = 'import sys; from holehe.core import main; sys.argv[0] = "holehe"; main()'
TOUTATIS = 'import sys; from toutatis.core import main; sys.argv[0] = "toutatis"; main()'
YT_TOOLS = os.path.join(HERE, 'yt_tools.py')  # sous-titres et commentaires YouTube, sortie lisible
ONIONSEARCH = 'import sys; from onionsearch.core import scrape; sys.argv[0] = "onionsearch"; scrape()'

# input : saisie principale ({target}) ; extra : saisies suivantes ({target2}, {target3})
# native_pdf : l'outil écrit son propre PDF, gardé à la place du rapport généré
# tor : nécessite Tor (démarré automatiquement) ; console : outil interactif ouvert dans une console
TOOLS = [
    {'name': 'Holehe', 'cat': 'Email', 'input': 'email', 'folder': 'holehe',
     'desc': "Sites où l'email est inscrit ([+] = inscrit). Les sites trouvés sont listés en haut du rapport.",
     'cmd': ['python', '-c', HOLEHE, '{target}', '--no-color', '--no-clear']},
    {'name': 'GitSint (email)', 'cat': 'Email', 'input': 'email', 'folder': 'GitSint',
     'desc': "Retrouve le profil GitHub associé à l'email (lien du profil). Mode light : recherche publique, sans compte.",
     'cmd': ['python', 'gitsint.py', '-l', '-e', '{target}'],
     'no_result': 'has not GitHub account'},  # GitSint sort en code 1 quand aucun compte : résultat, pas échec
    {'name': 'Blackbird (email)', 'cat': 'Email', 'input': 'email', 'folder': 'blackbird',
     'desc': "Comptes liés à l'email avec le lien de chaque profil. Rapport PDF natif de Blackbird.",
     'cmd': ['python', 'blackbird.py', '-e', '{target}', '--no-update', '--pdf'], 'native_pdf': True},
    {'name': 'user-scanner (email)', 'cat': 'Email', 'input': 'email', 'folder': 'user-scanner',
     'desc': "Comptes liés à l'email. Rapport PDF natif de user-scanner.",
     'cmd': ['python', '-m', 'user_scanner', '-e', '{target}', '-f', 'pdf',
             '-o', os.path.join('{outdir}', 'user-scanner.pdf')], 'native_pdf': True},
    {'name': 'Eyes', 'cat': 'Email', 'input': 'email', 'folder': 'Eyes',
     'desc': "Comptes et infos publiques liés à l'email (modules multiples).",
     'cmd': ['python', 'eyes.py', '{target}']},
    {'name': 'Zehef', 'cat': 'Email', 'input': 'email', 'folder': 'Zehef',
     'desc': "Fuites, pastes et comptes liés à l'email.",
     'cmd': ['python', 'zehef.py', '{target}']},
    {'name': 'h8mail', 'cat': 'Email', 'input': 'email', 'folder': 'h8mail',
     'desc': "Cherche l'email dans des fuites de données (plus de résultats avec des clés API).",
     'cmd': ['python', '-m', 'h8mail', '-t', '{target}']},
    {'name': 'Sherlock', 'cat': 'Pseudo', 'input': 'pseudo', 'folder': 'sherlock',
     'desc': "Cherche le pseudo sur des centaines de sites (liens des profils + CSV).",
     'cmd': ['python', '-m', 'sherlock_project', '{target}', '--no-color', '--csv', '--folderoutput', '{outdir}']},
    {'name': 'Maigret', 'cat': 'Pseudo', 'input': 'pseudo', 'folder': 'maigret',
     'desc': "Recherche de pseudo approfondie. Rapport PDF natif de Maigret. Plus lent.",
     'cmd': ['python', '-m', 'maigret', '{target}', '--pdf', '--folderoutput', '{outdir}'], 'native_pdf': True},
    {'name': 'Blackbird (pseudo)', 'cat': 'Pseudo', 'input': 'pseudo', 'folder': 'blackbird',
     'desc': "Cherche le pseudo sur les réseaux sociaux. Rapport PDF natif de Blackbird.",
     'cmd': ['python', 'blackbird.py', '-u', '{target}', '--no-update', '--pdf'], 'native_pdf': True},
    {'name': 'user-scanner (pseudo)', 'cat': 'Pseudo', 'input': 'pseudo', 'folder': 'user-scanner',
     'desc': "Cherche le pseudo sur de nombreuses plateformes. Rapport PDF natif de user-scanner.",
     'cmd': ['python', '-m', 'user_scanner', '-u', '{target}', '-f', 'pdf',
             '-o', os.path.join('{outdir}', 'user-scanner.pdf')], 'native_pdf': True},
    {'name': 'GitSint (pseudo)', 'cat': 'Pseudo', 'input': 'pseudo', 'folder': 'GitSint',
     'desc': "Infos publiques d'un compte GitHub (pseudo GitHub existant).",
     'cmd': ['python', 'gitsint.py', '-u', '{target}']},
    {'name': 'Recherche web (nom)', 'cat': 'Nom / Prénom', 'input': 'name', 'folder': None,
     'desc': "Liens de recherche sur le nom exact (Google, LinkedIn, Facebook, Pages Blanches, Pappers...) "
             "et pseudos probables.",
     'cmd': ['python', os.path.join(HERE, 'name_search.py'), '{target}']},
    {'name': 'Sherlock (pseudos probables)', 'cat': 'Nom / Prénom', 'input': 'name', 'folder': 'sherlock',
     'desc': "Teste les pseudos tirés du nom (jeandupont, jean.dupont, jdupont...) sur des centaines de sites.",
     'cmd': ['python', '-m', 'sherlock_project', '{variants}', '--no-color', '--csv', '--folderoutput', '{outdir}']},
    {'name': 'Maigret (pseudos probables)', 'cat': 'Nom / Prénom', 'input': 'name', 'folder': 'maigret',
     'desc': "Comme Sherlock, avec plus de détails par profil. Long : un rapport PDF par pseudo.",
     'cmd': ['python', '-m', 'maigret', '{variants}', '--pdf', '--folderoutput', '{outdir}'], 'native_pdf': True,
     'timeout': 3 * 3600},
    {'name': 'Toutatis', 'cat': 'Réseaux sociaux', 'input': 'pseudo', 'folder': 'toutatis',
     'desc': "Instagram : infos d'un compte (email/téléphone masqués, ID, bio...). "
             "Nécessite le sessionid Instagram dans launcher\\config.ini. "
             "Désactivé par défaut : Instagram refuse ses appels depuis le 25/11/2026 et sa collecte automatisée "
             "est contraire aux CGU de Meta.",
     'cmd': ['python', '-c', TOUTATIS, '-u', '{target}', '-s', '{ig_session}']},
    {'name': 'yesitsme', 'cat': 'Réseaux sociaux', 'input': 'name', 'extra': ['email_hint', 'phone_hint'],
     'folder': 'yesitsme',
     'desc': "Instagram : retrouve un compte à partir du nom + email et téléphone masqués. "
             "Nécessite le sessionid Instagram dans launcher\\config.ini. "
             "Désactivé par défaut : même API Instagram que Toutatis, refusée depuis le 25/11/2026, "
             "et collecte contraire aux CGU de Meta.",
     'cmd': ['python', 'yesitsme.py', '-s', '{ig_session}', '-n', '{target}', '-e', '{target2}',
             '-p', '{target3}', '-t', '10']},
    {'name': 'PhoneInfoga', 'cat': 'Téléphone', 'input': 'phone', 'folder': 'phoneinfoga',
     'desc': "Infos sur le numéro (pays, opérateur, liens de recherche).",
     'cmd': [os.path.join('bin', 'phoneinfoga' + EXE), 'scan', '-n', '{target}']},
    {'name': 'xurlfind3r', 'cat': 'Domaine / Web', 'input': 'domain', 'folder': 'xurlfind3r',
     'desc': "Liste les URLs connues d'un domaine. Peut être énorme sur un gros site (texte complet à côté du PDF).",
     'cmd': [os.path.join('bin', 'xurlfind3r' + EXE), '-d', '{target}', '-m']},
    {'name': 'Photon', 'cat': 'Domaine / Web', 'input': 'domain', 'folder': 'Photon',
     'desc': "Parcourt le site (2 niveaux) : liens, emails, comptes sociaux, fichiers, "
             "scripts, clés d'API exposées. Contacte directement le site. Résultats dans le dossier Reports de la cible.",
     # sans --wayback ni --dns : plantent si archive.org répond mal, et le service DNS (spyse.com) a fermé
     'cmd': ['python', '-W', 'ignore', 'photon.py', '-u', 'https://{target}', '-l', '2', '-t', '10', '--keys', '-o', os.path.join('{outdir}', 'photon')], 'active': True},
    {'name': 'robofinder', 'cat': 'Domaine / Web', 'input': 'domain', 'folder': 'robofinder',
     'desc': "Anciens fichiers robots.txt d'un domaine via Archive.org (chemins cachés).",
     'cmd': ['python', '-m', 'robofinder', '-u', 'https://{target}', '-s']},
    # bbot ne s'installe pas sous Windows (dépendance native blasthttp) : image Docker officielle
    {'name': 'bbot (sous-domaines)', 'cat': 'Domaine / Web', 'input': 'domain', 'folder': None,
     'desc': "Cartographie passive d'un domaine : sous-domaines, IP, e-mails (dizaines de sources, sans contact "
             "direct avec la cible). Nécessite Docker démarré ; le 1er lancement télécharge l'image (~1 Go).",
     'cmd': ['docker', 'run', '--rm', 'blacklanternsecurity/bbot:stable', '-t', '{target}',
             '-p', 'subdomain-enum', '-rf', 'passive', '-y'], 'timeout': 3600},
    {'name': 'Nmap', 'cat': 'Réseau', 'input': 'host', 'folder': 'nmap',
     'desc': "Ports ouverts et services d'une IP, d'une plage ou d'un domaine. "
             "Mode sans pilote (Npcap absent). Compter 2 à 5 min ; les ports ouverts s'affichent au fil du scan.",
     # -Pn : beaucoup d'IP (box, pare-feu) ne répondent pas au ping : sans lui, Nmap les dit « down » et s'arrête
     # -v et --stats-every : ports trouvés et avancement affichés pendant le scan (sinon rien avant la fin)
     'cmd': ['nmap', '--unprivileged', '-Pn', '-sT', '-sV', '-T4', '-v', '--stats-every', '30s',
             '{target}'], 'active': True},
    {'name': 'ipinfo', 'cat': 'Réseau', 'input': 'host', 'folder': None,
     'desc': "Localisation approximative, pays, opérateur et nom d'hôte d'une IP (ipinfo.io, sans clé). "
             "Un domaine est d'abord résolu en IP.",
     'cmd': ['python', os.path.join(HERE, 'ip_info.py'), '{target}']},
    {'name': 'ngrok', 'cat': 'Réseau', 'input': 'port', 'folder': None,
     'desc': "Expose un port local sur Internet (nécessite un compte ngrok). Bouton Arrêter pour couper.",
     'cmd': ['ngrok', 'http', '{target}', '--log', 'stdout'], 'timeout': None},
    {'name': 'OnionSearch', 'cat': 'Dark web', 'input': 'query', 'folder': 'DarkWeb/OnionSearch', 'tor': True,
     'desc': "Cherche le mot-clé sur les moteurs de recherche .onion (via Tor). Résultats aussi en CSV.",
     'cmd': ['python', '-c', ONIONSEARCH, '{target}', '--limit', '3',
             '--output', os.path.join('{outdir}', 'onionsearch.csv')]},
    {'name': 'Darkdump', 'cat': 'Dark web', 'input': 'query', 'folder': 'DarkWeb/darkdump', 'tor': True,
     'desc': "Recherche de sites .onion par mot-clé (titre, description, lien .onion).",
     'cmd': ['python', 'darkdump.py', '-q', '{target}', '-a', '20']},
    {'name': 'TorCrawl', 'cat': 'Dark web', 'input': 'url', 'folder': 'DarkWeb/TorCrawl', 'tor': True,
     'desc': "Explore une page (.onion ou non) via Tor ; la liste des liens trouvés est rangée avec le rapport.",
     'cmd': ['python', 'torcrawl.py', '-v', '-u', '{target}', '-c', '-d', '1', '-f', '{outdir}']},
    {'name': 'TorBot', 'cat': 'Dark web', 'input': 'url', 'folder': 'DarkWeb/TorBot', 'tor': True,
     'desc': "Crawler .onion : liens et infos d'un site (via Tor).",
     'cmd': ['python', 'main.py', '-u', '{target}', '--depth', '1', '--visualize', 'table']},
    {'name': 'onioff', 'cat': 'Dark web', 'input': 'url', 'folder': 'DarkWeb/onioff', 'tor': True,
     'desc': "Vérifie si une adresse .onion est en ligne et récupère son titre.",
     'cmd': ['python', 'onioff.py', '{target}', '-o', os.path.join('{outdir}', 'onioff.txt')]},
    {'name': 'Katana (dorks)', 'cat': 'Dark web', 'console': ['python', 'kds.py'], 'folder': 'DarkWeb/Katana',
     'desc': "Outil interactif (Google dorks, option Tor) : s'ouvre dans une console, sans rapport automatique."},
    {'name': 'Darkus', 'cat': 'Dark web', 'console': ['python', 'Main.py'], 'folder': 'DarkWeb/Darkus',
     'desc': "Moteur de recherche .onion interactif : s'ouvre dans une console, sans rapport automatique."},
    {'name': 'Robin (IA)', 'cat': 'Dark web', 'folder': 'DarkWeb/robin',
     'desc': "Investigation dark web assistée par IA. Nécessite une clé API de LLM : configuration manuelle (README)."},
    {'name': 'VigilantOnion', 'cat': 'Dark web', 'folder': 'DarkWeb/VigilantOnion',
     'desc': "Surveillance de sites .onion avec base de données. Configuration manuelle (config.yml)."},
    {'name': 'OnionIngestor', 'cat': 'Dark web', 'folder': 'DarkWeb/OnionIngestor',
     'desc': "Collecte continue de sources .onion. Configuration manuelle (ElasticSearch...)."},
    {'name': 'Midnight Sea', 'cat': 'Dark web', 'folder': 'DarkWeb/midnight_sea',
     'desc': "Framework de crawling dark web (Python 3.7 à 3.10, Docker). Configuration manuelle."},
    {'name': 'Prying Deep', 'cat': 'Dark web', 'folder': 'DarkWeb/pryingdeep',
     'desc': "Crawler dark web en Go avec PostgreSQL. Configuration manuelle."},
    {'name': 'OnionScan', 'cat': 'Dark web', 'folder': 'DarkWeb/onionscan',
     'desc': "Audit de services .onion (Go, projet ancien). Compilation manuelle."},
    {'name': 'Onion-nmap', 'cat': 'Dark web', 'folder': 'DarkWeb/docker-onion-nmap',
     'desc': "Nmap à travers Tor, en conteneur Docker. Nécessite Docker."},
    {'name': 'Darkfox', 'cat': 'Dark web', 'folder': 'DarkWeb/darkfox',
     'desc': "Scripts d'installation d'une VM d'investigation dark web (Linux)."},
    {'name': 'Ahmia (site)', 'cat': 'Dark web', 'folder': 'DarkWeb/ahmia-site',
     'desc': "Code du moteur de recherche Ahmia (site Django). Utilisable en ligne : ahmia.fi."},
    {'name': 'deepdarkCTI', 'cat': 'Dark web', 'folder': 'DarkWeb/deepdarkCTI',
     'desc': "Listes de sources (forums, marchés, canaux Telegram...) en fichiers Markdown."},
    {'name': 'Sous-titres YouTube', 'cat': 'Vidéo', 'input': 'video', 'folder': 'youtube-transcript-api',
     'desc': "Texte complet de la vidéo, horodaté (sous-titres manuels ou automatiques ; français ou anglais d'abord).",
     'cmd': ['python', YT_TOOLS, 'transcript', '{target}']},
    {'name': 'Commentaires YouTube', 'cat': 'Vidéo', 'input': 'video', 'folder': 'youtube-comment-downloader',
     'desc': "Les 500 commentaires les plus populaires : auteur, date, j'aime, et le lien de la chaîne de chaque auteur.",
     'cmd': ['python', YT_TOOLS, 'comments', '{target}']},
    {'name': 'Chat de direct YouTube', 'cat': 'Vidéo', 'input': 'video', 'folder': 'yt-dlp',
     'desc': "Messages du chat d'un direct terminé, horodatés, et les auteurs les plus actifs avec le lien de leur chaîne.",
     'cmd': ['python', YT_TOOLS, 'chat', '{target}']},
    {'name': 'instagrapi', 'cat': 'Bibliothèques', 'folder': 'instagrapi',
     'desc': "Bibliothèque Python pour Instagram, à utiliser dans vos scripts. Désactivée par défaut : "
             "collecte contraire aux CGU de Meta."},
    {'name': 'twint', 'cat': 'Bibliothèques', 'folder': 'twint',
     'desc': "Bibliothèque de scraping Twitter/X (projet archivé, peut ne plus fonctionner)."},
    {'name': 'socid-extractor', 'cat': 'Bibliothèques', 'folder': 'socid-extractor',
     'desc': "Extrait les identifiants d'une page de profil (bibliothèque)."},
    {'name': 'stem', 'cat': 'Bibliothèques', 'folder': 'stem',
     'desc': "Contrôle de Tor depuis Python (bibliothèque)."},
    {'name': 'torrequest', 'cat': 'Bibliothèques', 'folder': 'torrequest',
     'desc': "Requêtes HTTP via Tor (bibliothèque)."},
]


def _add_run_all_entries():
    """Ajoute en tête de chaque usage une entrée « ★ Tous les outils » par type de saisie (2 outils ou plus)."""
    groups = {}
    for t in TOOLS:
        # exclus : ngrok (ne se termine pas), outils à plusieurs saisies ou qui demandent un cookie,
        # scans actifs (Photon, Nmap : confirmation à chaque lancement, jamais dans une série)
        if (t.get('cmd') and not t.get('extra') and t['name'] != 'ngrok' and not t.get('active')
                and not any('{ig_session}' in p for p in t['cmd'])):
            groups.setdefault((t['cat'], t['input']), []).append(t['name'])
    for (cat, kind), names in reversed(list(groups.items())):
        if len(names) >= 2:
            first = next(i for i, t in enumerate(TOOLS) if t['cat'] == cat)
            TOOLS.insert(first, {
                'name': f'★ Tous les outils ({INPUTS[kind][0].lower()})', 'cat': cat, 'input': kind, 'all': names,
                'desc': "Lance tous les outils de cette section à la suite, chacun avec son rapport, "
                        "puis une synthèse PDF avec tous les liens trouvés. « Arrêter » stoppe toute la série."})


_add_run_all_entries()


def load_plugin_tools():
    """Ajoute à TOOLS les plugins valides, approuvés et activés (après les outils intégrés).
    Un plugin défaillant n'empêche jamais le démarrage."""
    try:
        for t in plugins.plugin_tools(INPUTS, {t['name'] for t in TOOLS}):
            if t['cat'] not in CATEGORIES:
                CATEGORIES.append(t['cat'])
            TOOLS.append(t)
    except Exception:
        log.exception('Plugins : chargement impossible')


def reload_plugin_tools():
    TOOLS[:] = [t for t in TOOLS if not t.get('plugin')]
    load_plugin_tools()


def state_key(name):
    """Clé de l'état d'un outil : id du plugin, ou nom de l'outil intégré."""
    return next((t.get('plugin') or t['name'] for t in TOOLS if t['name'] == name), name)


load_plugin_tools()


def tool_label(tool):
    """Nom affiché d'un outil (les entrées « Tous les outils » sont traduites ; les noms d'outils restent tels quels)."""
    if tool.get('all'):
        return tr('★ Tous les outils ({kind})', kind=INPUTS[tool['input']][0].lower())
    return tool['name']


def tool_folder(tool):
    return os.path.join(TOOLS_DIR, *tool['folder'].split('/')) if tool.get('folder') else None


def tool_inputs(tool):
    return ([tool['input']] + tool.get('extra', [])) if tool.get('input') else []


# recherche rapide : type détecté par enrich.kind_of -> saisies d'outils acceptées, dans l'ordre de préférence
KIND_INPUTS = {'email': ('email',), 'phone': ('phone',), 'domain': ('domain', 'host'), 'ip': ('host',),
               'url': ('video', 'url'), 'username': ('pseudo', 'query'), 'address': ('name', 'query')}


def _accepts(kind, text):
    try:
        normalize_target(kind, text)
        return True
    except ValueError:
        return False


def tools_for(text, tools):
    """(type détecté, outils dont l'unique saisie accepte ce texte), triés par saisie préférée."""
    kind = enrich.kind_of(text)
    kinds = KIND_INPUTS.get(kind, ())
    if kind in ('username', 'address') and identify.identify(text):
        # clé, jeton, IBAN, carte... : les outils pseudo / nom n'ont pas de sens et enverraient le texte à des sites
        return kind, []
    found = [t for t in tools if len(tool_inputs(t)) == 1 and t['input'] in kinds and _accepts(t['input'], text)]
    return kind, sorted(found, key=lambda t: kinds.index(t['input']))


def normalize_target(kind, raw):
    """Nettoie et valide une saisie. Lève ValueError avec un message clair."""
    label, example, pattern, _ = INPUTS[kind]
    value = re.sub(r'\s+', ' ', raw.strip())
    if kind == 'phone':
        value = re.sub(r'[\s.\-()]', '', value)
        if re.fullmatch(r'0[1-9][0-9]{8}', value):  # numéro français 0X XX XX XX XX
            value = '+33' + value[1:]
    if not value or value.startswith('-') or not re.fullmatch(pattern, value):
        raise ValueError(tr('{label} invalide. Exemple : {example}', label=label, example=example))
    return value


def read_secret(section, key):
    return security.unquote(security.read_config(CONFIG_FILE).get(section, key, fallback=''))  # guillemets tolérés


WIN_DIRS = {'nmap': (r'%ProgramFiles(x86)%\Nmap', r'%ProgramFiles%\Nmap')}


def resolve_exe(exe, cwd):
    if exe == 'python':
        return PYTHON
    local = os.path.join(cwd, exe)
    if os.path.isfile(local):
        return local
    # PATH du registre en secours : un outil installé après l'ouverture de session reste trouvable
    found = shutil.which(exe) or shutil.which(exe, path=registry_path())
    if not found and WIN:
        # dossier d'installation standard : une mise à jour de Nmap peut retirer son dossier du PATH
        found = shutil.which(exe, path=os.pathsep.join(os.path.expandvars(d) for d in WIN_DIRS.get(exe, ())))
    return found or exe


def registry_path():
    if not WIN:
        return ''
    import winreg
    parts = []
    for root, key in ((winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\Session Manager\Environment'),
                      (winreg.HKEY_CURRENT_USER, 'Environment')):
        try:
            with winreg.OpenKey(root, key) as k:
                parts.append(os.path.expandvars(winreg.QueryValueEx(k, 'Path')[0]))
        except OSError:
            pass
    return os.pathsep.join(parts)


def build_command(tool, raws, need_secrets=True):
    """Retourne (args, cwd, cible, args affichables sans secret). Lève ValueError si impossible."""
    kinds = tool_inputs(tool)
    if not kinds:
        raise ValueError(tr("{v} n'a pas de commande automatique.", v=tool['name']))
    raws = [raws] if isinstance(raws, str) else list(raws)
    raws += [''] * (len(kinds) - len(raws))
    values = [normalize_target(k, r) for k, r in zip(kinds, raws)]
    target = values[0]
    if tool.get('all'):
        return [], TOOLS_DIR, target, [tr('Lance à la suite : ') + ', '.join(tool['all'])]
    cwd = tool_folder(tool) or (TOOLS_DIR if os.path.isdir(TOOLS_DIR) else HERE)  # Tools/ absent : installation neuve
    subs = {'{outdir}': rr.target_dir(target)}  # un dossier par cible dans Reports
    for i, v in enumerate(values):
        subs['{target}' if i == 0 else f'{{target{i + 1}}}'] = v
    secrets = {}
    if any('{ig_session}' in p for p in tool['cmd']):
        session = read_secret('instagram', 'sessionid')
        if need_secrets and not session:
            raise ValueError(tr("Ajoutez votre cookie sessionid Instagram dans launcher\\config.ini "
                             "(compte secondaire conseillé), puis relancez."))
        secrets['{ig_session}'] = session

    def fill(part, hide):
        for k, v in subs.items():
            part = part.replace(k, v)
        for k, v in secrets.items():
            # le secret n'est jamais affiché ni écrit dans le rapport, seulement son état
            part = part.replace(k, (tr('<sessionid configuré>') if v else tr('<sessionid manquant>')) if hide else v)
        return part

    cmd = []
    for p in tool['cmd']:  # {variants} : un argument par pseudo tiré du nom
        cmd += ns.variants(target) if p == '{variants}' else [p]
    args = [fill(p, False) for p in cmd]
    shown = [fill(p, True) for p in cmd]
    args[0] = shown[0] = resolve_exe(args[0], cwd)
    if tool.get('plugin') and args[0].lower().endswith(plugins.SCRIPT_EXT):  # ex. nom simple résolu en .cmd par PATHEXT
        raise ValueError(tr('{v} : {v2} refusé (script lancé via cmd.exe).', v=tool['name'], v2=os.path.basename(args[0])))
    return args, cwd, target, shown


def preview(tool, raws):
    """Commande affichée pendant la saisie (secrets masqués)."""
    kinds = tool_inputs(tool)
    if not kinds:
        return ''
    if tool.get('all'):
        return tr('Lance à la suite : ') + ', '.join(tool['all'])
    try:
        shown = build_command(tool, raws, need_secrets=False)[3]
    except ValueError:
        shown = list(tool['cmd'])
        for i, k in enumerate(kinds):
            ph = '{target}' if i == 0 else f'{{target{i + 1}}}'
            shown = [p.replace(ph, f'<{INPUTS[k][0].lower()}>') for p in shown]
        shown = [p.replace('{outdir}', tr('<dossier de la cible>')).replace('{variants}', tr('<pseudos tirés du nom>')).replace('{ig_session}', '<sessionid>')
                 for p in shown]
    shown = [os.path.basename(shown[0])] + shown[1:]
    if shown[0].lower().startswith('python') and len(shown) > 2 and shown[1] == '-c':
        shown = [tool['name'].split(' ')[0].lower()] + shown[3:]  # plus lisible que le code python
    return ' '.join(shown)


_tor_proc = None


def tor_running():
    try:
        with socket.create_connection(('127.0.0.1', TOR_PORT), timeout=1):
            return True
    except OSError:
        return False


def ensure_tor(on_line):
    """Démarre Tor (proxy SOCKS 127.0.0.1:9050) s'il ne tourne pas. Retourne True si prêt."""
    global _tor_proc, TOR_EXE
    if tor_running():
        return True
    TOR_EXE = find_tor()  # installé depuis le démarrage de Noctule ?
    if not os.path.isfile(TOR_EXE):
        on_line(tr("Tor introuvable ({p}). Bouton « Installer Tor » (Assistant IA), ou lancez un proxy Tor sur le port 9050.", p=TOR_EXE))
        return False
    on_line('Démarrage de Tor (jusqu\'à 2 minutes)...')
    data_dir = os.path.join(HERE, 'tor-data')
    os.makedirs(data_dir, exist_ok=True)
    _tor_proc = subprocess.Popen([TOR_EXE, '--SocksPort', str(TOR_PORT), '--DataDirectory', data_dir],
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                 text=True, encoding='utf-8', errors='replace', creationflags=CREATE_NO_WINDOW)
    ready = threading.Event()

    def drain():  # lit la sortie de Tor en continu (sinon il se bloque quand le tampon est plein)
        for line in _tor_proc.stdout:
            if 'Bootstrapped 100%' in line:
                ready.set()

    threading.Thread(target=drain, daemon=True).start()
    if ready.wait(120):
        on_line('Tor est prêt.')
        return True
    on_line('Tor ne s\'est pas connecté en 2 minutes (réseau bloqué ?).')
    return False


def install_tor():
    """Installe Tor : Homebrew (Mac) ou apt (Linux) dans un terminal visible ; sinon page officielle (Windows :
    l'installateur de Tor Browser le met sur le Bureau, là où Noctule le cherche). Retourne le texte à afficher."""
    brew = shutil.which('brew') or next((p for p in ('/opt/homebrew/bin/brew', '/usr/local/bin/brew')
                                         if os.path.isfile(p)), None)
    if sys.platform == 'darwin' and brew:
        open_console([brew, 'install', 'tor'], HERE)
        return tr("Installation de Tor dans le Terminal (Homebrew). À la fin, relancez la recherche.")
    if not WIN and sys.platform != 'darwin' and shutil.which('apt-get'):
        open_console(['sudo', 'apt-get', 'install', '-y', 'tor'], HERE)
        return tr("Installation de Tor dans un terminal : tapez votre mot de passe si demandé.")
    webbrowser.open(TOR_PAGE)
    return (tr("Téléchargez Tor Browser et installez-le à l'emplacement proposé (le Bureau).") if WIN else
            tr("Installez Tor Browser dans Applications (ou Homebrew puis « brew install tor »)."))


def stop_tor():
    if _tor_proc and _tor_proc.poll() is None:
        _tor_proc.terminate()


def _new_pdfs(dirs, since):
    found = []
    for d in dirs:
        for root, _, files in os.walk(d):
            for f in files:
                p = os.path.join(root, f)
                if f.lower().endswith('.pdf') and os.path.getmtime(p) >= since:
                    found.append(p)
    return found


def series_text(i, n, name):
    """Texte d'avancement d'une série « Tous les outils »."""
    return tr('Outil {i}/{n} : {name}', i=i, n=n, name=name)


def execute_all(tool, raws, on_line, on_start, cancel, on_done=None, on_step=None):
    """Lance chaque outil installé de tool['all'] à la suite, puis écrit la synthèse.
    Retourne (0 si au moins un outil a abouti sinon 1, synthèse, liens)."""
    target = build_command(tool, raws)[2]
    by_name = {t['name']: t for t in TOOLS}
    results, links_by_url = [], {}
    state = plugins.load_state()
    names = [n for n in tool['all'] if plugins.is_enabled(state, n)]  # outil intégré désactivé : ignoré
    for i, name in enumerate(names, 1):
        if cancel.is_set():
            results.append((name, None, None, 0))
            continue
        if tool_missing(by_name[name]):  # pas lancé : ni rapport, ni chronologie, ni « outil utilisé »
            on_line(f'\n===== {name} ({i}/{len(names)}) =====\n' + missing_text(name))
            results.append((name, 'absent', None, 0))
            continue
        on_line(f'\n===== {name} ({i}/{len(names)}) =====')
        if on_step:
            on_step(i, len(names), name)
        try:
            rc, path, links = execute(by_name[name], raws, on_line, on_start, cancel=cancel, on_done=on_done)
        except Exception as exc:  # un outil en échec n'arrête pas la série
            log.exception('%s : échec', name)
            on_line(f'{name} : échec ({exc})')
            rc, path, links = -1, None, []
        results.append((name, None if cancel.is_set() else rc, path, len(links)))
        for url in links:
            links_by_url.setdefault(url, []).append(name)
    path = rr.report_path('Synthese', target)
    rr.write_summary(path, target, results, links_by_url)
    ok = any(rc == 0 for _, rc, _, _ in results)
    return (0 if ok else 1), path, list(links_by_url)  # 1 : aucun outil n'a abouti


def _minutes(seconds):
    """Durée lisible en minutes : 45 s -> « 0,75 », 1800 s -> « 30 »."""
    return f'{seconds / 60:.2f}'.rstrip('0').rstrip('.').replace('.', ',')


def execute(tool, raws, on_line=lambda line: None, on_start=lambda proc: None, cancel=None, on_done=None, on_step=None):
    """Lance l'outil, transmet chaque ligne, range le rapport. Retourne (code, chemin du rapport, liens).
    on_done(outil, code, rapport, liens) est appelé pour chaque outil terminé (chaque outil d'une série)."""
    cancel = cancel or threading.Event()
    if tool.get('all'):
        return execute_all(tool, raws, on_line, on_start, cancel, on_done, on_step)
    args, cwd, target, shown = build_command(tool, raws)
    outdir = rr.target_dir(target)
    os.makedirs(outdir, exist_ok=True)  # les rapports natifs des outils y vont aussi
    secrets = security.config_secrets(CONFIG_FILE)
    lines = []

    last_out = [time.time()]

    def emit(line):
        line = security.redact(line, secrets)  # un outil qui réaffiche ses arguments ne fuit pas le cookie
        lines.append(line)
        last_out[0] = time.time()
        on_line(line)

    start = time.time() - 1
    log.info('Lancement %s : %s', tool['name'], ' '.join(shown))
    if tool.get('tor') and not ensure_tor(emit):
        rc = -1
    elif cancel.is_set():  # « Arrêter » pendant le démarrage de Tor
        emit('Arrêté avant le lancement.')
        rc = -1
    else:
        # PYTHONUTF8 : sans lui, certains outils plantent en écrivant leurs fichiers (encodage Windows)
        env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1', PYTHONUNBUFFERED='1', NO_COLOR='1')
        try:
            proc = subprocess.Popen(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, text=True, encoding='utf-8',
                                    errors='replace', env=env, **security.popen_group_kwargs())
        except OSError as exc:
            emit(f"Impossible de lancer {args[0]} : {exc}")
            rc = -1
        else:
            security.track(proc)
            on_start(proc)
            timeout = tool.get('timeout', DEFAULT_TIMEOUT)
            idle = tool.get('idle_timeout', IDLE_TIMEOUT) if timeout else None
            timed_out, went_idle, finished = threading.Event(), threading.Event(), threading.Event()

            def watch():  # « Arrêter », délai maximal et outil muet, jusqu'à la fin de la lecture (enfants compris)
                deadline = time.time() + timeout if timeout else None
                last_out[0] = time.time()
                while not finished.wait(0.5):
                    if idle and time.time() - last_out[0] > idle and not cancel.is_set():
                        went_idle.set()
                    if cancel.is_set() or went_idle.is_set() or (deadline and time.time() > deadline):
                        if not cancel.is_set() and not went_idle.is_set():
                            timed_out.set()
                        security.kill_tree(proc)
                        return

            threading.Thread(target=watch, daemon=True).start()
            try:
                for raw_line in proc.stdout:
                    line = rr.clean_line(raw_line)
                    if line is not None:
                        emit(line)
                rc = proc.wait()
            finally:
                finished.set()
            if went_idle.is_set():
                emit(tr('Arrêté : aucune sortie depuis {m} min (outil bloqué ?).', m=_minutes(idle)))
            elif timed_out.is_set():
                emit(tr('Arrêté : délai maximal dépassé ({m} min).', m=_minutes(timeout)))
            elif rc and tool.get('no_result') and any(tool['no_result'] in l for l in lines):
                rc = 0
                emit(tr("Aucun compte trouvé : c'est un résultat, pas une erreur."))
    log.info('Fin %s : code %s', tool['name'], rc)
    links = rr.extract_links(lines)
    path = _report(tool, target, shown, rc, lines, links, outdir, cwd, start, emit)
    if on_done:
        on_done(tool['name'], rc, path, links)
    return rc, path, links


def _report(tool, target, shown, rc, lines, links, outdir, cwd, start, emit):
    """Range le PDF natif de l'outil s'il en a produit un, sinon écrit le rapport. Retourne son chemin."""

    if tool.get('native_pdf'):
        natives = []
        stamp_name = os.path.basename(rr.report_path(tool['name'], target, ''))
        for p in _new_pdfs([outdir, cwd], start):
            if re.match(r'\d{4}-\d\d-\d\d_', os.path.basename(p)):
                continue  # rapport déjà rangé par le lanceur
            # rangé dans le dossier de la cible, nom horodaté pour ne pas écraser les précédents
            # (ex. Blackbird écrit dans son dossier results, Maigret écrase report_<pseudo>.pdf)
            dest = os.path.join(outdir, f'{stamp_name}_{os.path.basename(p)}')
            shutil.move(p, dest)
            natives.append(dest)
        if natives:
            if links:  # le PDF natif reste intact ; les liens trouvés sont mis à côté
                with open(rr.report_path(tool['name'] + '_liens', target, '.txt'), 'w', encoding='utf-8') as f:
                    f.write('\n'.join(links))
            return max(natives, key=os.path.getmtime)
        emit("(Pas de PDF natif produit : rapport généré à partir de la sortie.)")

    path = rr.report_path(tool['name'], target)
    rr.write_pdf(path, tool['name'], target, shown, rc, lines, links)
    return path


ROOT = os.path.dirname(HERE)


def installer_folders():
    """Dossiers d'outils (relatifs à Tools) que l'installateur sait installer, lus dans install.ps1."""
    try:
        with open(os.path.join(ROOT, 'install.ps1'), encoding='utf-8-sig') as f:
            return set(re.findall(r"'([\w./-]+)\|[\w.-]+/[\w.-]+\|\w+'", f.read()))
    except OSError:
        return set()


def tool_missing(tool):
    """Vrai si l'outil a un dossier dans Tools et qu'il n'existe pas (outil jamais installé ou supprimé)."""
    folder = tool_folder(tool)
    return bool(folder) and not os.path.isdir(folder)


def missing_text(name):
    return tr("{name} n'est pas installé. Page Outils : sélectionnez-le, puis « Installer ».", name=name)


def install_command(tool):
    folder = tool_folder(tool)
    if folder and not os.path.isdir(folder):  # outil absent : l'installateur ne traite que lui
        if tool['folder'] not in installer_folders():
            return None
        leaf = tool['folder'].split('/')[-1]
        if WIN:
            return ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                    os.path.join(ROOT, 'install.ps1'), '-Only', leaf], ROOT
        return ['bash', os.path.join(ROOT, 'install.sh'), '--only', leaf], ROOT
    if not folder:
        return None
    if os.path.isfile(os.path.join(folder, 'requirements.txt')):
        return [PYTHON, '-m', 'pip', 'install', '-r', 'requirements.txt'], folder
    if os.path.isfile(os.path.join(folder, 'setup.py')) or os.path.isfile(os.path.join(folder, 'pyproject.toml')):
        return [PYTHON, '-m', 'pip', 'install', '.'], folder
    return None


def open_path(path):
    if WIN:
        os.startfile(path)
    else:
        subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', path])


def open_console(args, cwd):
    """Commande dans une console visible qui reste ouverte à la fin."""
    if WIN:
        subprocess.Popen(['cmd', '/k'] + args, cwd=cwd, creationflags=CREATE_NEW_CONSOLE)
        return
    script = f'cd {shlex.quote(cwd)} && {shlex.join(args)}; exec "${{SHELL:-sh}}"'
    if sys.platform == 'darwin':
        osa = script.replace('\\', '\\\\').replace('"', '\\"')
        subprocess.Popen(['osascript', '-e', f'tell application "Terminal" to do script "{osa}"',
                          '-e', 'tell application "Terminal" to activate'])
        return
    for term in ('x-terminal-emulator', 'gnome-terminal', 'konsole', 'xterm'):
        if shutil.which(term):
            subprocess.Popen([term, '--' if term == 'gnome-terminal' else '-e', 'sh', '-c', script])
            return
    raise OSError(tr('Aucun terminal trouvé (x-terminal-emulator, gnome-terminal, konsole, xterm).'))


# menu latéral : (page, libellé) ; 'cat:X' ouvre la Recherche sur la catégorie X ; None = séparateur
NAV = [('dashboard', tr('Tableau de bord')), ('investigations', tr('Investigations')), ('graph', tr("Graphe d'entités")),
       ('search', tr('Recherche')), (None, tr('Renseignement')), ('cat:Email', tr('Email')), ('cat:Téléphone', tr('Téléphone')),
       ('cat:Domaine / Web', tr('Domaine / Web')), ('cat:Réseau', tr('IP / Réseau')), ('cat:Vidéo', tr('Vidéo')), ('cat:Dark web', tr('Dark web')),
       (None, tr('Analyse')), ('enrich', tr('Enrichissement')), ('file', tr('Fichier / image')), ('tools', tr('Outils')), ('reports', tr('Rapports')),
       ('localai', tr('IA locale')), ('assistant', tr('Assistant IA')), ('settings', tr('Paramètres'))]
# page -> (module, classe), créées au premier affichage
PAGES = {'dashboard': ('pages', 'DashboardPage'), 'investigations': ('pages', 'InvestigationsPage'),
         'reports': ('pages', 'ReportsPage'), 'settings': ('pages', 'SettingsPage'), 'graph': ('graph', 'GraphPage'),
         'enrich': ('intel', 'EnrichPage'), 'file': ('intel', 'FilePage'), 'tools': ('intel', 'ToolsPage'), 'assistant': ('intel', 'AssistantPage'),
         'localai': ('localai_page', 'LocalAIPage')}


class App(tk.Tk):
    def __init__(self, onboarding=False):
        super().__init__()
        self.title(tr('Noctule'))
        # pas d'iconbitmap : icon.ico contient des images PNG que Tk affiche en icône générique
        logo = tk.PhotoImage(file=os.path.join(HERE, 'icon.png'))
        self.iconphoto(True, logo, logo.subsample(max(1, logo.width() // 32)))  # grande + 32 px (barre de titre)
        self.geometry('1080x720')
        self.minsize(900, 600)
        self.proc = None
        self.events = queue.Queue()
        self.current = None
        self._tools_view = []
        self.screen_lines = 0
        self.protocol('WM_DELETE_WINDOW', self.on_close)
        self.db = store.Store()
        self.inv_id = None
        security.setup_log(LOG_FILE, lambda: security.config_secrets(CONFIG_FILE))
        log.info('Démarrage de Noctule')
        theme.apply(self, settings.get('ui', 'text_size'))
        self.L, self.log, self.active = sys.modules[__name__], log, None
        self.pages, self.page_name, self.nav_btns, self.nav_bars = {}, None, {}, {}

        side = ttk.Frame(self, style='Side.TFrame', width=200)
        side.pack(side='left', fill='y')
        side.pack_propagate(False)
        tk.Label(side, text=tr('NOCTULE'), bg=theme.C['side'], fg=theme.C['accent'],
                 font=self.fonts['title']).pack(anchor='w', padx=16, pady=(16, 12))
        for name, label in NAV:
            if name is None:
                tk.Label(side, text=label.upper(), bg=theme.C['side'], fg=theme.C['muted'],
                         font=self.fonts['small']).pack(anchor='w', padx=16, pady=(12, 2))
                continue
            row = tk.Frame(side, bg=theme.C['side'])
            row.pack(fill='x')
            self.nav_bars[name] = tk.Frame(row, width=3, bg=theme.C['side'])  # barre d'accent de l'élément actif
            self.nav_bars[name].pack(side='left', fill='y')
            btn = ttk.Button(row, text=label, style='Side.TButton', command=lambda n=name: self.show(n))
            btn.pack(side='left', fill='x', expand=True)
            self.nav_btns[name] = btn
        body = ttk.Frame(self)
        body.pack(side='left', fill='both', expand=True)
        self.active_var = tk.StringVar()
        top = ttk.Frame(body)
        top.pack(fill='x', padx=16, pady=(8, 0))
        ttk.Button(top, text=tr('Notifications'), command=self.show_notifications).pack(side='right')
        self.close_inv_btn = ttk.Button(top, text=tr('Fermer'), command=self.close_investigation)
        self.close_inv_btn.pack(side='right', padx=(4, 0))
        ttk.Label(top, textvariable=self.active_var, style='Muted.TLabel').pack(side='right', padx=(12, 0))
        self.content = ttk.Frame(body)
        self.content.pack(fill='both', expand=True)
        search = ttk.Frame(self.content)
        self.pages['search'] = search

        # recherche rapide : une seule barre, le type est détecté et les outils adaptés sont proposés
        quick = ttk.Frame(search, padding=(8, 8, 8, 0))
        quick.pack(side='top', fill='x')
        self.quick_var = tk.StringVar()
        qe = ttk.Entry(quick, textvariable=self.quick_var)
        qe.pack(side='left', fill='x', expand=True)
        qe.bind('<Return>', lambda e: self.quick_search(launch=True))
        theme.hint(qe, tr('Recherche rapide : e-mail, pseudo, téléphone, domaine, IP, URL ou nom complet'))
        ttk.Button(quick, text=tr('Chercher'), style='Accent.TButton', command=self.quick_search).pack(side='left', padx=(8, 0))
        ttk.Button(quick, text=tr('Enrichir'), command=self.quick_enrich).pack(side='left', padx=(8, 0))
        self.quick_lbl = ttk.Label(quick, text='', style='Muted.TLabel')
        self.quick_lbl.pack(side='left', padx=8)
        # outils proposés pendant la frappe, sous la barre
        self.suggest = ttk.Frame(search, padding=(8, 0, 8, 0))
        self._quick_bar = quick  # le cadre des cartes se place juste dessous quand il est affiché
        self._suggest_job = None
        self.quick_var.trace_add('write', lambda *_: self._suggest_later())

        left = ttk.Frame(search, padding=8)
        left.pack(side='left', fill='y')
        ttk.Label(left, text=tr('Usage')).pack(anchor='w')
        self.cat_list = tk.Listbox(left, exportselection=False, width=16)
        for c in CATEGORIES:
            self.cat_list.insert('end', tr(c))
        self.cat_list.pack(fill='y', expand=True)
        self.cat_list.bind('<<ListboxSelect>>', lambda e: self.refresh_tools())

        mid = ttk.Frame(search, padding=8)
        mid.pack(side='left', fill='y')
        ttk.Label(mid, text=tr('Outil')).pack(anchor='w')
        self.tool_list = tk.Listbox(mid, exportselection=False, width=22)
        self.tool_list.pack(fill='y', expand=True)
        self.tool_list.bind('<<ListboxSelect>>', lambda e: self.show_tool())

        right = ttk.Frame(search, padding=12)
        right.pack(side='left', fill='both', expand=True)
        self.title_var = tk.StringVar(value=tr('Choisissez un usage puis un outil'))
        ttk.Label(right, textvariable=self.title_var, style='Title.TLabel').pack(anchor='w')
        self.desc_var = tk.StringVar()
        ttk.Label(right, textvariable=self.desc_var, wraplength=640, justify='left').pack(anchor='w', pady=(2, 8))

        # jusqu'à 3 champs de saisie, affichés selon l'outil.
        # Les lignes sont enfants du cadre : créées avant lui, elles seraient dessinées dessous (invisibles).
        self.fields_anchor = ttk.Frame(right)
        self.fields_anchor.pack(anchor='w', fill='x')
        self.fields = []
        for _ in range(3):
            row = ttk.Frame(self.fields_anchor)
            label = tk.StringVar()
            value = tk.StringVar()
            value.trace_add('write', lambda *a: self.update_preview())
            ttk.Label(row, textvariable=label, width=14).pack(side='left')
            entry = ttk.Entry(row, textvariable=value, width=44)
            entry.pack(side='left')
            entry.bind('<Return>', lambda e: self.run())
            self.fields.append((row, label, value, entry))

        self.example_var = tk.StringVar()
        ttk.Label(right, textvariable=self.example_var, style='Link.TLabel',
                  wraplength=640, justify='left').pack(anchor='w', pady=(4, 0))
        self.cmd_var = tk.StringVar()
        ttk.Label(right, textvariable=self.cmd_var, font=self.fonts['mono'], style='Muted.TLabel',
                  wraplength=640, justify='left').pack(anchor='w', pady=(8, 0))

        btns = ttk.Frame(right)
        btns.pack(anchor='w', pady=8)
        self.run_btn = ttk.Button(btns, text=tr('Lancer'), command=self.run, style='Accent.TButton')
        self.run_btn.pack(side='left', padx=(0, 8))
        self.stop_btn = ttk.Button(btns, text=tr('Arrêter'), command=self.stop, state='disabled')
        self.stop_btn.pack(side='left', padx=8)
        ttk.Button(btns, text=tr('Dossier Reports'), command=self.open_reports).pack(side='left', padx=8)
        self.install_btn = ttk.Button(btns, text=tr('Installer les dépendances'), command=self.install)
        self.install_btn.pack(side='left', padx=8)

        out = ttk.Frame(right)
        out.pack(fill='both', expand=True)
        self.output = tk.Text(out, height=12, wrap='none', font=self.fonts['mono'], state='disabled')
        scroll = ttk.Scrollbar(out, command=self.output.yview)
        self.output.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.output.pack(side='left', fill='both', expand=True)

        self.links_var = tk.StringVar(value=tr('Comptes / profils trouvés - double-clic pour ouvrir'))
        lrow = ttk.Frame(right)
        lrow.pack(fill='x', pady=(8, 0))
        ttk.Label(lrow, textvariable=self.links_var).pack(side='left')
        ttk.Button(lrow, text=tr('Voir dans le graphe'), command=self.links_to_graph).pack(side='right')
        self.links = tk.Listbox(right, height=6, fg=theme.C['link'])
        self.links.pack(fill='x')
        self.links.bind('<Double-Button-1>', self.open_link)

        srow = ttk.Frame(right)
        srow.pack(anchor='w', fill='x', pady=(4, 0))
        self.status = tk.StringVar()
        ttk.Label(srow, textvariable=self.status, style='Muted.TLabel').pack(side='left')
        self.report_path, self.current_all = None, False
        self.report_btn = ttk.Button(srow, text=tr('Ouvrir la synthèse'), command=lambda: open_path(self.report_path))

        os.makedirs(REPORT_DIR, exist_ok=True)
        self.cat_list.selection_set(0)
        self.refresh_tools()
        self.set_active(None)
        self.notes = collections.deque(maxlen=50)  # historique des notifications
        self.banner, self._banner_id = None, None
        self.show('dashboard')
        self.after(100, self.poll)
        if onboarding and not settings.get('ui', 'onboarded'):
            self.after(400, self.show_guide)
        self.after(2500, self.update_startup)

    # --- navigation et services communs aux pages (voir docs/ui-contract.md)
    def show(self, name):
        if name.startswith('cat:'):
            return self.search_category(name[4:])
        page = self.pages.get(name)
        if page is None:
            module, cls = PAGES[name]
            page = self.pages[name] = getattr(importlib.import_module(module), cls)(self.content, self)
        if self.page_name and self.page_name != name:
            self.pages[self.page_name].pack_forget()
        page.pack(fill='both', expand=True, padx=8, pady=4)
        self.page_name = name
        for n, btn in self.nav_btns.items():
            self._nav_mark(n, n == name)
        if hasattr(page, 'refresh'):
            page.refresh()

    def _nav_mark(self, n, on):
        self.nav_btns[n].configure(style='SideOn.TButton' if on else 'Side.TButton')
        self.nav_bars[n].configure(bg=theme.C['accent'] if on else theme.C['side'])

    def notify(self, text, level='info'):
        """Bandeau non bloquant en bas de la fenêtre (6 s) ; level : info, ok, error. Garde les 50 dernières."""
        text = dashboard.clean(text)  # peut contenir une sortie d'outil : une ligne, sans bidi, bornée
        self.notes.append((time.strftime('%H:%M:%S'), level, text))
        if self.banner is None:
            self.banner = tk.Label(self, anchor='w', padx=16, pady=8, font=self.fonts['base'], bd=0,
                                   highlightthickness=2, highlightbackground=theme.C['accent'])
        color = {'ok': theme.C['accent2'], 'error': theme.C['danger']}.get(level, theme.C['field'])
        # liseré d'accent (highlight, 4 côtés : Tk n'a pas de bordure par côté) ; texte sombre sur le rouge clair (contraste)
        fg = {'ok': theme.C['on_accent'], 'error': theme.C['bg']}.get(level, theme.C['fg'])
        self.banner.configure(text=text, bg=color, fg=fg)
        self.banner.place(relx=0, rely=1, relwidth=1, anchor='sw')
        self.banner.lift()
        if self._banner_id:
            self.after_cancel(self._banner_id)
        self._banner_id = self.after(6000, self.banner.place_forget)

    def show_notifications(self):
        top = tk.Toplevel(self)
        top.title(tr('Notifications'))
        top.geometry('560x320')
        top.transient(self)
        frame, box = theme.scrolled(top, tk.Listbox)
        frame.pack(fill='both', expand=True, padx=12, pady=12)
        for ts, level, text in reversed(self.notes):
            box.insert('end', f'{ts}  [{level}]  {text}')
        if not self.notes:
            box.insert('end', tr('Aucune notification.'))
        return top

    def show_guide(self):
        """Guide de démarrage ; la fermeture le marque comme vu."""
        def seen():
            try:
                settings.put('ui', 'onboarded', '1')
            except (OSError, ValueError):
                log.exception('Guide : réglage non enregistré')
        return dashboard.guide(self, seen)

    def _quick_tools(self, text):
        state = plugins.load_state()
        return tools_for(text, [t for t in TOOLS if plugins.is_enabled(state, state_key(t['name']))])

    def _suggest_later(self):
        if self._suggest_job:
            self.after_cancel(self._suggest_job)
        self._suggest_job = self.after(250, self.suggest_tools)

    SUGGEST_MAX = 6

    def suggest_tools(self):
        """Cartes des outils adaptés à la saisie (au plus SUGGEST_MAX) ; un clic choisit l'outil sans le lancer."""
        self._suggest_job = None
        for w in self.suggest.winfo_children():
            w.destroy()
        text = self.quick_var.get().strip()
        found = self._quick_tools(text)[1] if text else []
        if not found:  # cadre vide masqué : Tk garderait sinon la hauteur des anciennes cartes
            self.suggest.pack_forget()
            return
        self.suggest.pack(side='top', fill='x', after=self._quick_bar)
        bg, fg, muted = theme.C['panel'], theme.C['fg'], theme.C['muted']
        for i, t in enumerate(found[:self.SUGGEST_MAX]):
            card = tk.Frame(self.suggest, bg=bg, padx=10, pady=6, highlightthickness=1,
                            highlightbackground=theme.C['border'], cursor='hand2')
            card.grid(row=i // 3, column=i % 3, sticky='nsew', padx=(0, 8), pady=(8, 0))
            card.columnconfigure(0, weight=1)
            desc = tr(t['desc']).split('. ')[0].rstrip('.') + '.'  # première phrase : carte basse
            labels = [tk.Label(card, text=tr(t['cat']).upper(), bg=bg, fg=theme.C['accent'], font=self.fonts['small']),
                      tk.Label(card, text=tool_label(t), bg=bg, fg=fg, font=self.fonts['h2']),
                      tk.Label(card, text=desc, bg=bg, fg=muted, font=self.fonts['small'], wraplength=300,
                               justify='left', anchor='w')]
            for r, lbl in enumerate(labels):
                lbl.grid(row=r, column=0, columnspan=1 if r == 0 else 2, sticky='w')
            ttk.Button(card, text=tr('Choisir'), command=lambda k=i: self.pick_suggestion(k)
                       ).grid(row=0, column=1, sticky='e', padx=(8, 0))
            card.bind('<Configure>', lambda e, d=labels[2]: d.configure(wraplength=max(e.width - 24, 120)), add='+')
            for w in [card] + labels:  # toute la carte est cliquable ; le bouton reste pour le clavier
                w.bind('<Button-1>', lambda _e, k=i: self.pick_suggestion(k))
        for c in range(3):
            self.suggest.columnconfigure(c, weight=1, uniform='sug' if found else '')
        if len(found) > self.SUGGEST_MAX:
            ttk.Label(self.suggest, style='Muted.TLabel',
                      text=tr('{n} autre(s) : cliquez sur Chercher pour tout voir', n=len(found) - self.SUGGEST_MAX)
                      ).grid(row=2, column=0, columnspan=3, sticky='w', pady=(6, 0))

    def pick_suggestion(self, index):
        """Remplit la liste comme « Chercher », puis sélectionne l'outil de la carte (sans le lancer)."""
        text = self.quick_var.get().strip()
        self.quick_search()
        if index < len(self._tools_view):
            self.tool_list.selection_clear(0, 'end')
            self.tool_list.selection_set(index)
            self.tool_list.see(index)
            self.show_tool()
            self.fields[0][2].set(text)

    def quick_search(self, launch=False):
        text = self.quick_var.get().strip()
        if not text:
            return
        kind, found = self._quick_tools(text)
        ids = identify.identify(text)
        if ids and not found:
            msg = tr('Reconnu : {v}. Aucun outil pour ce format (rien n\'est envoyé).', v=', '.join(ids))
        elif found and ids:
            msg = tr('Reconnu : {v} ; {n} outil(s)', v=', '.join(ids), n=len(found))
        elif found:
            msg = tr('Type détecté : {v} ; {n} outil(s)', v=enrich.kind_label(kind), n=len(found))
        elif KIND_INPUTS.get(kind):
            msg = tr('Type détecté : {v} ; aucun outil activé', v=enrich.kind_label(kind))
        else:
            msg = tr('Type non reconnu : essayez un e-mail, un pseudo, un téléphone, un domaine ou une IP')
        self.quick_lbl.configure(text=msg)
        self.cat_list.selection_clear(0, 'end')
        self._tools_view = found
        self.tool_list.delete(0, 'end')
        self.current = None
        for t in found:
            self.tool_list.insert('end', tool_label(t))
        if not found:
            return
        # Entrée : la série « Tous les outils » du type, sinon l'outil s'il est seul et passif
        series = [i for i, t in enumerate(found) if t.get('all')]
        pick = series[0] if series else 0
        self.tool_list.selection_set(pick)
        self.show_tool()
        self.fields[0][2].set(text)
        if launch and (series or (len(found) == 1 and found[0]['input'] != 'host')):  # Nmap : scan actif, jamais seul
            self.run()

    def quick_enrich(self):
        text = self.quick_var.get().strip()
        if text:
            self.show('enrich')
            page = self.pages['enrich']
            page.var.set(text)
            page.analyse()

    def search_category(self, cat):
        self.cat_list.selection_clear(0, 'end')
        self.cat_list.selection_set(CATEGORIES.index(cat))
        self.refresh_tools()
        self.show('search')
        btn = self.nav_btns.get('cat:' + cat)  # toutes les catégories n'ont pas un bouton dans le menu
        if btn:
            self._nav_mark('cat:' + cat, True)

    def set_active(self, inv_id):
        inv = self.db.get(inv_id) if inv_id else None
        self.active = inv['id'] if inv else None
        self.active_var.set(tr('Investigation active : {v} ({v2})', v=inv['name'], v2=inv['target']) if inv
                            else tr('Aucune investigation active'))
        self.close_inv_btn.state(['!disabled'] if inv else ['disabled'])
        page = self.pages.get(self.page_name)
        if page is not None and hasattr(page, 'refresh'):
            page.refresh()

    # --- mises à jour (updater.py) : vérifier = un GET sur GitHub, installer = sur clic confirmé
    def update_startup(self):
        """Au premier lancement après le guide : notifie (sans question) que la vérification est désactivée et l'enregistre ; ensuite ne vérifie que si l'utilisateur l'a activée."""
        choice = settings.get('update', 'check')
        if not choice and settings.get('ui', 'onboarded'):
            choice = '0'  # vérification désactivée tant que l'utilisateur ne l'a pas activée lui-même
            self.notify(tr("Mises à jour : la vérification automatique est désactivée. "
                           "Activez-la dans Paramètres > Mises à jour (lit seulement la dernière version sur GitHub)."))
            try:
                settings.put('update', 'check', choice)
            except (OSError, ValueError):
                log.exception('Mises à jour : réglage non enregistré')
        if choice == '1':
            self.check_update(quiet=True)

    def check_update(self, quiet=False):
        """quiet : au démarrage, rien n'est affiché si à jour ou si GitHub est injoignable."""
        def work():
            try:
                info = updater.latest()
                newer = updater.is_newer(info['version'], updater.current())
            except (ValueError, OSError) as exc:
                log.warning('Mises à jour : vérification impossible : %s', exc)
                if not quiet:
                    self.ui(messagebox.showerror, tr('Mises à jour'), str(exc))
                return
            if newer:
                self.ui(self._offer_update, info)
            elif not quiet:
                self.ui(messagebox.showinfo, tr('Mises à jour'), tr('Noctule est à jour (version {v}).', v=updater.current()))
        threading.Thread(target=work, daemon=True).start()

    def _offer_update(self, info):
        self.notify(tr('Noctule {v} est disponible.', v=info['version']), 'ok')
        notes = dashboard.clean(info['notes'].replace('\n', ' '))[:500]
        how = tr('Méthode : git pull.') if updater.mode() == 'git' else tr(
            "Méthode : archive officielle ; les fichiers remplacés sont sauvegardés dans Data/updates.")
        if not messagebox.askyesno(tr('Mises à jour'), tr(
                "Noctule {v} est disponible (vous avez {cur}).\n\n{notes}\n\n{how}\nVos réglages, investigations et "
                "rapports ne sont pas touchés.\n\nInstaller maintenant ?", v=info['version'], cur=updater.current(),
                notes=notes, how=how)):
            return

        def work():
            try:
                msg = updater.install(info)
            except (ValueError, OSError, zipfile.BadZipFile) as exc:
                log.warning('Mises à jour : installation impossible : %s', exc)
                self.ui(messagebox.showerror, tr('Mises à jour'), str(exc))
                return
            log.info('Mises à jour : %s', msg)
            self.ui(messagebox.showinfo, tr('Mises à jour'), msg)
        self.notify(tr('Installation de la mise à jour…'))
        threading.Thread(target=work, daemon=True).start()

    def ui(self, fn, *args):
        self.events.put(('call', (fn, args)))  # exécuté par poll(), sur le fil Tk

    def secrets(self):
        return security.config_secrets(CONFIG_FILE)

    def ensure_investigation(self, target, categories='', confirmed=False):
        """Investigation active sur la cible ; créée après confirmation du cadre légal (confirmed : déjà demandée
        dans une boîte de dialogue groupée). None si refus."""
        inv = self.open_investigation(target)
        if inv is None:
            if not confirmed and not messagebox.askyesno(tr('Cadre légal'), CONSENT.format(target)):
                return None
            inv = self.db.get(self.db.create(
                name=target, target=target, categories=categories,
                scope=f"Autorisation confirmée par l'utilisateur le {store.now()}"))
        elif inv['target'].lower() != target.lower():
            # autre identifiant (téléphone, IP…) : rattaché à la cible ; lien « possible », rien ne le prouve encore
            root = self.db.add_entity(inv['id'], 'cible', inv['target'], 'vérifié', 'saisie')
            eid = self.db.add_entity(inv['id'], enrich.ROOT_KIND.get(enrich.kind_of(target), 'autre'), target,
                                     'vérifié', 'saisie')
            if eid != root:
                self.db.link(inv['id'], root, eid, 'identifiant', 'possible', 'saisie')
        self.set_active(inv['id'])
        return inv['id']

    def open_investigation(self, target):
        """Investigation où ranger une recherche : l'active (enquête sur une personne, plusieurs identifiants),
        sinon la plus récente sur cette cible."""
        inv = self.db.get(self.active) if self.active else None
        return inv if inv and not inv['archived'] else self.db.by_target(target)

    def close_investigation(self):
        self.set_active(None)  # la prochaine recherche ouvre sa propre investigation

    def refresh_tools(self):
        sel = self.cat_list.curselection()
        cat = CATEGORIES[sel[0]] if sel else CATEGORIES[0]
        state = plugins.load_state()
        self._tools_view = [t for t in TOOLS if t['cat'] == cat and plugins.is_enabled(state, state_key(t['name']))]
        self.tool_list.delete(0, 'end')
        if not self._tools_view:
            self.current = None
        for t in self._tools_view:
            self.tool_list.insert('end', tool_label(t))
        self.tool_list.selection_set(0)
        self.show_tool()

    def raw_values(self):
        return [value.get() for _, _, value, _ in self.fields]

    def show_tool(self):
        sel = self.tool_list.curselection()
        if not sel:  # aucun outil activé : panneau vidé, rien à lancer
            self.title_var.set('')
            self.desc_var.set(tr('Aucun outil activé dans cette catégorie.'))
            self.example_var.set('')
            self.cmd_var.set('')
            for row, *_ in self.fields:
                row.pack_forget()
            for b in (self.run_btn, self.install_btn):
                b.state(['disabled'])
            return
        tool = self._tools_view[sel[0]]
        self.current = tool
        self.title_var.set(tool_label(tool))
        self.desc_var.set(tr(tool['desc']))
        kinds = tool_inputs(tool)
        for i, (row, label, value, entry) in enumerate(self.fields):
            row.pack_forget()
            if i < len(kinds):
                label.set(INPUTS[kinds[i]][0] + ' :')
                row.pack(anchor='w', pady=1)
        if kinds:
            self.example_var.set('\n'.join(tr('Exemple {v} : {v2}  -  {v3}', v=INPUTS[k][0].lower(), v2=INPUTS[k][1], v3=INPUTS[k][3])
                                           for k in kinds))
            self.run_btn.configure(text=tr('Lancer'))
            self.run_btn.state(['!disabled'] if not self.proc else ['disabled'])
            self.fields[0][3].focus_set()
        elif tool.get('console'):
            self.example_var.set(tr("Outil interactif : « Ouvrir » le lance dans une console, répondez à ses questions."))
            self.run_btn.configure(text=tr('Ouvrir'))
            self.run_btn.state(['!disabled'])
        else:
            self.example_var.set(tr("Pas de lancement automatique : « Installer » puis voir le README dans le dossier."))
            self.run_btn.configure(text=tr('Ouvrir le dossier'))
            self.run_btn.state(['!disabled'] if tool_folder(tool) else ['disabled'])
        self.install_btn.state(['!disabled'] if install_command(tool) else ['disabled'])
        self.update_preview()

    def update_preview(self):
        if self.current and tool_inputs(self.current):
            self.cmd_var.set(tr('Commande : ') + preview(self.current, self.raw_values()))
        else:
            self.cmd_var.set('')

    def write_output(self, text):
        self.screen_lines += 1
        if self.screen_lines > MAX_SCREEN_LINES:
            if self.screen_lines == MAX_SCREEN_LINES + 1:
                text = tr('... affichage limité à {MAX_SCREEN_LINES} lignes, tout est dans le rapport.', MAX_SCREEN_LINES=MAX_SCREEN_LINES)
            else:
                return
        self.output.configure(state='normal')
        self.output.insert('end', text + '\n')
        self.output.see('end')
        self.output.configure(state='disabled')

    def run(self):
        tool = self.current
        if not tool or self.proc is not None:
            return
        if not tool_inputs(tool):
            folder = tool_folder(tool)
            if tool.get('console'):
                open_console([resolve_exe(tool['console'][0], folder)] + tool['console'][1:], folder)
            elif folder:
                open_path(folder)
            return
        raws = self.raw_values()
        try:
            target = build_command(tool, raws)[2]
        except ValueError as exc:
            messagebox.showwarning(tr('Saisie'), str(exc))
            return
        if tool.get('all'):
            by_name = {t['name']: t for t in TOOLS}
            series = [by_name[n] for n in tool['all'] if n in by_name]
            if series and all(tool_missing(t) for t in series):
                messagebox.showwarning(tr('Outils absents'), tr("Aucun outil de cette série n'est installé. "
                                       "Page Outils : sélectionnez-en un, puis « Installer »."))
                return
        elif tool_missing(tool):  # avant l'enquête : rien n'est créé pour un outil qui ne peut pas tourner
            messagebox.showwarning(tr('Outil absent'), missing_text(tool['name']))
            return
        if tool.get('active') and not messagebox.askyesno(tr('Scan actif'), ACTIVE_WARN.format(target), icon='warning'):
            return
        inv_id = self.ensure_investigation(target, tool['cat'])  # cadre légal confirmé à la 1re recherche
        if inv_id is None:
            return
        self.inv_id = inv_id
        self.running_name = tool['name']
        self.db.event(inv_id, 'lancement', tool['name'], f'Cible : {target}')
        self.output.configure(state='normal')
        self.output.delete('1.0', 'end')
        self.output.configure(state='disabled')
        self.screen_lines = 0
        self.links.delete(0, 'end')
        self.links_var.set(tr('Comptes / profils trouvés - double-clic pour ouvrir'))
        self.proc = 'starting'
        self.current_all = bool(tool.get('all'))
        self.report_btn.pack_forget()
        self.run_btn.state(['disabled'])
        self.stop_btn.state(['!disabled'])
        self.status.set(tr('{v} en cours...', v=tool['name']))

        self.cancel = cancel = threading.Event()

        tail = collections.deque(maxlen=15)  # fin de la sortie (déjà masquée) pour last_error

        def record(name, rc, path, links):  # chaque outil terminé : chronologie, résultats, rapport
            try:
                secrets = security.config_secrets(CONFIG_FILE)
                plugins.record_run(state_key(name), rc, path, [security.redact(l, secrets) for l in tail])
            except Exception:
                log.exception('Plugins : état non enregistré')
            self.db_safe('event', inv_id, 'fin', name, f'Code {rc}, {len(links)} lien(s)')
            self.ui(self.notify, tr('{name} terminé', name=name) if rc == 0 else tr('{name} a échoué (code {rc}), voir Outils', name=name, rc=rc),
                    'ok' if rc == 0 else 'error')
            self.db_safe('add_results', inv_id, name, links)
            if path:
                self.db_safe('add_report', inv_id, name, path)

        def worker():
            try:
                result = execute(tool, raws,
                                 on_line=lambda l: (tail.append(l), self.events.put(('line', l))),
                                 on_start=lambda p: self.events.put(('proc', p)), cancel=cancel, on_done=record,
                                 on_step=lambda i, n, name: self.ui(self.status.set, series_text(i, n, name)))
                if tool.get('all'):
                    self.db_safe('add_report', inv_id, 'Synthèse', result[1])
                self.events.put(('done', result))
            except Exception as exc:  # rapport impossible : on l'affiche au lieu de planter
                log.exception('Erreur pendant %s', tool['name'])
                msg = security.redact(str(exc), security.config_secrets(CONFIG_FILE))
                self.db_safe('event', inv_id, 'erreur', tool['name'], msg)
                self.events.put(('error', msg))

        threading.Thread(target=worker, daemon=True).start()

    def stop(self):
        if self.proc is None:
            return
        self.cancel.set()  # le fil de l'outil l'arrête avec ses enfants ; pas d'outil suivant
        if self.inv_id:
            self.db_safe('event', self.inv_id, 'arrêt', self.running_name, 'Arrêt manuel')
        self.status.set(tr('Arrêt demandé, écriture du rapport...'))

    def db_safe(self, method, *args):
        """Écriture en base sans bloquer l'interface si la base est indisponible (verrou, disque plein)."""
        try:
            getattr(self.db, method)(*args)
        except Exception:
            log.exception('Base de données : %s', method)

    def report_callback_exception(self, *exc_info):
        log.error('Erreur interface', exc_info=exc_info)  # trace masquée dans le journal
        messagebox.showerror(tr('Erreur'), security.redact(str(exc_info[1]), security.config_secrets(CONFIG_FILE)))

    def poll(self):
        try:
            for _ in range(2000):  # par lots : l'interface reste fluide même avec une énorme sortie
                kind, value = self.events.get_nowait()
                if kind == 'line':
                    self.write_output(value)
                elif kind == 'proc':
                    self.proc = value
                elif kind == 'call':
                    try:  # une erreur de page ne doit pas arrêter la boucle poll
                        value[0](*value[1])
                    except Exception:
                        self.report_callback_exception(*sys.exc_info())
                elif kind in ('done', 'error'):
                    self.proc = None
                    self.stop_btn.state(['disabled'])
                    self.show_tool()
                    if kind == 'done':
                        rc, path, links = value
                        for url in links:
                            self.links.insert('end', url)
                        self.links_var.set(tr('Comptes / profils trouvés ({v}) - double-clic pour ouvrir', v=len(links)))
                        self.status.set(tr('Terminé. Rapport : {path}', path=path) if rc == 0 else
                                        tr('Échec (code {rc}). Rapport : {path}', rc=rc, path=path))
                        self.write_output(tr('\n=== Rapport : {path}', path=path))
                        if self.current_all:  # série : la synthèse n'est plus ouverte d'office
                            self.report_path = path
                            self.report_btn.pack(side='left', padx=(8, 0))
                            self.notify(tr('Synthèse prête') if rc == 0 else
                                        tr("Aucun outil n'a abouti : voir la synthèse"), 'ok' if rc == 0 else 'error')
                        else:
                            open_path(path)
                    else:
                        self.status.set(tr('Erreur : ') + value)
                        self.notify(tr('Erreur : ') + value[:120], 'error')
                        messagebox.showerror(tr('Erreur'), value)
        except queue.Empty:
            pass
        self.after(100, self.poll)

    def links_to_graph(self):
        """Ajoute les profils trouvés au graphe de l'investigation active et ouvre la page Graphe."""
        if not self.active:
            self.notify(tr('Aucune investigation active'))
            return
        self.show('graph')
        self.pages['graph'].add_profiles()

    def open_link(self, _event):
        sel = self.links.curselection()
        if sel:
            webbrowser.open(self.links.get(sel[0]))

    def open_reports(self):
        target = None
        if self.current and tool_inputs(self.current):
            try:
                target = build_command(self.current, self.raw_values(), need_secrets=False)[2]
            except ValueError:
                pass
        folder = rr.target_dir(target) if target else REPORT_DIR
        open_path(folder if os.path.isdir(folder) else REPORT_DIR)

    def open_consensus(self):
        """Ouvre Consensus dans une console ; l'installe d'abord s'il ne l'est pas encore."""
        if os.path.isfile(CONSENSUS_CMD):
            # dossier de travail = Reports : « consensus email x -o rapport.html » y range le rapport
            open_console([CONSENSUS_CMD], REPORT_DIR)
        else:
            open_console([os.path.join(CONSENSUS_DIR, 'Install.cmd')] if WIN
                         else ['sh', os.path.join(CONSENSUS_DIR, 'install.sh')], CONSENSUS_DIR)
            self.status.set(tr('Installation de Consensus lancée dans une console.'))

    def install(self):
        cmd = install_command(self.current) if self.current else None
        if cmd:
            args, cwd = cmd
            open_console(args, cwd)
            self.status.set(tr('Installation lancée dans une fenêtre console.'))

    def on_close(self):
        if self.proc is not None:
            self.cancel.set()  # pas d'outil suivant ni de lancement après Tor
            if self.proc != 'starting':
                security.kill_tree(self.proc, grace=1)  # tout de suite : les fils s'arrêtent avec l'app
        stop_tor()
        self.destroy()


if __name__ == '__main__':
    if sys.platform == 'win32':  # sans identifiant propre, Windows groupe la fenêtre sous l'icône de Python
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('amex32.Noctule')
    App(onboarding=True).mainloop()
