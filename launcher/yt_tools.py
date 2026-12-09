"""Sous-titres et commentaires d'une vidéo YouTube, en texte lisible (lancé par Noctule comme un outil).
Usage : python yt_tools.py transcript|comments <lien YouTube>
Bibliothèques : youtube-transcript-api, youtube-comment-downloader (installées par Noctule dans Tools/)."""
import itertools
import re
import sys

RE_YT = re.compile(r'(?:youtube\.com/(?:watch\?(?:[^#]*&)?v=|shorts/|embed/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})(?![\w-])')
MAX_COMMENTS = 500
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


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] not in ('transcript', 'comments'):
        raise SystemExit(__doc__)
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    {'transcript': transcript, 'comments': comments}[sys.argv[1]](sys.argv[2])
