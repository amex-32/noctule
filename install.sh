#!/usr/bin/env bash
# Installe les outils OSINT dans Tools/ (clone + dépendances Python + binaires). Équivalent Linux/macOS de install.ps1.
# Usage : ./install.sh                       tout installer (les outils déjà présents sont sautés)
#         ./install.sh -o sherlock,holehe    (ou --only)
# Prérequis : git, python3 (avec tkinter), curl.
#   macOS : brew install nmap tor python-tk      Debian/Ubuntu/Kali : apt install nmap tor python3-tk python3-pip python3-venv git curl
ROOT="$(cd "$(dirname "$0")" && pwd)"
TOOLS_DIR="$ROOT/Tools"
ONLY=""
while [ $# -gt 0 ]; do
    case "$1" in
        -o|--only) ONLY="$2"; shift 2 ;;
        *) echo "Usage : $0 [-o|--only outil1,outil2]"; exit 2 ;;
    esac
done

# dossier (relatif à Tools) | dépôt | dépendances : pip = requirements/pyproject, pipfree = requirements sans versions figées, bin = binaire de la release, zip = paquet ZIP de la release, none = clone seul
TOOLS='blackbird|p1ngul1n0/blackbird|pip Eyes|N0rz3/Eyes|pip GitSint|N0rz3/GitSint|pip Zehef|N0rz3/Zehef|pip
h8mail|khast3x/h8mail|pip holehe|megadose/holehe|pip toutatis|megadose/toutatis|pip
instagrapi|subzeroid/instagrapi|pip maigret|soxoj/maigret|pip socid-extractor|soxoj/socid-extractor|pip
sherlock|sherlock-project/sherlock|pip robofinder|Spix0r/robofinder|pip stem|torproject/stem|pip
torrequest|erdiaker/torrequest|pip twint|twintproject/twint|none user-scanner|kaifcodec/user-scanner|pip
yesitsme|0x0be/yesitsme|pipfree nmap|nmap/nmap|none Consensus|OSINT-Experts-Society/Consensus-OSINT|zip
phoneinfoga|sundowndev/phoneinfoga|bin xurlfind3r|hueristiq/xurlfind3r|bin
Photon|s0md3v/Photon|pip youtube-transcript-api|jdepoix/youtube-transcript-api|pip youtube-comment-downloader|egbertbouman/youtube-comment-downloader|pip yt-dlp|yt-dlp/yt-dlp|pip
DarkWeb/OnionSearch|megadose/OnionSearch|pip DarkWeb/darkdump|josh0xA/darkdump|pip
DarkWeb/TorCrawl|MikeMeliz/TorCrawl.py|pip DarkWeb/TorBot|DedSecInside/TorBot|pip
DarkWeb/onioff|k4m4/onioff|pip DarkWeb/Katana|adnane-X-tebbaa/Katana|pip DarkWeb/Darkus|Lucksi/Darkus|pip
DarkWeb/robin|apurvsinghgautam/robin|none DarkWeb/VigilantOnion|andreyglauzer/VigilantOnion|none
DarkWeb/OnionIngestor|danieleperera/OnionIngestor|none DarkWeb/midnight_sea|RicYaben/midnight_sea|none
DarkWeb/pryingdeep|iudicium/pryingdeep|none DarkWeb/onionscan|s-rah/onionscan|none
DarkWeb/docker-onion-nmap|milesrichardson/docker-onion-nmap|none DarkWeb/darkfox|aryanguenthner/darkfox|none
DarkWeb/ahmia-site|ahmia/ahmia-site|none DarkWeb/deepdarkCTI|fastfire/deepdarkCTI|none'

for c in git python3 curl; do
    command -v "$c" >/dev/null 2>&1 || { echo "$c introuvable dans le PATH." >&2; exit 1; }
done

case "$(uname -s)" in Linux) OS=linux ;; Darwin) OS='darwin|macos' ;; *) echo "Système non géré : $(uname -s)" >&2; exit 1 ;; esac
case "$(uname -m)" in x86_64|amd64) ARCH='amd64|x86_64' ;; arm64|aarch64) ARCH='arm64|aarch64' ;; *) echo "Architecture non gérée : $(uname -m)" >&2; exit 1 ;; esac

# disque plein : clones incomplets et .desktop vide, sans message clair
free_kb="$(df -Pk "$ROOT" 2>/dev/null | awk 'NR==2 {print $4}')"
if [ -n "$free_kb" ] && [ "$free_kb" -lt 1048576 ]; then
    echo "Moins de 1 Go libre sur le disque de $ROOT : libérez de la place puis relancez." >&2; exit 1
