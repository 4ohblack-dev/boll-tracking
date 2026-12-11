# コマンド早見表

## WSLでの初回セットアップ

Ubuntu 26.04 / 標準のPython 3.14を使用します。以下はWSLのターミナルで実行します。
GitHubからWSLのホーム配下（例：`~/projects/boal_tracking`）にクローンし、
そのディレクトリに移動してください。Windowsの `.venv` は流用しません。

```bash
sudo apt update
sudo apt install -y git python3 python3-venv libgl1 libglib2.0-0
cd ~/projects/boll_tracking
bash setup.sh local
source .venv/bin/activate
```

`local` はCPU版PyTorchを使用します。スクリプトは依存関係・インポート・CPU演算を確認し、
成功すると `requirements-local-lock.txt` にインストール済みバージョンを保存します。
システムパッケージのインストールは上記の `apt` コマンドで行います。

Ubuntu 22.04標準のPython 3.10は対象外です。対応するLinux Pythonを別途導入済みの場合は、
仮想環境の初回作成時に `PYTHON_BIN=python3.14 bash setup.sh local` のように指定できます。
通常は指定不要で、システムの `python3` を使用します。
既存のLinux用 `.venv` は再利用します。PythonやCPU/CUDAモードを変更する場合は、
既存の `.venv` を別名に退避してから再実行してください。

OpenCVの画面表示にはWSLgなどのGUI環境が必要です。
カメラ・シリアル機器のWSLへの接続と動作確認は別途行います。

## その他のコマンド

クラウド環境構築（CUDA 12.6の例）
bash setup.sh cloud cu126

現在のスクリプトのcloudモードはPython 3.11～3.13を対象にしています。
Ubuntu 26.04標準のPython 3.14を使う上記手順はlocalモード用です。

仮想環境有効化（Linux）
source .venv/bin/activate

仮想環境終了
deactivate

インストール済みライブラリ確認
pip list

依存関係確認
pip check

GPU確認
nvidia-smi

単体テスト
python -m pytest

カメラのアタッチ
usbipd list
usbipd bind --busid <id>
usbipd attach --wsl --busid <id>

カメラの設定・フレーム取得テスト
bash setup_camera.sh pc
bash setup_camera.sh logi

ライブでボール検出
source .venv/bin/activate
python scripts/yolo-test.py --camera pc
python scripts/yolo-test.py --camera logi

local環境の構築（localの環境構築すべて）
bash localbegin.sh