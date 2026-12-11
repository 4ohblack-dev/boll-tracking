#!/usr/bin/env bash
set -euo pipefail

# ==================================================
# 1. プロジェクトルートへ移動
# ==================================================

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

mode="${1:-local}"

if [[ "$(uname -s)" != "Linux" ]]; then
    echo "Run this script inside Linux / WSL." >&2
    exit 1
fi

# ==================================================
# 2. 実行環境の選択
# ==================================================

case "$mode" in
    local)
        # ROS 2 などが追加した外部の Python パッケージを参照しない。
        unset PYTHONPATH
        torch_index="https://download.pytorch.org/whl/cpu"
        ;;

    cloud)
        cuda_tag="${2:-}"

        if [[ ! "$cuda_tag" =~ ^cu[0-9]+$ ]]; then
            echo "Usage: bash setup.sh cloud cu126" >&2
            exit 2
        fi

        nvidia-smi

        torch_index="https://download.pytorch.org/whl/${cuda_tag}"
        ;;

    *)
        echo "Usage: bash setup.sh local | cloud cuXXX" >&2
        exit 2
        ;;
esac

echo "Environment: $mode"
echo "PyTorch index: $torch_index"

# ==================================================
# 3. Python実行ファイルの選択
# ==================================================

if [[ -n "${PYTHON_BIN:-}" ]]; then
    base_python=("$PYTHON_BIN")

elif command -v python3 >/dev/null 2>&1; then
    base_python=(python3)

else
    echo "Python is not installed." >&2
    exit 1
fi

# ==================================================
# 4. Pythonバージョンの確認
# ==================================================

check_python_version() {
    "$@" - "$mode" <<'PY'
import sys

mode = sys.argv[1]
version = sys.version_info[:2]

print("Python:", sys.version)
print("Executable:", sys.executable)

if sys.platform != "linux":
    raise SystemExit("Linux Python is required; Windows Python cannot be used in WSL.")

minimum = (3, 11)
maximum = (3, 14) if mode == "local" else (3, 13)

if not minimum <= version <= maximum:
    raise SystemExit(
        f"Unsupported Python version. "
        f"Python {minimum[0]}.{minimum[1]} - "
        f"{maximum[0]}.{maximum[1]} is required."
    )
PY
}

# ==================================================
# 5. 仮想環境の作成
# ==================================================

if [[ -e .venv/Scripts/python.exe ]]; then
    echo "Windows .venv detected. Clone into WSL home, or rename .venv before rerunning." >&2
    exit 1
fi

if [[ ! -e .venv ]]; then
    check_python_version "${base_python[@]}"

    if ! "${base_python[@]}" -c 'import venv, ensurepip'; then
        echo "Install venv for your Python (Ubuntu: sudo apt install python3-venv)." >&2
        exit 1
    fi

    echo "Creating virtual environment..."
    "${base_python[@]}" -m venv .venv
else
    echo "Using existing virtual environment..."
fi

# Linux Python only
if [[ -x .venv/bin/python ]]; then
    vpy=".venv/bin/python"

else
    echo "Invalid virtual environment. Rename .venv and rerun." >&2
    exit 1
fi

# 仮想環境内のPythonバージョンを確認
check_python_version "$vpy"

# ==================================================
# 6. 仮想環境の用途を確認
# ==================================================

if [[ -f .venv/setup-mode ]]; then
    previous="$(cat .venv/setup-mode)"

    if [[ "$previous" != "$mode $torch_index" ]]; then
        echo "Existing venv uses a different mode." >&2
        echo "Rename .venv before rerunning." >&2
        exit 1
    fi
fi

printf '%s\n' "$mode $torch_index" > .venv/setup-mode

# ==================================================
# 7. pipの更新
# ==================================================

echo "Updating pip..."

"$vpy" -m pip install --upgrade \
    pip \
    setuptools \
    wheel

# ==================================================
# 8. PyTorchのインストール
# ==================================================

echo "Installing PyTorch..."

"$vpy" -m pip install \
    torch \
    torchvision \
    --index-url "$torch_index"

# ==================================================
# 9. 必要なライブラリのインストール
# ==================================================

requirements="requirements-${mode}.txt"

if [[ ! -f "$requirements" ]]; then
    echo "$requirements was not found." >&2
    exit 1
fi

echo "Installing dependencies from $requirements..."

"$vpy" -m pip install -r "$requirements"

# ==================================================
# 10. 依存関係の確認
# ==================================================

echo "Checking dependencies..."

"$vpy" -m pip check

# ==================================================
# 11. ライブラリの動作確認
# ==================================================

echo "Testing installed packages..."

"$vpy" - "$mode" <<'PY'
import sys
from importlib.metadata import distributions

import torch
import torchvision
import cv2
import numpy
import yaml

from ultralytics import YOLO

mode = sys.argv[1]

# OpenCVの競合確認
installed = {
    d.metadata["Name"].lower().replace("_", "-")
    for d in distributions()
}

opencv_variants = installed & {
    "opencv-python",
    "opencv-python-headless",
    "opencv-contrib-python",
    "opencv-contrib-python-headless",
}

expected = (
    "opencv-python"
    if mode == "local"
    else "opencv-python-headless"
)

if opencv_variants != {expected}:
    raise RuntimeError(
        f"Conflicting or unexpected OpenCV packages: "
        f"{opencv_variants}; expected {expected}"
    )

# バージョン情報
print("=" * 50)
print("Python:", sys.version)
print("PyTorch:", torch.__version__)
print("TorchVision:", torchvision.__version__)
print("OpenCV:", cv2.__version__)
print("NumPy:", numpy.__version__)
print("CUDA build:", torch.version.cuda)
print("CUDA available:", torch.cuda.is_available())
print("=" * 50)

# Cloud環境の確認
if mode == "cloud":
    import fiftyone
    import matplotlib
    import pandas
    import scipy
    from pycocotools import mask

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available.")

    print("GPU:", torch.cuda.get_device_name(0))

    x = torch.ones(2, device="cuda")
    print("CUDA calculation:", (x + 1).cpu().tolist())

# Local環境の確認
else:
    if torch.version.cuda is not None:
        raise RuntimeError(
            "CPU-only PyTorch was expected."
        )

    x = torch.ones(2)
    print("CPU calculation:", (x + 1).tolist())

print("Environment check passed.")

PY

# ==================================================
# 12. インストール済みバージョンの保存
# ==================================================

"$vpy" -m pip freeze --local > "requirements-${mode}-lock.txt"

# ==================================================
# 13. 完了メッセージ
# ==================================================

echo ""
echo "=================================================="
echo "Setup completed successfully."
echo "=================================================="
echo ""
echo "Activate the virtual environment:"

echo "  source .venv/bin/activate"

echo ""
echo "Deactivate:"
echo "  deactivate"
