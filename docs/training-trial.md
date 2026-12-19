# COCOボールデータセットと学習試験

## 2026-12-18の実行結果

既存のCOCO 2017注釈と取得済み画像を再利用し、`prepare_dataset.py` を既定設定で再実行した。画像は再デコードして注釈の幅・高さと照合し、ボールの矩形をYOLO形式へ再変換した。既存画像が正常なため再取得は不要だった。

ハッシュ検査でtrain内の `000000089027.jpg` と `000000321238.jpg` が同じバイト列であると判明した。両方にボール矩形が1件あり、座標がわずかに異なる。元の `datasets/coco_ball/`（train 5,057枚）は残し、後者のCOCO画像ID `321238` を除外した `datasets/coco_ball_clean/` を作成した。以下は重複除外後の枚数。

| 分割 | ボールあり | 負例 | 合計 | ボール矩形 |
| --- | ---: | ---: | ---: | ---: |
| train | 4,213 | 843 | 5,056 | 5,694 |
| val | 166 | 33 | 199 | 222 |

COCOの `sports ball` を単一クラスのID `0` に変換する。負例はボール注釈がない画像から正例数の20%を選び、空のラベルファイルを作る。crowdまたは無効なボール矩形を含む画像は除外する。COCO公式のtrain/val分割を維持し、独立したtest集合は今回作成していない。

画像のデコード、ラベル対応、クラスID、有限値、正規化座標、矩形の画像内収まり、ファイル名の分割間重複を検証。プレビューは `runs/dataset_check/` に保存し、検証用画像1枚ではボールと矩形の位置関係を目視確認した。SHA-256による同一ファイル内容の重複も検査する（再圧縮画像や類似画像の検出は対象外）。

重複除外後の全件検証はPASSし、train/valそれぞれの内部と分割間に同一バイト列の画像はなかった。結果は `runs/data_preparation/clean-dataset-check.txt`、元データの重複検出結果は `original-dataset-check.txt`、再変換ログは `prepare-clean.log` に保存した。

最初の学習試験はCPU、YOLO11n、1 epoch、batch 4、画像サイズ160、workers 0、trainの1%（51枚）で完了。検証にはvalの199枚すべてを使用した。`runs/train/smoke_cpu/weights/best.pt` と `last.pt`、`results.csv`、設定・グラフが生成された。重複除外後も同じ条件で再試験が完了し、`runs/train/smoke_cpu_clean/` に保存した。各学習実行の `console.log` に実行ログ、`runs/data_preparation/regression-tests.txt` に回帰テスト6件の成功結果を保存した。

これはデータ読み込み・学習・検証・重み保存の動作確認であり、精度評価のための学習ではない。試験のmAP50は約0.00002であり、実運用向けの重みとしては扱わない。小さいボールを含むため、画像サイズ160も本学習用の設定ではない。

## 再実行

リポジトリのルートから実行する。ローカルの既存 `.venv` を利用する場合、今回必要な `torch`、`ultralytics`、`requests`、`Pillow`、`pycocotools`、`tqdm` はインストール済み。ROS環境のPythonパスが混入しないよう `PYTHONPATH` を外す。

初回のみ、[COCO公式の配布案内](https://github.com/cocodataset/cocodataset.github.io/blob/master/dataset/download.htm)にある2017 Train/Val注釈を取得・展開する。画像全体のZIPは不要で、変換コードが必要な画像を個別取得する。

```bash
mkdir -p datasets/coco
curl --fail --location --retry 3 \
  https://s3.amazonaws.com/images.cocodataset.org/annotations/annotations_trainval2017.zip \
  --output datasets/coco/annotations_trainval2017.zip
env -u PYTHONPATH .venv/bin/python -m zipfile -e \
  datasets/coco/annotations_trainval2017.zip datasets/coco
```

取得・変換と検証：

```bash
env -u PYTHONPATH .venv/bin/python training/prepare_dataset.py
env -u PYTHONPATH .venv/bin/python training/prepare_dataset.py \
  --image-cache datasets/coco_ball --exclude-image-id 321238 \
  --output datasets/coco_ball_clean
env -u PYTHONPATH .venv/bin/python training/check_dataset.py \
  --dataset datasets/coco_ball_clean --samples 8
```

取得済みの正常な画像は再利用する。選択枚数やseedを変える場合は、既存データと混在させないよう `--output datasets/coco_ball_trial` など別の出力先を指定する。検証側も `--dataset` で同じディレクトリを指定する。

CPUで短い学習試験：

```bash
env -u PYTHONPATH MPLCONFIGDIR=/tmp/ball-mpl YOLO_CONFIG_DIR=/tmp/ball-yolo \
  OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 \
  .venv/bin/python training/train.py \
  --data datasets/coco_ball_clean/data.yaml \
  --epochs 1 --batch 4 --imgsz 160 --device cpu --workers 0 \
  --fraction 0.01 --name smoke_cpu_clean
```

同名の実行先が存在する場合、Ultralyticsは末尾に番号を付けた別ディレクトリへ保存する。`--fraction` はtrainだけに適用され、valには適用されない。

GPU環境で全件を使う場合のコマンド例（今回は未実行）：

```bash
python training/train.py --data datasets/coco_ball_clean/data.yaml \
  --epochs 50 --batch 16 --imgsz 640 --device 0
```

回帰テスト：

```bash
env -u PYTHONPATH .venv/bin/python -B -m unittest discover -s tests -v
```

矩形変換、画像寸法照合、不正ラベルと負例、名前が違う同一画像、キャッシュ再利用とID除外、学習引数の反映について6件のテストを実行する。
