"""yt_tools : sous-titres et commentaires YouTube avec de faux clients (aucun réseau, bibliothèques non requises)."""
import contextlib
import io
import json
import os
from types import SimpleNamespace as NS

import osint_launcher as L
import yt_tools as Y

assert Y.video_id('https://www.youtube.com/watch?app=desktop&v=dQw4w9WgXcQ&t=1') == 'dQw4w9WgXcQ'
assert Y.video_id('https://youtu.be/dQw4w9WgXcQ?t=4') == Y.video_id('https://youtube.com/shorts/dQw4w9WgXcQ') == 'dQw4w9WgXcQ'
try:
    Y.video_id('https://example.com/x')
    raise AssertionError('lien refusé attendu')
except SystemExit as e:
    assert 'non reconnu' in str(e)
assert Y.clock(65) == '01:05' and Y.clock(3725) == '1:02:05'


class Tr(NS):
    def fetch(self):
        return [NS(text='Bonjour\nà tous', start=1.2), NS(text='suite', start=75)]


class Api:
    def __init__(self, trs):
        self.trs = trs

    def list(self, vid):
        assert vid == 'dQw4w9WgXcQ'
        return iter(self.trs)


def run(fn, *a):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        fn(*a)
    return out.getvalue()


# manuels avant automatiques, fr/en avant les autres langues
trs = [Tr(language='Deutsch', language_code='de', is_generated=False),
       Tr(language='English (auto)', language_code='en', is_generated=True),
       Tr(language='Français', language_code='fr-FR', is_generated=False)]
out = run(Y.transcript, 'https://youtu.be/dQw4w9WgXcQ', Api(trs))
assert 'Sous-titres : Français (manuels)' in out and 'de, en' in out, out
assert '[00:01] Bonjour à tous' in out and '[01:15] suite' in out, out
assert 'Aucun sous-titre' in run(Y.transcript, 'https://youtu.be/dQw4w9WgXcQ', Api([]))


class Dl:
    def get_comments_from_url(self, url, sort_by):
        assert url == 'https://www.youtube.com/watch?v=dQw4w9WgXcQ'
        yield {'author': '@jean', 'channel': 'UC1', 'time': 'il y a 2 ans', 'votes': '12', 'text': 'super\nvidéo',
               'reply': False, 'heart': True}
        yield {'author': '@anne', 'channel': 'UC2', 'time': 'il y a 1 an', 'votes': '0', 'text': 'oui', 'reply': True}
        yield {'author': '@jean', 'channel': 'UC1', 'time': 'hier', 'votes': '1', 'text': 'encore', 'reply': False}


out = run(Y.comments, 'https://www.youtube.com/watch?v=dQw4w9WgXcQ', Dl())
assert "@jean · il y a 2 ans · 12 j'aime · ♥ auteur" in out and 'super vidéo' in out, out
assert '    ↳ @anne' in out and '3 commentaire(s), 2 auteur(s)' in out, out
assert '@jean : https://www.youtube.com/channel/UC1' in out and out.count('channel/UC1') == 1

# chat d'un direct terminé : lignes live_chat.json (format yt-dlp)
def msg(ts, name, ch, *runs):
    return json.dumps({'replayChatItemAction': {'actions': [{'addChatItemAction': {'item': {
        'liveChatTextMessageRenderer': {'message': {'runs': list(runs)}, 'authorName': {'simpleText': name},
                                        'authorExternalChannelId': ch, 'timestampText': {'simpleText': ts}}}}}]}})


lines = [msg('0:01', '@jean', 'UC1', {'text': 'salut '}, {'emoji': {'shortcuts': [':wave:']}}),
         'pas du json', json.dumps({'replayChatItemAction': {'actions': [{'addChatItemAction': {'item': {
             'liveChatPaidMessageRenderer': {}}}}]}}),
         msg('1:02', '@anne', 'UC2', {'text': 'ok'}), msg('1:03', '@jean', 'UC1', {'text': 'encore'})]
out = run(Y.chat, 'https://youtu.be/dQw4w9WgXcQ', lines)
assert '[0:01] @jean : salut :wave:' in out and '[1:02] @anne : ok' in out, out
assert '3 message(s), 2 auteur(s)' in out and out.index('@jean (2) : https://www.youtube.com/channel/UC1') < out.index('@anne (1)')
assert 'Pas de chat' in run(Y.chat, 'https://youtu.be/dQw4w9WgXcQ', [])

# outils de la section Vidéo : saisie « lien YouTube », commande vers yt_tools, installables
vid = [t for t in L.TOOLS if t['cat'] == 'Vidéo' and not t.get('all')]
assert [t['name'] for t in vid] == ['Sous-titres YouTube', 'Commentaires YouTube', 'Chat de direct YouTube']
args, cwd, target, _ = L.build_command(vid[0], 'https://youtu.be/dQw4w9WgXcQ?t=4')
assert args[1:] == [L.YT_TOOLS, 'transcript', 'https://youtu.be/dQw4w9WgXcQ?t=4'] and cwd.endswith('youtube-transcript-api')
for bad in ('https://example.com/watch?v=dQw4w9WgXcQ', 'https://youtu.be/dQw4w9WgXcQ;calc', '-https://youtu.be/x'):
    try:
        L.normalize_target('video', bad)
        raise AssertionError(bad)
    except ValueError:
        pass
assert {t['folder'] for t in vid} <= L.installer_folders()
# Photon : scan actif (confirmation), résultats dans le dossier de la cible
ph = next(t for t in L.TOOLS if t['name'] == 'Photon')
args = L.build_command(ph, 'example.com')[0]
assert ph['active'] and 'https://example.com' in args and args[-1].endswith(os.path.join('example.com', 'photon'))
assert '--wayback' not in args and 'Photon' in L.installer_folders()
print('OK - YouTube (sous-titres, commentaires, section Vidéo)')

# relecture : lignes de chat de forme inattendue ignorées sans planter
odd = ['[]', '{"replayChatItemAction": []}', '{"replayChatItemAction": {"actions": [5, {"addChatItemAction": []}]}}',
       msg('2:00', '@zoe', 'UC3', {'emoji': {'shortcuts': []}}, 'x', {'text': 'ok'})]
assert '[2:00] @zoe : ok' in run(Y.chat, 'https://youtu.be/dQw4w9WgXcQ', odd)

# la bibliothèque clonée dans Tools/<dossier> (non installée par pip) est trouvée : yt_tools est lancé depuis ce dossier
import subprocess  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402
with tempfile.TemporaryDirectory() as tmp:
    with open(os.path.join(tmp, 'youtube_comment_downloader.py'), 'w') as f:
        f.write('SORT_BY_POPULAR = 0\nclass YoutubeCommentDownloader:\n'
                '    def get_comments_from_url(self, url, sort_by):\n        return iter([])\n')
    r = subprocess.run([sys.executable, L.YT_TOOLS, 'comments', 'https://youtu.be/dQw4w9WgXcQ'], cwd=tmp,
                       capture_output=True, text=True, encoding='utf-8', timeout=60)
    assert r.returncode == 0 and '0 commentaire(s)' in r.stdout, r.stderr
print('OK - yt_tools robuste (chat mal formé, bibliothèque dans le dossier)')
