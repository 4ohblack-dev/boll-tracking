#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

sudo apt-get update
glib_package=libglib2.0-0
if apt-cache show libglib2.0-0t64 >/dev/null 2>&1; then
    glib_package=libglib2.0-0t64
fi
sudo apt-get install -y git python3 python3-venv libgl1 "$glib_package" v4l-utils

bash setup.sh local
source .venv/bin/activate