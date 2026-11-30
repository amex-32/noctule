#!/bin/sh
# macOS : double-clic pour installer les outils
cd "$(dirname "$0")" && ./install.sh
echo "Appuyez sur Entrée pour fermer."; read -r _
