# Sécurité / Security

## Signaler une faille

Ne publiez pas de faille dans une issue publique. Utilisez le signalement privé de GitHub :
onglet **Security** du dépôt, puis **Report a vulnerability**
(<https://github.com/amex-32/noctule/security/advisories/new>).

Indiquez : la version (`VERSION`), le système, les étapes pour reproduire, et l'impact.
N'envoyez jamais de vraies données d'enquête, de clés API ni de `config.ini`.

## Report a vulnerability

Do not open a public issue for a vulnerability. Use GitHub private reporting:
the repository's **Security** tab, then **Report a vulnerability**
(<https://github.com/amex-32/noctule/security/advisories/new>).

Include the version (`VERSION`), your system, steps to reproduce and the impact.
Never send real investigation data, API keys or `config.ini`.

## Versions suivies / Supported versions

Seule la dernière version publiée reçoit des correctifs. / Only the latest release gets fixes.

## Périmètre / Scope

Noctule tourne en local et n'a pas de serveur. Sont dans le périmètre : le lanceur (`launcher/`), les scripts
d'installation et les plugins fournis. Les outils tiers (`Tools/`) relèvent de leurs propres auteurs.

Noctule runs locally and has no server. In scope: the launcher (`launcher/`), install scripts and bundled
plugins. Third-party tools (`Tools/`) belong to their own authors.
