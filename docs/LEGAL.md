# Cadre légal et usage responsable

> Ce document n'est pas un avis juridique. Il résume les règles à connaître avant d'utiliser Noctule.

## Ce que fait Noctule, et ce qu'il ne fait pas

- Noctule est un **lanceur** : il exécute des outils OSINT publics et interroge des services tiers depuis **votre** ordinateur.
- L'auteur ne reçoit **aucune donnée** : pas de serveur, pas de télémétrie, pas de clé API partagée. Vos clés sont les vôtres.
- Aucun module n'exploite de faille ni ne force un accès.

## Usages légitimes

- Vérifier sa propre exposition (comptes, fuites, domaines).
- Test d'intrusion ou audit **avec autorisation écrite** (périmètre et dates).
- Recherche en sécurité, veille sur ses propres actifs.
- Journalisme ou enquête avec une base légale.

## Interdits

Harcèlement, traque (stalking), doxxing, usurpation d'identité, chantage, accès non autorisé à un compte, revente de données, collecte massive de données personnelles, ciblage de mineurs.

## Rappels légaux (France / UE)

- **RGPD** : quand vous cherchez une autre personne que vous-même, vous êtes en général **responsable du traitement** de ces données : finalité légitime, minimisation, durée de conservation limitée. L'exception « usage domestique » est étroite.
- **Code pénal** : atteinte à la vie privée et collecte déloyale (226-1, 226-18), harcèlement (222-33-2-2), usurpation d'identité (226-4-1), accès frauduleux à un système (323-1).
- **Scans actifs** (Nmap, qui demande confirmation avant chaque scan) : uniquement sur des systèmes qui vous appartiennent ou avec une autorisation écrite.
- **Dark web** : si vous tombez sur un contenu illicite, ne le téléchargez pas, ne le conservez pas. Signalez-le sur <https://www.internet-signalement.gouv.fr>.

## Services et outils tiers : conditions à respecter

Chaque outil et service garde sa propre licence et ses propres conditions d'utilisation. Certains modules **contreviennent** aux conditions de la plateforme visée : vous les utilisez à vos risques.

| Service / outil | Point d'attention |
|---|---|
| Instagram (Toutatis, yesitsme, instagrapi) | **Désactivés par défaut.** La collecte automatisée est interdite par Meta sans autorisation, et Instagram refuse ces outils depuis novembre 2026. Risque de blocage du compte utilisé. |
| YouTube (sous-titres, commentaires) | Lecture des pages publiques sans l'API officielle : contraire aux conditions de YouTube pour un usage automatisé. Usage ponctuel ; risque de blocage temporaire de votre IP. |
| X / Twitter (twint) | Le scraping est interdit par les CGU de X depuis 2023. L'outil est probablement cassé. |
| Have I Been Pwned | Clé API personnelle. Attribution obligatoire avec un lien vers <https://haveibeenpwned.com> (CC BY 4.0). |
| Shodan / Shodan InternetDB | Clé personnelle. InternetDB est gratuit pour un usage **non commercial**. |
| EmailRep | Clé personnelle gratuite. [Conditions de Sublime Security](https://sublimesecurity.com/terms). |
| ipinfo | Attribution : « IP data by [ipinfo.io](https://ipinfo.io) ». |
| OpenStreetMap Nominatim | Au plus 1 requête par seconde, User-Agent identifiant, attribution « © les contributeurs d'[OpenStreetMap](https://www.openstreetmap.org/copyright) ». |
| URLScan | Noctule fait seulement des **recherches**, sans soumettre de scan public. |
| LeakCheck, Hudson Rock, h8mail | Seuls le nom des fuites et l'existence d'une fuite sont affichés. Ne republiez jamais de données de fuite. Conditions : [LeakCheck](https://leakcheck.io/tos), [Hudson Rock](https://www.hudsonrock.com/tos). |
| crt.sh, RDAP, Wayback, BlockCypher, PeeringDB, Onionoo, dnstwister, Common Crawl, ipwho.is | Usage modéré, respect des limites de débit. |
| RansomLook, TweetFeed, AIL onion-lookup | Signalements publics, **non vérifiés** : un domaine cité n'est pas une preuve. À confirmer avant toute conclusion. |
| Recherche d'entreprises (registre français) | Données publiques. Noctule n'affiche que le nom et le rôle des dirigeants, jamais leur date de naissance. |

## Attributions

Elles s'affichent aussi en bas de la page Enrichissement. Licences des outils : [THIRD_PARTY.md](../THIRD_PARTY.md).

Données : [Have I Been Pwned](https://haveibeenpwned.com) · [Shodan](https://www.shodan.io) · [ipinfo.io](https://ipinfo.io) · © les contributeurs d'[OpenStreetMap](https://www.openstreetmap.org/copyright) · [crt.sh](https://crt.sh) · [Internet Archive](https://web.archive.org) · [URLScan](https://urlscan.io) · [AlienVault OTX](https://otx.alienvault.com).

## Responsabilité

Noctule est fourni « tel quel », sans garantie (licence MIT). Vous êtes seul responsable de vos recherches et de l'usage des résultats. Pour signaler un abus ou une faille : voir [SECURITY.md](../SECURITY.md).
