#!/bin/sh
# Instala (la primera vez) y ejecuta el Visor Universal en Linux.
# En NixOS no hace falta: usa «nix run» (véase flake.nix).
set -e

# Sin cambiar de carpeta: el archivo que se pida abrir puede venir con ruta relativa.
raiz="$(dirname "$(readlink -f "$0")")"
entorno="$raiz/entorno"
export VISOR_LANZADOR="$raiz/VisorUniversal.sh"

if [ -e /etc/NIXOS ]; then
    echo "En NixOS usa:  nix run .   (o nix profile install .)" >&2
    exit 1
fi

if [ ! -f "$entorno/.listo" ]; then
    python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || {
        echo "Hace falta Python 3.12 o posterior." >&2
        exit 1
    }
    # Si la distribución ya trae wxPython, se aprovecha.
    if python3 -c 'import wx' 2>/dev/null; then
        python3 -m venv --system-site-packages "$entorno"
    else
        python3 -m venv "$entorno"
        . /etc/os-release
        "$entorno/bin/python" -m pip install --only-binary=wxPython \
            -f "https://extras.wxpython.org/wxPython4/extras/linux/gtk3/$ID-$VERSION_ID" \
            wxPython || {
            echo "No hay wxPython compilado para $ID $VERSION_ID." >&2
            echo "Instala el de tu distribución y vuelve a ejecutar este archivo." >&2
            rm -rf "$entorno"
            exit 1
        }
    fi
    "$entorno/bin/python" -m pip install -r "$raiz/requirements.txt"
    # La rueda de wxPython no trae las bibliotecas del sistema que necesita.
    "$entorno/bin/python" -c 'import wx' >/dev/null 2>&1 || {
        echo "wxPython está instalado pero le faltan bibliotecas del sistema:" >&2
        "$entorno/bin/python" -c 'import wx' 2>&1 | tail -1 >&2
        echo "En Ubuntu 24.04:" >&2
        echo "  sudo apt install libgtk-3-0t64 libwebkit2gtk-4.1-0 libnotify4 libsdl2-2.0-0" >&2
        echo "Después vuelve a ejecutar este archivo." >&2
        exit 1
    }
    touch "$entorno/.listo"
fi

exec "$entorno/bin/python" "$raiz/src/main.py" "$@"
