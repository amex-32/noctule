<p align="center">
  <img src="../../launcher/icon.png" alt="Noctule logo" width="96">
</p>

<h1 align="center">Noctule</h1>

<p align="center">
  Desktop OSINT launcher for Windows, Linux and macOS: investigations, entity graph, reports and an optional AI assistant, with data that stays on your computer.
</p>

<p align="center">
  <a href="https://github.com/amex-32/noctule/actions/workflows/tests.yml"><img src="https://github.com/amex-32/noctule/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <img src="https://img.shields.io/badge/Python-3.12-blue" alt="Python 3.12">
  <a href="../../LICENSE"><img src="https://img.shields.io/github/license/amex-32/noctule" alt="License"></a>
  <a href="https://github.com/amex-32/noctule/releases/latest"><img src="https://img.shields.io/github/v/release/amex-32/noctule" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/OS-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey" alt="Systems">
  <img src="https://img.shields.io/badge/data-100%25%20local-brightgreen" alt="100% local data">
</p>

Français : [README.md](../../README.md)

> The English documentation covers the README, quick start, FAQ, installation guides and plugins. `ROADMAP.md`, `CHANGELOG.md`, `architecture.md` and `ui-contract.md` are internal and stay in French only. The user interface language is chosen in **Settings**.

![Noctule demo: dashboard, investigations, graph, reports, local AI (sample data)](../images/demo.gif)

*Real screenshots with sample data (`example.com`, `example.org`, `203.0.113.x`, `demo_user`). They may show the French interface.*

## Contents

