#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

sudo apt-get update
sudo apt-get install -y \
    git \
    python3 \
    python3-venv \
    libgl1 \
    libglib2.0-0t64 \
    python3-gpiozero \
    python3-lgpio \
    python3-yaml

/usr/bin/python3 -c 'import gpiozero, lgpio, yaml'

PYTHON_BIN=/usr/bin/python3 bash setup.sh local
