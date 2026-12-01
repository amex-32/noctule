"""Catalogue des modèles conseillés pour Ollama.

Tailles relevées sur ollama.com/library (quantisation par défaut Q4_K_M), le 2026-11-30.
ram_gb : estimation (taille du fichier + contexte + marge), pas une mesure.
uncensored : modèle « sans restriction » (filtres de refus retirés) ; jamais conseillé d'office, avertissement au téléchargement.
Ajouts du 2026-12-01 relevés sur ollama.com le même jour.
"""

APACHE = 'https://www.apache.org/licenses/LICENSE-2.0'
TIERS = ('LITE', 'STANDARD', 'ADVANCED')
TIER_TEXT = {
    'LITE': 'Léger : PC modeste, réponses rapides, analyse simple.',
    'STANDARD': 'Équilibré : bon raisonnement, 16 Go de RAM conseillés.',
    'ADVANCED': 'Avancé : analyses longues, demande beaucoup de mémoire (GPU conseillé).',
}

CATALOG = [
    {'tier': 'LITE', 'tag': 'llama3.2:3b', 'publisher': 'Meta', 'params': '3,2 Md', 'download_gb': 2.0,
     'ram_gb': 4, 'ctx': '128K', 'license': 'Llama 3.2 Community License',
     'license_url': 'https://www.llama.com/llama3_2/license/',
     'use': 'Résumés courts, reformulation. Licence à conditions (lire avant usage commercial).'},
    {'tier': 'LITE', 'tag': 'qwen3:4b', 'publisher': 'Alibaba (Qwen)', 'params': '4 Md', 'download_gb': 2.5,
     'ram_gb': 5, 'ctx': '256K', 'license': 'Apache 2.0 (à confirmer pour ce tag)', 'license_url': APACHE,
     'use': 'Bon compromis léger, multilingue.'},
    {'tier': 'LITE', 'tag': 'gemma3:4b', 'publisher': 'Google', 'params': '3,9 Md', 'download_gb': 3.4,
     'ram_gb': 6, 'ctx': '128K', 'license': 'Gemma Terms of Use',
     'license_url': 'https://ai.google.dev/gemma/terms',
     'use': 'Texte et images. Licence à conditions.'},
    {'tier': 'STANDARD', 'tag': 'qwen3:8b', 'publisher': 'Alibaba (Qwen)', 'params': '8,2 Md', 'download_gb': 5.2,
     'ram_gb': 8, 'ctx': '40K', 'license': 'Apache 2.0', 'license_url': APACHE,
     'use': 'Recommandé : analyse et corrélation, bon en français.'},
    {'tier': 'STANDARD', 'tag': 'deepseek-r1:8b', 'publisher': 'DeepSeek', 'params': '8 Md', 'download_gb': 5.2,
     'ram_gb': 8, 'ctx': '128K', 'license': 'MIT', 'license_url': 'https://opensource.org/license/mit',
     'use': 'Raisonnement détaillé, plus lent.'},
    {'tier': 'STANDARD', 'tag': 'mistral-nemo', 'publisher': 'Mistral AI / NVIDIA', 'params': '12 Md', 'download_gb': 7.1,
     'ram_gb': 10, 'ctx': '128K', 'license': 'Apache 2.0 (à confirmer)', 'license_url': APACHE,
     'use': 'Conversation et rédaction, polyvalent, bon en français.'},
    {'tier': 'STANDARD', 'tag': 'dolphin3', 'publisher': 'Cognitive Computations (base Llama 3.1)', 'params': '8 Md',
     'download_gb': 4.9, 'ram_gb': 8, 'ctx': '128K', 'license': 'Llama 3.1 Community License (à confirmer)',
     'license_url': 'https://www.llama.com/llama3_1/license/', 'uncensored': True,
     'use': 'SANS RESTRICTION. Discussions ouvertes, créativité, code.'},
    {'tier': 'STANDARD', 'tag': 'dolphin-mistral', 'publisher': 'Eric Hartford (base Mistral)', 'params': '7 Md',
     'download_gb': 4.1, 'ram_gb': 7, 'ctx': '32K', 'license': 'Apache 2.0 (à confirmer)', 'license_url': APACHE,
     'uncensored': True, 'use': 'SANS RESTRICTION. Roleplay, écriture créative.'},
    {'tier': 'STANDARD', 'tag': 'huihui_ai/qwen3-abliterated:8b', 'publisher': 'huihui.ai (base Qwen3)', 'params': '8,2 Md',
     'download_gb': 5.0, 'ram_gb': 8, 'ctx': '40K', 'license': 'Apache 2.0', 'license_url': APACHE, 'uncensored': True,
     'use': 'SANS RESTRICTION. Qwen3 avec moins de refus, polyvalent. Pour tests, pas pour la production.'},
    {'tier': 'STANDARD', 'tag': 'huihui_ai/foundation-sec-abliterated:8b', 'publisher': 'huihui.ai (base Foundation-Sec)',
     'params': '8 Md', 'download_gb': 4.9, 'ram_gb': 8, 'ctx': '?', 'license': 'Apache 2.0', 'license_url': APACHE,
     'uncensored': True, 'use': 'SANS RESTRICTION. Cybersécurité : audit, apprentissage, recherche.'},
    {'tier': 'ADVANCED', 'tag': 'gemma3:12b', 'publisher': 'Google', 'params': '12 Md', 'download_gb': 8.2,
     'ram_gb': 11, 'ctx': '128K', 'license': 'Gemma Terms of Use', 'license_url': 'https://ai.google.dev/gemma/terms',
     'use': 'Analyse, rédaction, texte et images. Licence à conditions.'},
    {'tier': 'ADVANCED', 'tag': 'qwen3:14b', 'publisher': 'Alibaba (Qwen)', 'params': '14 Md', 'download_gb': 9.3,
     'ram_gb': 13, 'ctx': '40K', 'license': 'Apache 2.0 (à confirmer pour ce tag)', 'license_url': APACHE,
     'use': 'Analyses plus fines, GPU 12 Go conseillé.'},
    {'tier': 'ADVANCED', 'tag': 'mistral-small3.2:24b', 'publisher': 'Mistral AI', 'params': '24 Md',
     'download_gb': 15.0, 'ram_gb': 20, 'ctx': '128K', 'license': 'Apache 2.0', 'license_url': APACHE,
     'use': 'Très bon en français, texte et images. GPU 24 Go ou 32 Go de RAM.'},
    {'tier': 'ADVANCED', 'tag': 'gemma3:27b', 'publisher': 'Google', 'params': '27 Md', 'download_gb': 17.0,
     'ram_gb': 22, 'ctx': '128K', 'license': 'Gemma Terms of Use',
     'license_url': 'https://ai.google.dev/gemma/terms', 'use': 'Gros modèle généraliste. Licence à conditions.'},
    {'tier': 'ADVANCED', 'tag': 'qwen3:30b-a3b', 'publisher': 'Alibaba (Qwen)', 'params': '30,5 Md (3 Md actifs)',
     'download_gb': 19.0, 'ram_gb': 23, 'ctx': '40K', 'license': 'Apache 2.0', 'license_url': APACHE,
     'use': 'Expérimental (MoE) : raisonnement, rapide pour sa taille. 32 Go de RAM ou GPU 24 Go.'},
]

DEFAULT_TAG = 'qwen3:8b'


def by_tag(tag):
    return next((m for m in CATALOG if m['tag'] == tag), None)
