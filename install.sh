#!/usr/bin/env bash
# Installe les outils OSINT dans Tools/ (clone + dépendances Python + binaires). Équivalent Linux/macOS de install.ps1.
# Usage : ./install.sh                       tout installer (les outils déjà présents sont sautés)
#         ./install.sh -o sherlock,holehe    (ou --only)
# Prérequis : git, python3 (avec tkinter), curl.
#   macOS : brew install nmap tor python-tk      Debian/Ubuntu : apt install nmap tor python3-tk python3-pip git curl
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
torrequest|erdiaker/torrequest|pip twint|twintproject/twint|pip user-scanner|kaifcodec/user-scanner|pip
yesitsme|0x0be/yesitsme|pipfreenmap|nmap/nmap|none Consensus|OSINT-Experts-Society/Consensus-OSINT|zip
phoneinfoga|sundowndev/phoneinfoga|bin xurlfind3r|hueristiq/xurlfind3r|bin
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

python3 -m pip install -q -r "$ROOT/requirements.txt"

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
        git clone --depth 1 "https://github.com/$repo" "$dest" || { FAILED="$FAILED $folder"; continue; }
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
# Linux : entrée « Lancer OSINT » dans le menu des applications (les gestionnaires de fichiers n'exécutent plus les .sh au double-clic)
if [ "$OS" = linux ] && [ -z "$ONLY" ]; then
    apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
    mkdir -p "$apps" && cat > "$apps/osint-launcher.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Lancer OSINT
Exec="$ROOT/launcher/lancer-osint.sh"
Icon=$ROOT/launcher/icon.png
Terminal=false
Categories=Utility;
EOF
    echo "Menu des applications : « Lancer OSINT » ajouté."
fi

# raccourci sur le Bureau, avec le logo (question posée seulement dans un terminal)
if [ -z "$ONLY" ] && [ -t 0 ]; then
    printf 'Créer un raccourci sur le Bureau ? (O/n) '; read -r answer
    case "$answer" in [nN]*) ;; *)
        desk="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
        if [ "$(uname -s)" = Darwin ]; then
            # petite app macOS : double-clic sans fenêtre Terminal, avec l'icône
            app="$desk/Lancer OSINT.app"
            mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
            cp "$ROOT/launcher/icon.icns" "$app/Contents/Resources/icon.icns"
            # chemin complet de python3 : lancée depuis le Finder, l'app n'a pas le PATH du terminal
            printf '#!/bin/sh\ncd "%s/launcher" && exec "%s" osint_launcher.py\n' "$ROOT" "$(command -v python3)" > "$app/Contents/MacOS/lancer"
            chmod +x "$app/Contents/MacOS/lancer"
            cat > "$app/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Lancer OSINT</string>
<key>CFBundleExecutable</key><string>lancer</string>
<key>CFBundleIconFile</key><string>icon</string>
<key>CFBundleIdentifier</key><string>io.github.amex-32.osint-launcher</string>
<key>CFBundlePackageType</key><string>APPL</string>
</dict></plist>
EOF
            touch "$app"
        else
            mkdir -p "$desk" && cp "$apps/osint-launcher.desktop" "$desk/" && chmod +x "$desk/osint-launcher.desktop"
            # GNOME : autorise le lancement sans passer par « Autoriser le lancement »
            command -v gio >/dev/null 2>&1 && gio set "$desk/osint-launcher.desktop" metadata::trusted true 2>/dev/null
        fi
        echo "Raccourci « Lancer OSINT » créé sur le Bureau." ;;
    esac
fi
if [ -n "$FAILED" ]; then echo "Échecs :$FAILED" >&2; exit 1; fi
echo "Installation terminée."
