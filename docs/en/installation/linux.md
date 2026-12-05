# Install Noctule on Linux

Status: **Not verified locally**. The author has no Linux machine: the code is tested on Linux only by continuous integration (`.github/workflows/tests.yml`, Ubuntu, Python 3.12, `xvfb` virtual display), whose first run is being confirmed. The `install.sh` installer has never been run on Linux by the author: its syntax is checked (`bash -n`), not its full execution. This guide describes what the scripts do; please report any differences.

## Supported distributions

| Distribution | Status |
|---|---|
| Ubuntu (recent version, the one used by CI) | unit tests via CI; installation not verified |
| Debian | `apt` commands identical to Ubuntu, **not verified** |
| Others (Fedora, Arch, openSUSE...) | **not verified**. `install.sh` only uses `bash`, `git`, `curl`, `python3`, so it may work; install the equivalent packages with your distribution's package manager |

Noctule is not announced as compatible with every distribution.

## Requirements

| Item | Required | Detail |
|---|---|---|
| Python 3.12 (recent 3.x) with Tkinter | yes | `python3-tk` package; Python 3.12 is the tested version |
| `git`, `curl`, `python3` | yes | used by `install.sh` (it stops if they are missing) |
| `pip` | yes | `python3 -m pip` |
| Graphical environment (X11 or Wayland with XWayland) | yes | Noctule is a desktop application |
| `nmap`, `tor` | optional | Nmap and dark web tools (`tor` binary in the `PATH`) |
| Graphical terminal | optional | `x-terminal-emulator`, `gnome-terminal`, `konsole` or `xterm` for interactive tools |

## Installation

The **installation** commands (one time only):

```sh
# 1. system dependencies (Debian / Ubuntu; administrator rights)
sudo apt update
sudo apt install git curl python3-tk python3-pip nmap tor

# 2. download Noctule (linux branch)
git clone -b linux https://github.com/amex-32/noctule noctule
cd noctule

# 3. install the OSINT tools
./install.sh                         # everything
./install.sh --only sherlock,holehe  # or only some tools (-o, --only)

# 4. settings (optional: API keys, AI assistant)
cp launcher/config.example.ini launcher/config.ini
```

`install.sh`:
- installs `reportlab` (`python3 -m pip install -r requirements.txt`);
- clones each tool into `Tools/` and installs its Python dependencies;
- downloads the PhoneInfoga and xurlfind3r binaries from their Linux release;
- adds "Noctule" to the applications menu (`~/.local/share/applications/noctule.desktop`);
- offers a Desktop shortcut (the question is only asked in a terminal);
- skips tools already present: it can be run again.

### Permissions

- `sudo` is only needed for `apt install`. **Do not run `install.sh` with `sudo`**: it writes to your home folder.
- If a ZIP archive lost the executable bit: `chmod +x install.sh launcher/noctule.sh`.
- A Desktop `.desktop` file may ask for "Allow Launching" (right-click). On GNOME, `install.sh` tries to mark it as trusted.

### System-managed Python

On recent versions of Debian and Ubuntu, `pip` may refuse to install outside a virtual environment. `install.sh` uses `python3 -m pip`: the error may therefore appear (**not verified**). The standard solution, without touching the system protection:

```sh
sudo apt install python3-venv
python3 -m venv .venv
. .venv/bin/activate
./install.sh
python launcher/osint_launcher.py       # run with the same environment activated
```

In this case the menu launcher (`noctule.sh`) uses the system `python3`, not the one from the environment: start Noctule from the terminal as above.

## Start Noctule (normal use)

- Applications menu > **Noctule**, or
- `./launcher/noctule.sh` (equivalent to `python3 osint_launcher.py` in `launcher/`).

The interface language is chosen in **Settings**.

## OSINT tools

Noctule's **Tools** page: status, version, dependency installation. List of tools: [README](../README.md#bundled-tools). For the dark web: `tor` in the `PATH` (`sudo apt install tor`) or a Tor proxy on port 9050.

## Ollama and local AI (optional)

AI is off by default. From the **Local AI** page, "Install Ollama" opens a terminal with the official command:

```sh
curl -fsSL https://ollama.com/install.sh | sh
```

This official script installs a system service and asks for your administrator password (`sudo`). Noctule only runs it after your confirmation. If you prefer, install Ollama yourself from <https://ollama.com/download>, after reading the script.

Download a model: **Local AI** page > choose > **Download** (size and license shown). Details: [Local AI](local-ai.md).

## Troubleshooting

| Problem | What to try |
|---|---|
| `ModuleNotFoundError: No module named 'tkinter'` | `sudo apt install python3-tk` |
| `git introuvable dans le PATH` (the installer's "git not found in PATH" message; same for `curl`, `python3`) | install the missing package |
| `externally-managed-environment` | see above (virtual environment) |
| The menu does not show Noctule | log out and back in; check `~/.local/share/applications/noctule.desktop` |
| A tool fails | Tools page, dependency installation button; see the [FAQ](../FAQ.md#an-osint-tool-does-not-work) |
| No window (headless server) | Noctule needs a display; the tests use `xvfb-run -a python run_tests.py` |

Other questions: [FAQ](../FAQ.md). Update: `git pull`, see [FAQ](../FAQ.md#how-do-i-update-noctule). First use: [quick start](../QUICKSTART.md).

## Installation from source (advanced users)

```sh
git clone https://github.com/amex-32/noctule noctule
cd noctule
python3 -m pip install -r requirements.txt
python3 launcher/osint_launcher.py
```
