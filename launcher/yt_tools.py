"""Sous-titres et commentaires d'une vidéo YouTube, en texte lisible (lancé par Noctule comme un outil).
Usage : python yt_tools.py transcript|comments|chat <lien YouTube>
Bibliothèques : youtube-transcript-api, youtube-comment-downloader, yt-dlp (installées par Noctule dans Tools/)."""
import glob
import itertools
import json
import os
import re
import sys
import tempfile

RE_YT = re.compile(r'(?:youtube\.com/(?:watch\?(?:[^#]*&)?v=|shorts/|embed/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})(?![\w-])')
MAX_COMMENTS = 500
MAX_CHAT = 5000  # messages affichés ; le décompte des auteurs porte sur tout le chat
LANGS = ('fr', 'en')  # langues préférées, sinon la première disponible


def video_id(url):
    m = RE_YT.search(url)
    if not m:
        raise SystemExit('Lien YouTube non reconnu (attendu : youtube.com/watch?v=..., youtu.be/..., /shorts/...)')
    return m.group(1)


def clock(sec):
    sec = int(sec)
    return f'{sec // 3600}:{sec // 60 % 60:02d}:{sec % 60:02d}' if sec >= 3600 else f'{sec // 60:02d}:{sec % 60:02d}'


def pick(transcripts):
    """Sous-titres manuels avant automatiques, fr/en avant les autres langues."""
    rank = lambda t: (t.language_code.split('-')[0] not in LANGS, t.is_generated,  # noqa: E731
                      LANGS.index(t.language_code.split('-')[0]) if t.language_code.split('-')[0] in LANGS else 9)
    return sorted(transcripts, key=rank)[0] if transcripts else None


def transcript(url, api=None):
    vid = video_id(url)
    if api is None:
        from youtube_transcript_api import YouTubeTranscriptApi
        api = YouTubeTranscriptApi()
    found = list(api.list(vid))
    t = pick(found)
    if t is None:
        print('Aucun sous-titre pour cette vidéo.')
        return
    print(f'Vidéo : https://www.youtube.com/watch?v={vid}')
    print(f'Sous-titres : {t.language} ({"automatiques" if t.is_generated else "manuels"})'
          f' ; autres langues : {", ".join(x.language_code for x in found if x is not t) or "aucune"}')
    print()
    for s in t.fetch():
        print(f'[{clock(s.start)}] {" ".join(s.text.split())}')


def comments(url, downloader=None):
    vid = video_id(url)
    if downloader is None:
        from youtube_comment_downloader import SORT_BY_POPULAR, YoutubeCommentDownloader
        downloader, sort = YoutubeCommentDownloader(), SORT_BY_POPULAR
    else:
        sort = 0
    print(f'Vidéo : https://www.youtube.com/watch?v={vid}')
    print(f'Commentaires les plus populaires ({MAX_COMMENTS} au plus) :')
    print()
    n, authors = 0, {}
    for c in itertools.islice(downloader.get_comments_from_url(f'https://www.youtube.com/watch?v={vid}', sort_by=sort),
                              MAX_COMMENTS):
        n += 1
        authors.setdefault(c.get('channel'), c.get('author'))
        text = ' '.join(str(c.get('text', '')).split())
        print(f"{'    ↳ ' if c.get('reply') else ''}{c.get('author')} · {c.get('time')} · {c.get('votes')} j'aime"
              f"{' · ♥ auteur' if c.get('heart') else ''}")
        print(f"{'      ' if c.get('reply') else ''}{text}")
    print()
    print(f'{n} commentaire(s), {len(authors)} auteur(s). Chaînes des auteurs :')
    for ch, name in authors.items():
        if ch:
            print(f'{name} : https://www.youtube.com/channel/{ch}')


def _chat_lines(vid):
    """Chat d'un direct terminé, via yt-dlp (fichier live_chat.json : un objet JSON par ligne)."""
    import yt_dlp
    with tempfile.TemporaryDirectory() as tmp:
        opts = {'quiet': True, 'no_warnings': True, 'noprogress': True, 'skip_download': True,
                'writesubtitles': True, 'subtitleslangs': ['live_chat'], 'outtmpl': os.path.join(tmp, '%(id)s.%(ext)s')}
        with yt_dlp.YoutubeDL(opts) as y:
            y.download([f'https://www.youtube.com/watch?v={vid}'])
        for f in glob.glob(os.path.join(tmp, '*.live_chat.json')):
            with open(f, encoding='utf-8') as fh:
                yield from fh


def _dig(obj, *keys):
    """obj[k1][k2]... ; {} dès qu'un niveau manque ou n'est pas un dict."""
    for k in keys:
        obj = obj.get(k) if isinstance(obj, dict) else None
    return obj if isinstance(obj, dict) else {}


def chat(url, lines=None):
    vid = video_id(url)
    print(f'Vidéo : https://www.youtube.com/watch?v={vid}')
    n, authors = 0, {}  # chaîne -> [nom, nombre de messages]
    for line in (lines if lines is not None else _chat_lines(vid)):
        try:
            acts = _dig(json.loads(line), 'replayChatItemAction').get('actions')
        except ValueError:
            continue
        for a in acts if isinstance(acts, list) else []:
            m = _dig(a, 'addChatItemAction', 'item', 'liveChatTextMessageRenderer')
            if not m:
                continue  # dons, adhésions, bannières, ligne mal formée : ignorés
            name = str(_dig(m, 'authorName').get('simpleText', '?'))
            runs = _dig(m, 'message').get('runs')
            text = ' '.join(''.join(str(r.get('text') or (_dig(r, 'emoji').get('shortcuts') or [''])[0])
                                    for r in (runs if isinstance(runs, list) else []) if isinstance(r, dict)).split())
            authors.setdefault(m.get('authorExternalChannelId'), [name, 0])[1] += 1
            n += 1
            if n <= MAX_CHAT:
                print(f"[{_dig(m, 'timestampText').get('simpleText', '?')}] {name} : {text}")
    if not n:
        print('Pas de chat enregistré (vidéo non diffusée en direct, direct en cours, ou chat désactivé).')
        return
    print()
    print(f'{n} message(s){f" (les {MAX_CHAT} premiers affichés)" if n > MAX_CHAT else ""}, {len(authors)} auteur(s).'
          ' Auteurs les plus actifs :')
    for ch, (name, k) in sorted(authors.items(), key=lambda x: -x[1][1])[:50]:
        if ch:
            print(f'{name} ({k}) : https://www.youtube.com/channel/{ch}')


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] not in ('transcript', 'comments', 'chat'):
        raise SystemExit(__doc__)
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.path.insert(0, os.getcwd())  # Noctule lance depuis Tools/<bibliothèque> : le clone n'est pas installé par pip
    {'transcript': transcript, 'comments': comments, 'chat': chat}[sys.argv[1]](sys.argv[2])
