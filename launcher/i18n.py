"""Interface bilingue : les textes source sont en français, `tr()` renvoie la traduction anglaise
(table `EN` de lang_en.py) quand la langue est « en ». Texte inconnu : le français est gardé (jamais d'erreur)."""
import os

_lang = None


def language():
    """Langue courante : variable NOCTULE_LANG, sinon [ui] lang de config.ini, sinon « fr »."""
    global _lang
    if _lang is None:
        code = os.environ.get('NOCTULE_LANG', '')
        if not code:
            try:
                import settings
                code = settings.get('ui', 'lang')
            except Exception:
                code = ''
        _lang = code.strip().lower() if code.strip().lower() in ('fr', 'en') else 'fr'
    return _lang


def set_language(code):
    global _lang
    _lang = code if code in ('fr', 'en') else 'fr'


def tr(_text, **kw):  # _text : un champ de format peut s'appeler « text »
    if language() == 'en':
        from lang_en import EN
        _text = EN.get(_text) or _text
    return _text.format(**kw) if kw else _text
