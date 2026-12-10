#!/usr/bin/env bash
sudo apt update
sudo apt install -y git python3 python3-venv libgl1 libglib2.0-0
cd ~/projects/boll_tracking
bash setup.sh local
source .venv/bin/activate

pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install ultralytics opencv-python pyyaml numpy pandas matplotlib pytest
pip freeze > requirements-local.txt