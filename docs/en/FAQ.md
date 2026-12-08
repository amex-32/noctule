# FAQ and troubleshooting

Contents:
[Noctule does not start](#noctule-does-not-start) ·
[Python is not found](#python-is-not-found) ·
[A dependency does not install](#a-dependency-does-not-install) ·
[An OSINT tool does not work](#an-osint-tool-does-not-work) ·
[Ollama is not detected](#ollama-is-not-detected) ·
[A model download fails](#a-model-download-fails) ·
[The model is too heavy](#the-model-is-too-heavy) ·
[The AI answers slowly](#the-ai-answers-slowly) ·
[The GPU is not detected](#the-gpu-is-not-detected) ·
[An external API does not work](#an-external-api-does-not-work) ·
[A PDF report is not generated](#a-pdf-report-is-not-generated) ·
[SQLite database error](#the-sqlite-database-shows-an-error) ·
[Back up](#how-do-i-back-up-an-investigation) ·
[Update](#how-do-i-update-noctule) ·
[Uninstall](#how-do-i-uninstall-noctule)

First of all: the application log is `Data/logs/noctule.log` (secrets masked). It helps to understand a problem and can be attached to a report after you review it.

## Noctule does not start

1. Start it from a terminal to see the error: Windows `python launcher\osint_launcher.py`, Linux / macOS `python3 launcher/osint_launcher.py`.
2. `No module named 'tkinter'`: Tkinter is missing. Linux `sudo apt install python3-tk`, macOS `brew install python-tk`, Windows: reinstall Python from python.org (Tkinter is included by default).
3. `No module named 'reportlab'`: `python -m pip install -r requirements.txt`.
4. Windows: `Noctule.bat` uses `pythonw`; an error is then invisible, so go through step 1.
5. macOS: the `Noctule.app` shortcut writes `launcher/noctule.log`.
6. Read `Data/logs/noctule.log`.

## Python is not found

A message like "python is not recognized" (Windows) or `command not found`:
- Windows: install Python 3.12 from <https://www.python.org/downloads/> and tick **Add python.exe to PATH**, then close and reopen the terminal. Check: `python --version`.
- macOS: `brew install python python-tk`, then `python3 --version`.
- Linux: `sudo apt install python3 python3-pip python3-tk`, then `python3 --version`.
- Windows: the `py --version` command may work even if `python` does not answer (Python launcher); Noctule's installer, however, looks for `python` in the `PATH`.

## A dependency does not install

- Running the installer again prints "Échecs :" (its list of failures) with the tools concerned; it skips those that are already installed.
- Network, corporate proxy or firewall: check access to `github.com` and `pypi.org`.
- Update pip: `python -m pip install --upgrade pip`.
- Recent Linux: `externally-managed-environment` error: use a virtual environment (see [Linux](installation/linux.md#system-managed-python)).
- Some third-party tools do not install on Python 3.13 (pinned versions of their dependencies): use Python 3.12, the tested version. TorBot and Katana are known for this problem.
- A single tool: **Tools** page or the "Install dependencies" button, or `install.ps1 -Only <tool>` (Windows) / `./install.sh --only <tool>` (Linux, macOS).

## An OSINT tool does not work

1. **Tools** page: the status shows installed, missing or system, and the last error.
2. Click "Install dependencies" for the tool.
3. The tools are third-party projects: a targeted site may have changed. Check the tool's repository (links in the [README](README.md#bundled-tools)) and update its folder in `Tools/` (`git pull`).
4. Dark web tools: Tor must be running (proxy `127.0.0.1:9050`); Noctule tries to start it, otherwise install Tor (see your installation guide). Some dark web tools need manual setup.
5. Nmap: must be installed and in the `PATH` (on Windows, its standard install folder is enough). A scan takes 2 to 5 minutes; open ports and progress are shown during the scan. Message "Could not import all necessary Npcap functions": Nmap is too old (Windows: winget's 7.80); install the latest version from <https://nmap.org/download.html>.
6. Toutatis and yesitsme: Instagram `sessionid` in `launcher/config.ini`, `[instagram]` section.
7. A stuck tool is stopped after 30 minutes; **Stop** kills it right away.

## Ollama is not detected

- **Local AI** page > **Install Ollama**, or install from <https://ollama.com/download>, then **Refresh**.
- Ollama installed but "service stopped": **Start service**.
- Custom address: the "Assistant: service address" field in Settings; empty = `http://localhost:11434`. The local engine must run on this PC.
- A system proxy is not used to talk to Ollama (direct calls to `localhost`).
- See [Local AI](installation/local-ai.md).

## A model download fails

- Check the Internet connection and the free space (model size + 20%).
- **Cancel** then start again: the download resumes where it stopped.
- Models folder not writable: change it (Local AI page, "Models folder").
- If Ollama was running before the folder change, quit Ollama then **Start service**.
- Try a smaller model.

## The model is too heavy

Go down one level in the catalog (STANDARD to LITE), for example `llama3.2:3b` (2 GB, 4 GB of RAM estimated). Turn on **saving mode** (`keep_alive = 0`) to free memory after each answer, or **Free memory**. Close memory-hungry applications. Delete unused models to free disk space.

## The AI answers slowly

- A smaller model answers faster.
- Without a compatible GPU everything runs on the processor: this is normal.
- The first call loads the model into memory (longer); `keep_alive` (default `5m`) keeps it loaded between two questions.
- Turning off "Attach active investigation data" in the chat reduces the text to process.

## The GPU is not detected

Noctule reads NVIDIA GPUs with `nvidia-smi` (VRAM known); on Apple Silicon Macs it reports the unified memory; for other GPUs it only lists the name (VRAM "unknown"). An undetected GPU does not prevent anything: the model runs on the processor. Things to try: install or update the NVIDIA driver (`nvidia-smi` must answer in a terminal), then reopen Noctule (detection happens the first time the page is shown). Actual GPU use is decided by Ollama, not by Noctule.

## An external API does not work

Applies to the assistant (Anthropic, Google Gemini, OpenAI-compatible) and to the Have I Been Pwned and Shodan enrichments.
- **Settings** page: provider, model, API key. The key is written to `launcher/config.ini` and is never displayed. The model can also be chosen from the "Model" menu of the **AI assistant** page (the provider's list, or a name typed by hand).
- "API key refused" (401 / 403): invalid key or no permission; "Rate limit reached" (429): rate limit or quota.
- "Service overloaded" (502 / 503 / 504, common with Gemini): Noctule retries twice, then tries two other models from the same provider; the answer says which model replied. If everything fails, the message lists the models tried and the service's reason: try again later or pick a lighter model ("flash-lite").
- "Timed out": no answer within 5 minutes (large investigation, model that thinks for a long time). Pick a faster model or ask a more focused question. Other network error: the message gives the exact cause.
- Service address: empty = the provider's default address. Redirects to another host are refused (so the key is not sent elsewhere).
- Noctule never switches to an external service on its own.
- Go back to local: provider `local` (see [Local AI](installation/local-ai.md)).

## A PDF report is not generated

- **Reports** page: if the PDF fails, generate **HTML** or **JSON** (same content) and report the problem.
- Check `reportlab`: `python -c "import reportlab; print(reportlab.Version)"`. If it is missing: `python -m pip install -r requirements.txt`.
- No active investigation: pick an investigation first.
- The target folder must be writable (`Reports/<target>/`).
- Read `Data/logs/noctule.log`.

## The SQLite database shows an error

Investigations are in `Data/noctule.db`.
1. **Close Noctule.** Copy `Data/noctule.db` (and any `noctule.db-wal` / `noctule.db-shm`) elsewhere before doing anything.
2. Test the database (read-only): `python -c "import sqlite3; print(sqlite3.connect('Data/noctule.db').execute('PRAGMA integrity_check').fetchone())"`; `('ok',)` means the database is healthy.
3. "database is locked": another Noctule instance is open; close it.
4. Corrupted database: recover your JSON exports ([backup](#how-do-i-back-up-an-investigation)); rename `Data/noctule.db` to `noctule.db.corrompu`; on the next start Noctule creates a new database; import the JSON files (Investigations page, **Import**).
5. Database migrations apply automatically at startup, each in a transaction.

## How do I back up an investigation

- One investigation: **Investigations** page > select > **Export (JSON)**. The file can be re-imported with **Import** (older exports remain readable). Secrets are masked in the export.
- Everything: copy the `Data/` (database and log) and `Reports/` (reports per target) folders, and `launcher/config.ini` (your keys, keep it private) while Noctule is closed.
- These folders are never versioned or distributed.

## How do I update Noctule

Built-in updates: on first launch, Noctule asks whether it may check for new versions at startup (it only reads the latest release number on GitHub; no investigation data is sent). If a version is available, it offers to install it; nothing is installed without your consent. **Check now** button and setting in **Settings → Updates**. Git copy: `git pull --ff-only` (refused if you changed files). Archive copy: your system's official archive is downloaded from GitHub, checked, then copied over; replaced files are backed up in `Data/updates/`. Then restart Noctule.

By hand:
1. Back up (see above).
2. With Git: `git pull` in the Noctule folder (your system's branch). Without Git: download the new archive and extract it over the old one.
3. Run the installer again (`Installer.cmd`, `Installer.command` or `./install.sh`): tools already present are skipped.
4. Restart Noctule: database migrations apply at startup.

`launcher/config.ini`, `Data/` and `Reports/` are never overwritten by the installer and are not in the archives. To update a third-party tool: `git pull` in its folder under `Tools/`.

## How do I uninstall Noctule

1. Back up `Data/` and `Reports/` if needed.
2. Delete the Noctule folder.
3. Delete the shortcut: `Noctule.lnk` (Desktop, Windows), `Noctule.app` (Desktop, macOS) or `noctule.desktop` (Desktop and `~/.local/share/applications/noctule.desktop`, Linux).
4. Nothing else is removed automatically: Python packages installed by `pip`, and separately installed software (Ollama and its models, Nmap, Tor) remain. Ollama is uninstalled with the system's tools; its models are in `~/.ollama/models` (or the folder you chose).

## Other questions

**Is Noctule free? What license?** Yes. Noctule is free and released under the MIT license ([LICENSE](../../LICENSE)). Third-party tools keep their own license. See the [README](README.md#license).

**Does Noctule send data outside?** It has no server and no telemetry. OSINT tools obviously query the sites they target; enrichment asks for confirmation; external AI, off by default, shows and asks you to confirm every send.

**Is it legal?** Only on yourself or with the explicit authorization of the target or its owner, in compliance with the GDPR and local law. See the [legal notice](README.md#legal-notice).

**How do I add a tool?** A JSON file in `plugins/`: see [plugins](plugins.md).
