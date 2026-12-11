#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

sudo apt-get update
sudo apt-get install -y \
    git \
    python3 \
    python3-venv \
    libgl1 \
    v4l-utils \
    libglib2.0-0t64 \
    python3-gpiozero \
    python3-lgpio \
    python3-yaml

if [[ -e .venv || -L .venv ]]; then
    system_python=$(readlink -f /usr/bin/python3)
    if [[ ! -x .venv/bin/python ]] ||
        ! .venv/bin/python -c 'import os, sys; sys.exit(os.path.realpath(sys._base_executable) != sys.argv[1])' "$system_python"; then
        echo '既存の .venv はシステム Python と互換性がありません。別名に退避してから再実行してください。' >&2
        exit 1
    fi

    if ! grep -qi '^include-system-site-packages = true$' .venv/pyvenv.cfg; then
        /usr/bin/python3 -m venv --upgrade --without-pip --system-site-packages .venv
    fi
else
    /usr/bin/python3 -m venv --system-site-packages .venv
fi

PYTHON_BIN=/usr/bin/python3 bash setup.sh local
.venv/bin/python -c 'from gpiozero.pins.lgpio import LGPIOFactory; import lgpio, yaml'
