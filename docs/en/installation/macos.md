# Install Noctule on macOS

Status: **Partially verified**. The author ran Noctule on a Mac during phases 1 to 9 ("it works": interface and tool launching). Phases 10 to 18 (local AI, advanced graph, reports, dashboard) have not been checked by hand on macOS; the code is tested on macOS by continuous integration (`.github/workflows/tests.yml`, Python 3.12), whose first run is being confirmed. Ollama installation by Noctule on macOS is **not tested**.

## macOS versions

- Noctule itself: no minimum version verified; it needs Python 3 with Tkinter (tested with 3.12).
- Ollama (local AI, optional): official application, macOS 14 or later according to Noctule's installation function. See <https://ollama.com/download> for current requirements.

## Apple Silicon and Intel

`install.sh` detects the architecture (`arm64` or `x86_64`) to download the right PhoneInfoga and xurlfind3r binaries. Homebrew installs into `/opt/homebrew` (Apple Silicon) or `/usr/local` (Intel): follow the instructions Homebrew prints at the end of its installation so that `brew` is in the `PATH`. For local AI, the Mac's memory is shared with the GPU ("unified memory"): Noctule takes this into account when recommending a model. Neither architecture has been verified separately by the author.

## Requirements

| Item | Required | Detail |
|---|---|---|
| Homebrew | recommended | <https://brew.sh>; used to install the packages below |
| `git`, `python` (3.12), `python-tk` | yes | `python-tk` provides Tkinter for Homebrew's Python |
| `curl` | yes | present by default on macOS |
| `nmap`, `tor` | optional | Nmap and dark web tools; Tor Browser is also recognized |

## Install Python and the dependencies

```sh
brew install git python python-tk nmap tor
```

Check:

```sh
python3 --version
python3 -c "import tkinter; print('Tkinter ok')"
```

Noctule's only Python dependency (`reportlab`, PDF reports) is installed by `install.sh`.

## Install Noctule

```sh
git clone -b mac https://github.com/amex-32/noctule noctule
cp noctule/launcher/config.example.ini noctule/launcher/config.ini    # optional: API keys, AI assistant
```

Without Git: on the GitHub page, `mac` branch, **Code** > **Download ZIP**, then extract. There is no published release yet.

### Use `install.sh` (tool installation)

Two equivalent ways:

- **Double-click** `Installer.command` (opens Terminal, runs `./install.sh`, waits for Enter at the end);
- or in a terminal: `cd noctule && ./install.sh` (`--only sherlock,holehe` option for some tools).

It installs the tools into `Tools/`, their Python dependencies, the binaries suited to your Mac, and offers a **Noctule.app** shortcut on the Desktop. It skips what is already installed.

## macOS permissions

- **Gatekeeper**: a downloaded file (`Installer.command`, `Noctule.command`) may be blocked ("unidentified developer"). The normal method, without disabling anything: right-click the file > **Open** > confirm. First check that the file really comes from <https://github.com/amex-32/noctule>. Do not disable Gatekeeper.
- **Execute permission**: after a ZIP, if the file does not run: `chmod +x Installer.command install.sh launcher/Noctule.command launcher/noctule.sh`.
- **Folder access**: macOS may ask whether Terminal or Noctule can access the Desktop, Documents or external volumes (Noctule folder, AI models folder). Accept for the folder concerned.
- **`Noctule.app` shortcut**: created by `install.sh` (locally signed AppleScript applet). Launching it writes a log to `launcher/noctule.log`. First launch: right-click > Open if macOS requires it.

These behaviors depend on the macOS version and have not all been reviewed by the author.

## First start

- Double-click `launcher/Noctule.command` (runs `osint_launcher.py` with the `.venv` Python if it exists, otherwise `python3`), or
- the `Noctule.app` shortcut, or
- `python3 launcher/osint_launcher.py` in a terminal (`.venv/bin/python3` if `.venv` exists).

Homebrew's Python refuses `pip install` outside a virtual environment (PEP 668): `install.sh` then creates `.venv` at the project root and installs the dependencies there. `Noctule.command` and `Noctule.app` use it.

A 3-step guide appears on first launch. The interface language is chosen in **Settings**. Then: [quick start](../QUICKSTART.md).

## OSINT tools

**Tools** page: status, version, dependencies. List: [README](../README.md#bundled-tools). Tor: Homebrew's `tor` package (or Tor Browser in `/Applications`).

## Ollama (optional) and choosing a model

Local AI is off by default. **Local AI** page > **Install Ollama**: Noctule downloads the official application, checks the Apple signature and installs it in `~/Applications` (not tested: otherwise, install from <https://ollama.com/download>).

Choosing the model (Mac RAM, shared with the GPU):

| Mac RAM | Recommended level | Example |
|---|---|---|
| 8 GB | LITE | `llama3.2:3b` |
| 16 GB | STANDARD | `qwen3:8b` (recommended by Noctule when it fits) |
| 32 GB | ADVANCED possible | `qwen3:14b` |
| 48 GB and more | ADVANCED | `mistral-small3.2:24b`, `gemma3:27b` |

This table is indicative (calculation: about 60% of RAM usable on unified memory, compared with the catalog's "estimated RAM") (see [Local AI](local-ai.md#choose-a-model)): Noctule shows the recommended model based on the detected hardware.

## Troubleshooting

| Problem | What to try |
|---|---|
| `No module named '_tkinter'` | `brew install python-tk` |
| The file is blocked by macOS | right-click > Open (see above) |
| `permission denied` | `chmod +x` (see above) |
| `brew: command not found` | follow Homebrew's end-of-installation instructions |
| `Noctule.app` shortcut does not open | read `launcher/noctule.log`; use `Noctule.command` |
| Other | [FAQ](../FAQ.md) |
