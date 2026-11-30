"""i18n : repli sur le français, changement de langue, et chaque texte passé à tr() a une traduction anglaise."""
import ast
import glob
import os

import i18n
import settings
from i18n import tr
from lang_en import EN

HERE = os.path.dirname(os.path.abspath(__file__))


def literals():
    """Tous les littéraux passés à tr() dans launcher/*.py (hors tests)."""
    found = {}
    for path in sorted(glob.glob(os.path.join(HERE, '*.py'))):
        name = os.path.basename(path)
        if name.startswith('test_') or name == 'lang_en.py':
            continue
        for node in ast.walk(ast.parse(open(path, encoding='utf-8').read())):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'tr'
                    and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                found.setdefault(node.args[0].value, f'{name}:{node.lineno}')
    return found


def displayed_data():
    """Textes affichés sans passer par un littéral tr() : descriptions d'outils, catégories, libellés de réglages."""
    import intel
    import osint_launcher as L
    out = {t['desc'] for t in L.TOOLS if t.get('desc') and not t.get('plugin')}
    out |= set(L.CATEGORIES) | {f[2] for f in settings.FIELDS} | set(intel.ToolsPage.STATES)
    import model_catalog
    out |= set(model_catalog.TIER_TEXT.values()) | {m['use'] for m in model_catalog.CATALOG}
    out |= {'Fermer', 'Annuler', 'Envoyer', 'Approuver', 'Toutes'}
    return out


def main():
    # 1. repli et changement de langue
    i18n.set_language('fr')
    assert tr('Lancer') == 'Lancer' and tr('{n} outil(s)', n=3) == '3 outil(s)'
    i18n.set_language('en')
    assert i18n.language() == 'en'
    assert tr('Lancer') == 'Run' and tr('Texte inconnu {n}', n=2) == 'Texte inconnu 2'  # inconnu : français
    assert tr('Aucun texte') == 'Aucun texte' and tr('') == ''
    i18n.set_language('xx')
    assert i18n.language() == 'fr'  # code invalide : français
    i18n.set_language('fr')
    assert all(isinstance(k, str) and isinstance(v, str) and v for k, v in EN.items())

    # 2. chaque littéral de tr() a une traduction non vide
    lits = literals()
    assert len(lits) > 100, len(lits)
    missing = [f'{where}: {k[:70]!r}' for k, where in lits.items() if not EN.get(k)]
    assert not missing, f'{len(missing)} texte(s) sans traduction anglaise :\n' + '\n'.join(missing[:40])
    gone = [t[:70] for t in displayed_data() if not EN.get(t)]
    assert not gone, f'{len(gone)} texte(s) affichés sans traduction anglaise :\n' + '\n'.join(gone[:40])

    # 3. les marques de format ({nom}) sont les mêmes des deux côtés
    import string
    names = lambda t: sorted(f for _, f, _, _ in string.Formatter().parse(t) if f)  # noqa: E731
    bad = [k[:60] for k in EN if names(k) != names(EN[k])]
    assert not bad, f'champs de format différents : {bad[:10]}'

    # 4. entrées sans usage (avertissement seulement)
    stale = [k for k in EN if k not in lits and k not in displayed_data()]
    if stale:
        print(f'WARN {len(stale)} entrée(s) EN sans usage (ex. {stale[0][:50]!r})')
    print(f'i18n OK : {len(lits)} textes, {len(EN)} traductions')


if __name__ == '__main__':
    main()