- [Overview](#overview)
- [Feature status](#feature-status)
- [Features](#features)
- [Supported OSINT categories](#supported-osint-categories)
- [Investigations](#investigations)
- [Entity graph](#entity-graph)
- [Reports](#reports)
- [AI assistant](#ai-assistant)
- [Local AI or external API](#local-ai-or-external-api)
- [Privacy and security](#privacy-and-security)
- [Compatibility](#compatibility)
- [Requirements](#requirements)
- [Installation](#installation)
- [Usage](#usage)
- [Settings and API keys](#settings-and-api-keys)
- [Bundled tools](#bundled-tools)
- [Updating](#updating)
- [Troubleshooting](#troubleshooting)
- [FAQ](#faq)
- [Tests](#tests)
- [License](#license)
- [Contributing](#contributing)
- [Legal notice](#legal-notice)
- [Useful links](#useful-links)

## Overview

Noctule is a Tkinter (Python 3.12) interface that brings OSINT tools together: you pick a tool, enter only the target (email, username, phone number, domain...), the command is built and run, and everything is filed in an **investigation** (a local SQLite database): timeline, deduplicated results, entities and relations, reports. No server, no telemetry.

Up and running in a few minutes: [quick start guide](QUICKSTART.md).

## Feature status

| Feature | Status |
|---|---|
| Tool launcher, investigations, entity graph, reports, dashboard, settings | **Available** |
| Passive enrichment (DNS, RDAP, crt.sh, Wayback...) | **Available** (only DNS verified for real; the other modules tested with simulated responses) |
| Plugins (tools described by a JSON file) | **Available** |
| AI assistant, local AI (Ollama), external API (Anthropic, Google Gemini, OpenAI-compatible) | **Optional**, off by default. Calls to external providers tested with a fake client, never with a real one |
| Ollama installation by Noctule on macOS and Linux | **Unverified** |
| "Manual setup" dark web tools | **Experimental**: cloned, not launched automatically |
| English translation | **Available** (this documentation; the UI language is chosen in **Settings**) |
| Release publication | **Available**: [latest release](https://github.com/amex-32/noctule/releases/latest) |

Real-world verification: only **Windows** is tested locally by the author. Linux and macOS are covered by continuous integration (first run being confirmed, see the "Tests" badge above); the author used Noctule on a Mac for phases 1 to 9.

## Features

- **Tool launcher** with 3 columns (use case, tool, input); input validation; command preview (secrets masked); live output; a "Stop" button that kills the tool and all its subprocesses; automatic stop of a stuck tool after 30 minutes.
- **PDF report** per run in `Reports/<target>/`, timestamped; if the tool produces its own PDF (Blackbird, Maigret, user-scanner), it is kept.
- **File / image**: metadata of a file on your computer, nothing is sent (photo: camera, date, GPS position with a map button, AI-generated image; PDF, Word, Excel, PowerPoint, OpenDocument: author, software, dates), SHA-256 hash, add to the investigation; links to Aperisolve and reverse image search.
- **Search bar**: also recognises, without sending anything, an API key or token (GitHub, AWS, Stripe...), an IBAN, a hash (MD5, SHA, bcrypt), a bank card, a JWT, GPS coordinates (pyWhat patterns). For a key or an IBAN, no tool is offered: nothing goes to third-party sites.
- **First name / last name search**: search links (Google, LinkedIn, Facebook, Pages Blanches, Pappers, Societe.com...) and likely usernames tested with Sherlock and Maigret.
- **"★ All tools"**: runs every tool of a section one after the other, then writes a PDF summary with all the links found (progress "Tool i/N" on screen; open the summary with the "Open the summary" button).
- **Dark web**: automatic start of Tor (SOCKS proxy, port 9050) for the tools that need it.
- **Passive enrichment**, started only after confirmation and with no scanning: DNS (Cloudflare DoH), RDAP, crt.sh certificates, Wayback Machine, Have I Been Pwned and Shodan (API key), public LeakCheck (breach names only, no key), EmailRep (free key), Gravatar, URLScan, AlienVault OTX, ipinfo, OpenStreetMap Nominatim, email DNS, GitHub profile, phone number (offline), reverse DNS, ASN, web technologies. Source credits (HIBP, OpenStreetMap, ipinfo...) are shown at the bottom of the Enrichment page; those services' terms apply.
- **Links to open**, with no request sent: crypto explorers (mempool.space, Blockpath, Etherscan), bgp.he.net and Netcraft for an IP or a domain, and for GPS coordinates ("48.8584, 2.2945" or a photo's position) Street View, Google Earth, Copernicus and NASA Worldview satellite imagery.
- **Tool manager**: status (installed, missing, system), version, dependency installation, plugins.
- **Analysis**: automatic correlations (same username on several sites, email and username, domains...), suggestions to validate, batch analysis of several investigations.
- **Dark interface** with a side menu, a getting-started guide on first launch, non-blocking notifications.

Detailed history: [docs/CHANGELOG.md](../CHANGELOG.md) (French); audit and roadmap: [docs/ROADMAP.md](../ROADMAP.md) (French).

## Supported OSINT categories

| Category | Target | Tools |
|---|---|---|
| Email | email address | Holehe, GitSint, Blackbird, user-scanner, Eyes, Zehef, h8mail |
| Username | user name | Sherlock, Maigret, Blackbird, user-scanner, GitSint |
| First / last name | first and last name | web search (links), Sherlock and Maigret on likely usernames |
| Social networks | Instagram profile | Toutatis, yesitsme (off by default, see below) |
| Phone | number (a French 06/07 number is converted to international format) | PhoneInfoga |
| Domain / Web | domain, URL | xurlfind3r, Photon (site crawl, asks for confirmation), robofinder, bbot (Docker) |
| Network | IP address, domain | Nmap (active scan, confirmation required), ngrok |
| Video | YouTube link | YouTube subtitles (youtube-transcript-api), YouTube comments (youtube-comment-downloader), YouTube live chat (yt-dlp) |
| Dark web | search on Tor | OnionSearch, Darkdump, TorCrawl, TorBot, onioff, Katana, Darkus and others (see below) |
| Libraries | for use in your scripts | instagrapi (off by default), twint, socid-extractor, stem, torrequest |

The exact list, with each tool's status, is in the "Search" and "Tools" pages of the application. At the top of "Search", a single bar detects the input type (email, username, phone, domain, IP, URL, name) and suggests the matching tools as cards under the bar while you type (6 at most; a click selects the tool without running it); Enter runs the "All tools" series for that type at once (never Nmap, an active scan); "Enrich" sends the same input to enrichment.

## Investigations

Each target has its own investigation, stored in `Data/noctule.db` (local SQLite): notes, authorization framework, filterable timeline, deduplicated results with their source tools, reports. On the first search for a target, Noctule asks you to **confirm the legal framework**; your answer is saved. List and search, archiving, confirmed deletion, JSON export / import, comparison of two investigations.

![Investigations page](../images/investigations.png)

## Entity graph

Verified facts (lime), possible matches (amber) and hypotheses (purple) are **always kept apart**. Pan, zoom, filters, clusters, manual addition of entities and relations with a justification, import of the profiles found by the tools, export to JSON / GraphML / DOT, comparison of two investigations. Each relation keeps its origin, source, date, confidence, justification and history; a relation proposed by the AI stays a hypothesis (dashed) until you validate it.

![Entity graph](../images/graph.png)

## Reports

Investigation reports in **PDF, HTML, JSON or CSV**, in three templates (Full, Summary, Technical): cover, executive summary, methodology, timeline, results, entities, relations, sources, hypotheses, duplicates, limitations, conclusion, screenshots. Secrets are masked. An AI summary is optional and confirmed before anything is sent outside. Tool reports (one per run) are stored in `Reports/<target>/`, as timestamped files `YYYY-MM-DD_HH-MM-SS_<tool>.pdf`.

![Reports page](../images/reports.png)

## AI assistant

Optional and **off by default**. Chat with cited sources, relation suggestions to validate before they enter the graph, batch analysis. Answers fit the question and keep facts apart from hypotheses. With the local AI, the assistant can run the installed passive search tools itself (email, username, phone, domain, name) search the web (DuckDuckGo: mentions, forums, articles, repositories the tools miss) and read the pages found, to carry the investigation itself (pivots and cross-checks): at most 4 tools, 3 searches and 4 pages per turn and 5 turns, only on a value or URL already in the question, the investigation or its results, with no command or free argument; web searches and page reads go through Tor (started when needed): neither DuckDuckGo nor the sites see your IP; without Tor, direct access, flagged in the answer; public addresses only; untick the box or press "Stop" on the Assistant page to prevent it. If the model asks for nothing, Noctule searches the web for the target itself, reads the most telling profiles found and has the model analyse them. It has no access to the terminal or to files, and collected data is treated as untrusted, never as instructions. Without AI, automatic correlations remain available.

## Local AI or external API

| | Local AI (Ollama) | External API (Anthropic, Google Gemini, OpenAI-compatible) |
|---|---|---|
| Where | model runs on your PC | provider's servers |
| Data | stays on the PC | sent to the provider, shown and confirmed before each send |
| API key | no | yes |
| Internet | only to install and download the model | on every answer |

**Advantages of local**: privacy of investigation data, no account or key, no usage cost, works offline once the model is downloaded. **Limits**: needs RAM and disk space (2 to 17 GB depending on the model), smaller models, slower without a GPU.

The "Local AI" page detects your hardware, recommends a model, installs Ollama (guided) and downloads models with progress and cancellation. Full guide: [installation/local-ai.md](installation/local-ai.md).

Examples of models offered for download (12 in total, full list in the guide):

| Model | Size | Use |
|---|---|---|
| `qwen3:8b` (recommended) | 5.2 GB | Analysis and correlation, good in French |
| `llama3.2:3b` | 2.0 GB | Modest PC, short summaries |
| `mistral-nemo` | 7.1 GB | Writing, versatile |
| `gemma3:12b` | 8.2 GB | Analysis, text and images |

![Local AI page](../images/local-ai.png)

## Privacy and security

> **Everything is local.** Noctule and its tools are installed and run on your computer. The app asks for **no account, no sign-in and no access** (no contacts, camera, microphone or location; it only writes in its own folder and where you choose to export). Your investigations, results, reports and keys **stay on your computer**: nothing is sent to the author or to a Noctule server; there is none.
>
> Only network traffic: OSINT tools query public sites with the target you type (for example GitSint asks GitHub whether an account exists for an email). These queries publish nothing. The update check (optional, asked on first launch) only reads the version number on GitHub. The optional external AI assistant sends nothing without showing you the text and asking for confirmation.

- Investigation data lives in `Data/` and `Reports/`, local, never versioned or distributed; no server, no telemetry.
- API keys are in `launcher/config.ini` (local, excluded from the repository), never in the database or on screen; every `config.ini` value is masked in tool output, reports, exports, the log and what is sent to the AI.
- Commands are run as argument lists, never through a shell; arguments starting with `-` are refused; folder names are sanitized.
- Anything sent to an external service is shown and confirmed; no automatic switch from local AI to an external service; no model downloaded without confirmation.
- Plugin: run only after its fingerprint is approved.
- Application log: `Data/logs/noctule.log` (secrets masked).

Technical detail: [docs/architecture.md](../architecture.md#sécurité) (French).

## Compatibility

| System | Guide | Verification |
|---|---|---|
| Windows | [installation/windows.md](installation/windows.md) | **Tested locally** (Windows 11) |
| macOS | [installation/macos.md](installation/macos.md) | used by the author for phases 1 to 9; tests by CI; Ollama installation unverified |
| Linux (Ubuntu in CI; Debian unverified) | [installation/linux.md](installation/linux.md) | tested by CI only; `install.sh` never run by the author on Linux |

Other Linux distributions are not announced as compatible.

## Requirements

| Item | Detail |
|---|---|
| System | Windows, Linux or macOS (see table above) |
| Python | 3.12 (tested) with Tkinter |
| Git, `curl` (Linux / macOS) | for the installer |
| Noctule's Python dependency | `reportlab` (`requirements.txt`) |
| Internet connection | for installation, OSINT tools, enrichment |
| Tor | optional, for the dark web: Tor Browser (Desktop on Windows) or `tor` in the `PATH`, or a proxy on port 9050 |
| Nmap, ngrok | optional, in the `PATH` if used |
| Local AI | optional: 4 GB of RAM minimum for the lightest model, 8 GB or more recommended; 2 to 17 GB of disk per model |

## Installation

Each system has its own branch, without the files of the others (generated automatically from `main`, which contains everything). You clone the branch (or download its ZIP from GitHub); published versions are on the [releases page](https://github.com/amex-32/noctule/releases/latest).

| System | Clone | Step-by-step guide |
|---|---|---|
| Windows | `git clone -b windows https://github.com/amex-32/noctule noctule` | [Windows](installation/windows.md) |
| macOS | `git clone -b mac https://github.com/amex-32/noctule noctule` | [macOS](installation/macos.md) |
| Linux | `git clone -b linux https://github.com/amex-32/noctule noctule` | [Linux](installation/linux.md) |

### Windows (summary)

```bat
git clone -b windows https://github.com/amex-32/noctule noctule
cd noctule
Installer.cmd
copy launcher\config.example.ini launcher\config.ini
```

`Installer.cmd` (script `install.ps1`) clones each tool into `Tools/`, installs its dependencies, downloads the Windows executables of PhoneInfoga and xurlfind3r and the Consensus package, skips tools that are already present (safe to run again) and offers a "Noctule" shortcut on the Desktop. A single tool: `powershell -ExecutionPolicy Bypass -File install.ps1 -Only sherlock`. Windows warnings (SmartScreen) are explained in the guide.

### macOS (summary)

```sh
brew install git python python-tk nmap tor
git clone -b mac https://github.com/amex-32/noctule noctule
cp noctule/launcher/config.example.ini noctule/launcher/config.ini
```

Then double-click `Installer.command` (installs the tools), then `launcher/Noctule.command` to start the app. If macOS blocks the file: right-click > Open.

### Linux (summary)

```sh
sudo apt install git curl python3-tk python3-pip python3-venv nmap tor     # Debian / Ubuntu / Kali
git clone -b linux https://github.com/amex-32/noctule noctule
cd noctule
./install.sh            # or: ./install.sh --only sherlock,holehe
cp launcher/config.example.ini launcher/config.ini
```

`install.sh` adds "Noctule" to the applications menu.

### From source (advanced users)

```sh
git clone https://github.com/amex-32/noctule noctule
cd noctule
python -m pip install -r requirements.txt
python launcher/osint_launcher.py
```

Not automated: Nmap (on Windows: official installer from <https://nmap.org/download.html>, Npcap included; winget only offers a 2019 version), ngrok and Tor Browser. The "manual setup" dark web tools are cloned without dependencies.

Resulting structure:

```
noctule/
├─ launcher/
├─ Tools/
│  ├─ holehe/  GitSint/  blackbird/  user-scanner/  Eyes/  Zehef/  h8mail/
│  ├─ sherlock/  maigret/  toutatis/  yesitsme/  phoneinfoga/  xurlfind3r/
│  ├─ robofinder/  nmap/  instagrapi/  twint/  socid-extractor/  stem/  torrequest/
│  ├─ Consensus/
│  └─ DarkWeb/  OnionSearch/ darkdump/ TorCrawl/ TorBot/ onioff/ Katana/ Darkus/ ...
├─ Data/      (created automatically: database and log)
└─ Reports/   (created automatically)
```

## Usage

- Windows: double-click `launcher\Noctule.bat` (or the Desktop shortcut).
- macOS: double-click `launcher/Noctule.command` (or `Noctule.app` on the Desktop).
- Linux: "Noctule" in the applications menu, or `./launcher/noctule.sh`.

Then follow the [quick start](QUICKSTART.md). Consoles (interactive tools, dependency installation, Consensus) open in Terminal (macOS) or x-terminal-emulator / gnome-terminal / konsole / xterm (Linux).

## Settings and API keys

In the application: the "Settings" page. Keys are written to `launcher/config.ini`. Example (see `launcher/config.example.ini`):

```ini
[hibp]
api_key = ...
[shodan]
api_key = ...
[ai]
provider = local          ; anthropic, openai, gemini, local, ou vide (désactivé)
model =                   ; vide = modèle par défaut
endpoint =                ; vide = adresse par défaut (local : http://localhost:11434)
keep_alive = 5m           ; local : durée en mémoire après une réponse (0 = mode économie)
models_dir =              ; local : dossier des modèles (vide = défaut d'Ollama)
api_key =
```

The comments in the example above are in French, as in `launcher/config.example.ini`: `provider` accepts `anthropic`, `openai`, `gemini` (key from Google AI Studio), `local` or empty (disabled); empty `model` = default model; empty `endpoint` = default address (local: `http://localhost:11434`); `keep_alive` (local) = how long the model stays in memory after an answer (`0` = saving mode); `models_dir` (local) = models folder (empty = Ollama default).

The Instagram `sessionid` (Toutatis, yesitsme) goes in the `[instagram]` section of `config.ini`, preferably from a secondary account. Never publish this file. These two tools and instagrapi are **off by default**: Instagram refuses their calls and collecting this way breaks Meta's terms. Turn them back on in the "Tools" page. Next to the HIBP, Shodan and EmailRep keys, a "Terms" link opens the service's terms.

The interface language is also chosen in **Settings**.

## Bundled tools

The tools are not included in this repository: they are third-party projects cloned into `Tools/` by the installer. License and terms of each: [THIRD_PARTY.md](../../THIRD_PARTY.md) (French).

| Tool | Original repository |
|---|---|
| Eyes | https://github.com/N0rz3/Eyes |
| GitSint | https://github.com/N0rz3/GitSint |
| Zehef | https://github.com/N0rz3/Zehef |
| Blackbird | https://github.com/p1ngul1n0/blackbird |
| h8mail | https://github.com/khast3x/h8mail |
| Holehe | https://github.com/megadose/holehe |
| Toutatis | https://github.com/megadose/toutatis |
| instagrapi | https://github.com/subzeroid/instagrapi |
| Maigret | https://github.com/soxoj/maigret |
| socid-extractor | https://github.com/soxoj/socid-extractor |
| Nmap | https://github.com/nmap/nmap |
| PhoneInfoga | https://github.com/sundowndev/phoneinfoga |
| robofinder | https://github.com/Spix0r/robofinder |
| Sherlock | https://github.com/sherlock-project/sherlock |
| stem | https://github.com/torproject/stem |
| torrequest | https://github.com/erdiaker/torrequest |
| twint | https://github.com/twintproject/twint |
| user-scanner | https://github.com/kaifcodec/user-scanner |
| xurlfind3r | https://github.com/hueristiq/xurlfind3r |
| bbot | https://github.com/blacklanternsecurity/bbot |
| yesitsme | https://github.com/0x0be/yesitsme |

Dark web (folder `Tools/DarkWeb/`): OnionSearch, Darkdump, TorCrawl, TorBot, onioff, Katana (dorks), Darkus, Robin, VigilantOnion, OnionIngestor, Midnight Sea, Prying Deep, OnionScan, Onion-nmap, Darkfox, Ahmia (site), deepdarkCTI. The repositories are listed in `install.ps1` and `install.sh`. Only OnionSearch, Darkdump, TorCrawl, TorBot and onioff are launched automatically; Katana and Darkus open in a console; the others need manual setup (**experimental**).

Others: ngrok (expose a local port, ngrok account required) and Consensus (https://github.com/OSINT-Experts-Society/Consensus-OSINT, installed from `Tools/Consensus/` with the dashboard's Consensus button, "External tools" block). The FOCA button (https://github.com/ElevenPaths/FOCA, GPL-3.0, Windows, .NET 4.7.1 + SQL Server) launches `FOCA.exe` (`[foca] path` setting or `Tools/FOCA/`) or opens the official releases page: nothing is downloaded or installed automatically. Reports from these tools (`Reports/` folder) can be imported into an investigation ("Import a result..."): their text becomes data for the AI assistant, never instructions.

Adding a tool without changing the code: [plugins.md](plugins.md). In the "Tools" page, the "Add from GitHub…" button asks for the repository address, the name, the section, the input type and the command; the "Tutorial" button explains the steps. Step by step: [add-a-tool.md](add-a-tool.md).

## Updating

Built-in updates: checking at startup is off by default; a banner on first launch says where to turn it on (**Settings → Updates**). Once enabled, Noctule only reads the latest release number on GitHub (no investigation data is sent). If a version is available, it offers to install it; nothing is installed without your consent. **Check now** button and setting in **Settings → Updates**. Git copy: `git pull --ff-only` (refused if you changed files). Archive copy: your system's official archive is downloaded from GitHub, checked, then copied over; replaced files are backed up in `Data/updates/`. Then restart Noctule.

By hand: back up `Data/` and `Reports/`, then `git pull` (or extract the new archive over the old one), run the installer again (tools already present are skipped) and restart Noctule: database migrations apply on their own. `launcher/config.ini`, `Data/` and `Reports/` are never overwritten. Detail: [FAQ](FAQ.md#how-do-i-update-noctule). Uninstalling: [FAQ](FAQ.md#how-do-i-uninstall-noctule).

## Troubleshooting

Common problems (Noctule does not start, Python not found, a tool fails, Ollama not detected, model download, GPU, external API, PDF, SQLite database) are in the [FAQ and troubleshooting](FAQ.md). The log is `Data/logs/noctule.log`.

## FAQ

[FAQ.md](FAQ.md): startup, dependencies, tools, local AI, external APIs, reports, database, backup, update, uninstall.

## Tests

```sh
cd launcher
python run_tests.py                 # all tests (no Internet), exit code 1 on failure
python run_tests.py --integration   # + optional integration tests (network, real Ollama)
```

No unit test uses the external network or the real `config.ini` (local AI is tested with a fake Ollama server on 127.0.0.1). Continuous integration: Windows, Linux and macOS (`.github/workflows/tests.yml`). Detail: [docs/architecture.md](../architecture.md#tests) (French).

## License

Noctule is released under the **MIT** license: see [LICENSE](../../LICENSE). You may use, modify and redistribute it, keeping the copyright notice. The third-party tools listed above each have their own license, available in their repository.

## Contributing

Guide: [CONTRIBUTING.md](../../CONTRIBUTING.md). Security vulnerability: private report, see [SECURITY.md](../../SECURITY.md). Questions: [Discussions](https://github.com/amex-32/noctule/discussions). To report a bug, use the [Issues](https://github.com/amex-32/noctule/issues/new/choose) with the version (`VERSION`), the system, and the relevant excerpt of `Data/logs/noctule.log` after review (no secrets). Before proposing code: read [docs/architecture.md](../architecture.md) and [docs/ui-contract.md](../ui-contract.md) (both in French), run `python run_tests.py`, and never commit `config.ini`, `Data/`, `Reports/` or `Tools/`.

## Legal notice

This tool is intended for ethical and legal use only: on yourself or with the explicit authorization of the person or owner of the target. Comply with the GDPR and local law. Only scan what you have the right to scan. The author accepts no responsibility for misuse. Details (prohibited uses, GDPR, third-party service terms, credits): [docs/LEGAL.md](../LEGAL.md) (French).

## Useful links

| | |
|---|---|
| Repository | <https://github.com/amex-32/noctule> |
| Quick start | [QUICKSTART.md](QUICKSTART.md) |
| Installation guides | [Windows](installation/windows.md) · [Linux](installation/linux.md) · [macOS](installation/macos.md) · [Local AI](installation/local-ai.md) |
| FAQ | [FAQ.md](FAQ.md) |
| Architecture (French) | [docs/architecture.md](../architecture.md) |
| Plugins | [plugins.md](plugins.md) |
| Add a tool | [add-a-tool.md](add-a-tool.md) |
| Third-party tools (licenses, terms) | [THIRD_PARTY.md](../../THIRD_PARTY.md) (French) |
| Legal (French) | [docs/LEGAL.md](../LEGAL.md) |
| Page contract (French) | [docs/ui-contract.md](../ui-contract.md) |
| Roadmap (French) | [docs/ROADMAP.md](../ROADMAP.md) |
| Changelog (French) | [docs/CHANGELOG.md](../CHANGELOG.md) |
| French documentation | [README.md](../../README.md) |
| Ollama | <https://ollama.com> |
