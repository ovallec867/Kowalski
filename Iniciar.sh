#!/bin/bash
# Lanzador de Linux y macOS. Compatible con el Bash 3.2 de macOS.
set -u

fail() {
    printf '\n%s\n' "$1" >&2
    if [[ -t 0 ]]; then
        read -r -p "Pulsa Intro para cerrar. " _
    fi
    exit 1
}

ask() {
    local answer
    [[ -t 0 ]] && read -r -p "$1 [s/N] " answer &&
        [[ "$answer" = [sS] || "$answer" = [sS][iI] || "$answer" = [sS][íÍ] ]]
}

cd -- "$(dirname "$0")" || fail "No pude abrir la carpeta de Mark."
[[ -f mark.py ]] || fail "Extrae todos los archivos del ZIP antes de iniciar Mark."
printf '\nKowalski  ·  Mark\n\n'

if [[ "$OSTYPE" == darwin* ]]; then
    export PATH="/opt/homebrew/bin:/usr/local/bin:/Applications/Ollama.app/Contents/Resources:$PATH"
fi

find_python() {
    local candidate
    for candidate in python3 python3.14 python3.13 python3.12 python3.11 python3.10 python; do
        command -v "$candidate" >/dev/null || continue
        if "$candidate" -I -S -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
            python_cmd=$candidate
            return 0
        fi
    done
    return 1
}

offer_package() {
    local package=$1 label=$2
    local -a installer
    if command -v brew >/dev/null; then
        [[ "$package" = python3 ]] && package=python
        installer=(brew install "$package")
    elif command -v apt-get >/dev/null; then
        if [[ "$package" = ollama ]] && ! apt-cache show ollama >/dev/null 2>&1; then
            return 1
        fi
        installer=(apt-get install "$package")
    elif command -v dnf >/dev/null; then
        installer=(dnf install "$package")
    elif command -v pacman >/dev/null; then
        [[ "$package" = python3 ]] && package=python
        installer=(pacman -S --needed "$package")
    else
        return 1
    fi
    if [[ ${installer[0]} != brew && $EUID != 0 ]]; then
        command -v sudo >/dev/null || return 1
        installer=(sudo "${installer[@]}")
    fi
    ask "¿Instalar $label con «${installer[*]}»?" || return 1
    "${installer[@]}"
}

if ! find_python; then
    printf 'Mark necesita Python 3.10 o posterior.\n'
    offer_package python3 Python && find_python ||
        fail "Instala Python 3.10 o posterior y vuelve a abrir Mark. Consulta INSTALL.md."
fi

if [[ ! -f "$HOME/.kowalski/config.json" ]] && ! command -v ollama >/dev/null; then
    printf 'Ollama es opcional. Permite conversar con un modelo de IA en tu equipo.\n'
    offer_package ollama Ollama ||
        printf 'Puedes añadir Ollama más tarde desde https://ollama.com/download\n'
fi

printf 'Iniciando Mark… Mantén esta ventana abierta mientras lo usas.\n'
"$python_cmd" -X utf8 mark.py || fail "Mark se detuvo. Revisa el mensaje anterior y consulta INSTALL.md."
