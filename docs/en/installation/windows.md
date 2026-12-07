# Install Noctule on Windows

Status: **Available**. Windows is the system tested locally by the author (automated tests and visual checks). The commands in this guide come from the repository scripts (`Installer.cmd`, `install.ps1`, `launcher/Noctule.bat`).

Contents: [1. Download](#1-download-noctule) · [2. Version](#2-choose-the-right-version) · [3. Requirements](#3-check-the-requirements) · [4. Python](#4-install-python-and-git-if-needed) · [5. Dependencies](#5-install-the-dependencies) · [6. Installer](#6-run-the-official-installer) · [7. Start](#7-start-noctule) · [8. First setup](#8-first-setup) · [9. OSINT tools](#9-configure-the-osint-tools) · [10. Local AI](#10-install-local-ai-optional) · [11. Model](#11-download-an-ai-model) · [12. First test](#12-first-test) · [Windows warnings](#windows-warnings-smartscreen) · [From source](#installation-from-source-advanced-users)

## 1. Download Noctule

Noctule is on GitHub: <https://github.com/amex-32/noctule>. No release is published for now: you download the `windows` branch, which only contains the files needed for Windows.

- **With Git** (recommended, lets you update with `git pull`):
  ```bat
  git clone -b windows https://github.com/amex-32/noctule noctule
  ```
- **Without Git**: on the GitHub page, choose the `windows` branch, then **Code** > **Download ZIP**, and extract the archive. Git is still needed at step 6 (the installer clones the OSINT tools).

## 2. Choose the right version

| Branch | For |
|---|---|
| `windows` | Windows (this guide) |
| `mac`, `linux` | other systems, see [macOS](macos.md) and [Linux](linux.md) |
| `main` | all the code, for developers |

Take `windows`. The `VERSION` file at the root shows the current version (currently `3.0.0-dev`: a development version).

## 3. Check the requirements

| Item | Required | Detail |
|---|---|---|
| Windows | yes | only Windows 11 is verified by the author |
| Python 3.12 with Tkinter | yes | Python 3.12 is the tested version; Tkinter is included in the official installer from python.org |
| Git | yes, for the installer | `git` must be in the `PATH` |
| Internet connection | yes during installation | cloning the tools, dependencies |
| Disk space | roughly a few GB for the tools, plus the size of the AI model if used | not measured precisely |
| Nmap | optional | official installer from <https://nmap.org/download.html> (administrator rights, Npcap included), for the Nmap tool. `winget` only offers 7.80 from 2019, too old for the current Npcap |
| Tor Browser on the Desktop | optional | for the dark web tools (`%USERPROFILE%\Desktop\Tor Browser`) or a Tor proxy on port 9050 |
| ngrok | optional | ngrok account required, not automated |

Hardware for local AI: see [Local AI](local-ai.md#what-hardware). Without AI, no particular hardware is needed.

Check in a command prompt:

```bat
python --version
git --version
```

## 4. Install Python and Git if needed

- Python: download Python 3.12 from <https://www.python.org/downloads/>. In the installer, tick **Add python.exe to PATH**, then install (the default option includes Tkinter).
- Git: <https://git-scm.com/download/win>.

Close and reopen the command prompt, then run the two check commands again. If `python` is not found, see the [FAQ](../FAQ.md#python-is-not-found).

## 5. Install the dependencies

Noctule's only dependency is `reportlab` (PDF reports), listed in `requirements.txt`. The installer in step 6 installs it itself. To do it by hand:

```bat
python -m pip install -r requirements.txt
```

The dependencies of each OSINT tool are installed by the installer (or by Noctule's "Install dependencies" button).

## 6. Run the official installer

In the Noctule folder, **double-click `Installer.cmd`**. It runs `install.ps1` and leaves the window open at the end.

What it does:
- clones each tool into the right folder under `Tools/`;
- installs its Python dependencies (`requirements.txt`, otherwise `pip install .`);
- downloads the Windows executables of PhoneInfoga and xurlfind3r into `bin/`;
- downloads the latest Consensus release package into `Tools/Consensus/`;
- skips tools already present: it is safe to run again;
- offers a "Noctule" Desktop shortcut, with the application logo.

From a command prompt, a single tool: `powershell -ExecutionPolicy Bypass -File install.ps1 -Only sherlock` (delete its folder in `Tools/` first for a fresh clone). The `-ExecutionPolicy Bypass` option only applies to this command; it does not change any Windows security setting.

Some tools may fail (network, a third-party tool that changed). The installer then prints "Échecs :" (its list of failures) with their names, and you can run it again.

## 7. Start Noctule

- The "Noctule" Desktop shortcut (if it was created), or
- double-click `launcher\Noctule.bat` (runs `pythonw osint_launcher.py`, with no black window).

## 8. First setup

On first launch, a 3-step guide appears (reopenable from the dashboard, "Getting started guide" button).

API keys and settings go in `launcher\config.ini` (local, never published). To create it:

```bat
copy launcher\config.example.ini launcher\config.ini
```

Then the **Settings** page: Have I Been Pwned and Shodan keys (optional), AI assistant. Keys are never shown in clear text. The Instagram `sessionid` (Toutatis and yesitsme tools) is set in `config.ini`, `[instagram]` section (a secondary account is recommended). Never publish this file.

The interface language is also chosen in **Settings**.

## 9. Configure the OSINT tools

**Tools** page: status of each tool (installed, missing, system), version, dependency installation. The tools are third-party projects cloned into `Tools/`; the list is in the [README](../README.md#bundled-tools). Some dark web tools need manual setup (see their own README).

## 10. Install local AI (optional)

AI is **off by default** and Noctule works without it. For an AI that stays on your PC: **Local AI** page, **Install Ollama** button. Noctule downloads the official installer, checks its signature, then runs it (no administrator rights). Details: [Local AI](local-ai.md).

## 11. Download an AI model

**Local AI** page: the model recommended for your hardware is marked ★. Select > **Download** > confirm (size, license, disk space). Sizes range from 2 to 17 GB depending on the model. The download needs Internet.

## 12. First test

Follow the [quick start](../QUICKSTART.md): create an investigation on a target that belongs to you or that you have the right to study, run a tool, look at the graph, generate a report.

## Windows warnings (SmartScreen)

Noctule is not digitally signed. The `Installer.cmd` and `Noctule.bat` files are plain text scripts that you can open and read in Notepad before running them. Depending on how you downloaded them, Windows may show:

- **"Windows protected your PC" (SmartScreen)**: the publisher is unknown. Check that you downloaded from <https://github.com/amex-32/noctule>, read the script if you wish, and only if you trust the source: **More info** > **Run anyway**. Do not turn off SmartScreen or your antivirus to install Noctule.
- **An antivirus flags an OSINT tool**: some third-party tools (scanners, Nmap, dark web tools) are sometimes detected as suspicious because of what they do. Check their original repository; Noctule does not need you to turn off protection.
- **Windows Firewall**: may ask for permission when Ollama or Tor starts; allow private/local networks only if possible, Noctule talks to Ollama on `localhost`.

This behavior has not been reproduced on every configuration: the exact messages vary with the Windows version.

## Installation from source (advanced users)

```bat
git clone https://github.com/amex-32/noctule noctule
cd noctule
python -m pip install -r requirements.txt
python launcher\osint_launcher.py
```

The OSINT tools are then cloned with `Installer.cmd` (or `powershell -ExecutionPolicy Bypass -File install.ps1`). On `main`, all files for all systems are present. Run the tests:

```bat
cd launcher
python run_tests.py
```

Update, backup and uninstall: [FAQ](../FAQ.md#how-do-i-update-noctule).
