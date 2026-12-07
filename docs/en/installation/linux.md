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
sudo apt install git curl python3-tk python3-pip python3-venv nmap tor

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
- A Desktop `.desktop` file may ask for "Allow Launching" (right-click). On GNOME and XFCE (Kali, Xubuntu), `install.sh` tries to mark it as trusted.

### System-managed Python

On recent Debian, Ubuntu, Kali, Arch and their derivatives, `pip` refuses to install into the system Python (`externally-managed-environment` error, PEP 668). `install.sh` detects this and creates a `.venv` virtual environment at the project root by itself (with the system packages, including Tkinter). All dependencies are installed there. You only need the `python3-venv` package:

```sh
sudo apt install python3-venv
./install.sh
```

The menu launcher (`noctule.sh`) uses `.venv` if it exists, otherwise the system `python3`. To start Noctule by hand with the same Python: `.venv/bin/python3 launcher/osint_launcher.py`.

If Noctule does not open from the menu or the Desktop (no terminal, so no message), startup errors are in `launcher/noctule.log`.

## Start Noctule (normal use)

- Applications menu > **Noctule**, or
- `./launcher/noctule.sh` (runs `osint_launcher.py` with the `.venv` Python if it exists, otherwise `python3`).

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
| `externally-managed-environment` | install `python3-venv`, then run `./install.sh` again (see above) |
| Text too big or too small | Noctule sets the size from the desktop DPI (`Xft.dpi`, otherwise 96). To adjust: Settings > "Text size in %" (e.g. `80`), then restart |
| Noctule does not open from the menu or the Desktop | read `launcher/noctule.log` |
| `Moins de 1 Go libre sur le disque` (the installer's "less than 1 GB free" message) | free some space: a full disk empties files being written |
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