fi

# Python géré par le système (PEP 668 : Debian, Ubuntu, Kali, Arch, Python de Homebrew...) : pip refuse d'installer.
# On crée .venv (avec les paquets du système, dont Tkinter) en tête du PATH : les « python3 -m pip » suivants y installent.
# noctule.sh et Noctule.command utilisent ce .venv s'il existe.
if [ -z "$VIRTUAL_ENV" ] && [ -f "$(python3 -c 'import sysconfig; print(sysconfig.get_path("stdlib"))')/EXTERNALLY-MANAGED" ]; then
    if [ ! -x "$ROOT/.venv/bin/python3" ]; then
        echo "Python géré par le système : création de l'environnement $ROOT/.venv"
        python3 -m venv --system-site-packages "$ROOT/.venv" || {
            rm -rf "$ROOT/.venv"
            echo "Création de .venv impossible : installez python3-venv (Debian/Ubuntu/Kali : sudo apt install python3-venv) puis relancez." >&2
            exit 1; }
    fi
    PATH="$ROOT/.venv/bin:$PATH"; export PATH
fi
python3 -m pip install -q -r "$ROOT/requirements.txt" || { echo "Échec de l'installation de requirements.txt (voir l'erreur ci-dessus)." >&2; exit 1; }

# télécharge l'archive de la dernière release adaptée à l'OS et en extrait le binaire <name> dans <dest>/bin
fetch_bin() {
    repo="$1"; name="$2"; dest="$3"
    tmp="$(mktemp -d)" || return 1
    url="$(curl -fsSL "https://api.github.com/repos/$repo/releases/latest" \
        | grep -o '"browser_download_url": *"[^"]*"' | cut -d'"' -f4 \
        | grep -iE "($OS)" | grep -iE "($ARCH)" | grep -iE '\.(tar\.gz|tgz|zip)$' | head -n 1)"
    if [ -z "$url" ]; then echo "Aucune archive $OS/$ARCH pour $repo" >&2; rm -rf "$tmp"; return 1; fi
    curl -fsSL "$url" -o "$tmp/asset" || { rm -rf "$tmp"; return 1; }
    case "$url" in
        *.zip) python3 -m zipfile -e "$tmp/asset" "$tmp/out" ;;
        *) mkdir "$tmp/out" && tar -xzf "$tmp/asset" -C "$tmp/out" ;;
    esac
    found="$(find "$tmp/out" -type f -name "$name" | head -n 1)"
    if [ -z "$found" ]; then echo "$name absent de l'archive" >&2; rm -rf "$tmp"; return 1; fi
    mkdir -p "$dest/bin" && cp "$found" "$dest/bin/$name" && chmod +x "$dest/bin/$name"
    rc=$?
    rm -rf "$tmp"
    return $rc
}

FAILED=""
for line in $TOOLS; do
    folder="${line%%|*}"; rest="${line#*|}"; repo="${rest%%|*}"; deps="${rest#*|}"
    name="$(basename "$folder")"
    if [ -n "$ONLY" ]; then
        case ",$ONLY," in *",$name,"*) ;; *) continue ;; esac
    fi
    dest="$TOOLS_DIR/$folder"
    echo "== $folder"
    if [ "$deps" = zip ]; then
        # paquet d'installation publié en release (ZIP avec un dossier racine) : extrait tel quel
        [ -e "$dest" ] && continue
        tmp="$(mktemp -d)"
        url="$(curl -fsSL "https://api.github.com/repos/$repo/releases/latest" | grep -o '"browser_download_url": *"[^"]*\.zip"' | head -n 1 | sed 's/.*"\(http[^"]*\)"/\1/')"
        if [ -n "$url" ] && curl -fsSL -o "$tmp/p.zip" "$url" && python3 -m zipfile -e "$tmp/p.zip" "$tmp/x"; then
            mkdir -p "$(dirname "$dest")" && mv "$tmp"/x/* "$dest"
        else
            FAILED="$FAILED $folder"
        fi
        rm -rf "$tmp"; continue
    fi
    if [ ! -e "$dest" ]; then
        # clone raté (réseau, disque plein) : on retire le dossier partiel, sinon les lancements suivants le croient installé
        git clone --depth 1 "https://github.com/$repo" "$dest" || { rm -rf "$dest"; FAILED="$FAILED $folder"; continue; }
    fi
    if [ "$deps" = pipfree ]; then
        # versions figées trop vieilles (ex. httpx 0.17 casse tous les outils sous Python 3.13) : on installe sans les versions
        sed 's/[[:space:]]*[=<>~!;#].*//' "$dest/requirements.txt" | grep . | xargs python3 -m pip install -q -U || FAILED="$FAILED $folder"
    elif [ "$deps" = pip ]; then
        if [ -f "$dest/requirements.txt" ]; then (cd "$dest" && python3 -m pip install -q -r requirements.txt) || FAILED="$FAILED $folder"
        # pas de -e : une install éditable met la racine du dépôt dans le path (le utils/ de maigret cachait celui de Blackbird)
        elif [ -f "$dest/pyproject.toml" ] || [ -f "$dest/setup.py" ]; then (cd "$dest" && python3 -m pip install -q .) || FAILED="$FAILED $folder"
        fi
    elif [ "$deps" = bin ]; then
        [ -f "$dest/bin/$name" ] && continue
        fetch_bin "$repo" "$name" "$dest" || { echo "Avertissement : $folder : échec" >&2; FAILED="$FAILED $folder"; }
    fi
done

# Nmap et Tor s'utilisent installés (le clone de nmap ne sert que de dossier) ; ngrok est optionnel.
if [ -z "$ONLY" ] && ! command -v nmap >/dev/null 2>&1; then
    echo "Nmap : brew install nmap tor (macOS)  ou  apt install nmap tor python3-tk (Debian/Ubuntu)"
fi
# Linux : entrée « Noctule » dans le menu des applications (les gestionnaires de fichiers n'exécutent plus les .sh au double-clic)
if [ "$OS" = linux ] && [ -z "$ONLY" ]; then
    apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
    chmod +x "$ROOT/launcher/noctule.sh"   # droit d'exécution perdu avec une archive ZIP
    mkdir -p "$apps" && cat > "$apps/noctule.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Noctule
Exec="$ROOT/launcher/noctule.sh"
Path=$ROOT/launcher
Icon=$ROOT/launcher/icon.png
Terminal=false
Categories=Utility;
EOF
    [ -s "$apps/noctule.desktop" ] || { echo "Écriture de $apps/noctule.desktop impossible (disque plein ?)." >&2; exit 1; }
    echo "Menu des applications : « Noctule » ajouté."
fi

# raccourci sur le Bureau, avec le logo (question posée seulement dans un terminal)
if [ -z "$ONLY" ] && [ -t 0 ]; then
    printf 'Créer un raccourci sur le Bureau ? (O/n) '; read -r answer
    case "$answer" in [nN]*) ;; *)
        desk="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
        if [ "$(uname -s)" = Darwin ]; then
            # applet AppleScript (osacompile) : une .app « maison » autour d'un script shell ne se lance pas toujours depuis le Finder
            app="$desk/Noctule.app"
            rm -rf "$app"
            # chemin complet de python3 : lancée depuis le Finder, l'app n'a pas le PATH du terminal ; erreurs dans launcher/noctule.log
            osacompile -o "$app" -e "do shell script \"cd \" & quoted form of \"$ROOT/launcher\" & \" && \" & quoted form of \"$(command -v python3)\" & \" osint_launcher.py > noctule.log 2>&1 &\""
            # l'icône du catalogue Assets.car (CFBundleIconName) passe avant applet.icns : on la retire
            rm -f "$app/Contents/Resources/Assets.car"
            /usr/libexec/PlistBuddy -c 'Delete :CFBundleIconName' "$app/Contents/Info.plist" 2>/dev/null
            cp "$ROOT/launcher/icon.icns" "$app/Contents/Resources/applet.icns"
            codesign --force --deep -s - "$app" 2>/dev/null   # re-signe après modification du bundle
            touch "$app"
        else
            mkdir -p "$desk" && cp "$apps/noctule.desktop" "$desk/" && chmod +x "$desk/noctule.desktop"
            # GNOME : autorise le lancement sans passer par « Autoriser le lancement »
            command -v gio >/dev/null 2>&1 && gio set "$desk/noctule.desktop" metadata::trusted true 2>/dev/null
            # XFCE (Kali, Xubuntu) ignore metadata::trusted : il approuve le fichier par sa somme SHA-256
            command -v gio >/dev/null 2>&1 && command -v sha256sum >/dev/null 2>&1 && \
                gio set "$desk/noctule.desktop" metadata::xfce-exe-checksum "$(sha256sum "$desk/noctule.desktop" | cut -d' ' -f1)" 2>/dev/null
        fi
        echo "Raccourci « Noctule » créé sur le Bureau." ;;
    esac
fi
if [ -n "$FAILED" ]; then echo "Échecs :$FAILED (relancez ./install.sh pour réessayer ces outils)" >&2; exit 1; fi
echo "Installation terminée."
