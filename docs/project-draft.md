# AGENTS.md — ball_tracking

COCO学習済みYOLOでボールを検出し、パン・チルト式2軸ジンバルで画像中心に追従させる閉ループシステム。
将来はSO101（ロボットアーム）での物体認識・把持に転用する。

## AIポリシー

書き込みを許可が明記されたプロンプトでない限り、ファイルへの書き込みは行わない。

## 現在の優先事項

1. ローカルPC上で、COCO学習済み `yolo11n.pt` によるボール検出を完成させる（Phase 2）。
2. ジンバル単体制御、検出・追跡・制御の統合を完成させる（Phase 3〜4）。
3. 追加学習（Phase 5〜6）は、上記のベースライン評価で精度不足が確認されてから着手する。

**明示的な指示がない限り、クラウド学習・データセット構築・推論サーバー・WebSocket通信のコードは書かないこと。**

## 技術スタック

- 言語: Python
- 検出: Ultralytics YOLO11n（PyTorch）
- 画像取得: OpenCV
- 追跡: 最近傍法（必要に応じてカルマンフィルタ）
- 制御: P制御 → 必要に応じてPID
- 高速化: OpenVINO / ONNX（実測で効果を確認してから）
- 設定: YAML（`configs/`）
- テスト: pytest

## 実行環境の分離

| 環境 | 用途 | PyTorch | 備考 |
| --- | --- | --- | --- |
| ローカルPC | 推論・追跡・ジンバル制御 | CPU版 | venv、`requirements-local.txt` |
| Thunder Compute | 追加学習・評価・エクスポート | CUDA版 | VS Code Remote SSH、`requirements-cloud.txt` |

- 同じGitリポジトリを使うが、依存は `requirements-local.txt` と `requirements-cloud.txt` で分ける。
- ローカル側は学習済み重みファイルだけあれば動くようにする。`training/` のコードに依存させない。
- `opencv-python` と `opencv-python-headless` を同一環境に混在させない。ローカルは `opencv-python`。
- `fiftyone`、`pycocotools` はローカルに入れない。

## ディレクトリ構成

```
ball_tracking/
├── configs/          # YAML設定（dataset, train, inference, camera, gimbal）
├── datasets/         # Git管理外
├── weights/          # Git管理外（pretrained/, trained/, exported/）
├── training/         # クラウド専用: download, convert, visualize, train, evaluate, export
├── src/
│   ├── detection/detector.py      # モデル読込・推論・検出結果取得
│   ├── tracking/tracker.py        # 対象選択・位置推定・喪失判定・再捕捉
│   ├── control/pid.py             # 汎用PID制御器
│   ├── control/controller.py      # 画像誤差 → ジンバル指令
│   ├── hardware/camera.py         # 画像取得・解像度/FPS設定
│   ├── hardware/gimbal.py         # 機器通信・角度/速度指令・安全制限
│   └── utils/                     # config.py, visualization.py, logger.py
├── scripts/          # 実行入口: run_detection, run_gimbal, run_tracking, benchmark
├── tests/            # test_camera, test_detector, test_gimbal, test_tracker, test_pid
├── firmware/         # ESP32等のマイコン側コード（使う場合のみ）
├── runs/  logs/      # Git管理外
└── docs/
```

必要に応じて各パッケージに `__init__.py` を追加する。

## 設計ルール

- **処理順序は `scripts/run_tracking.py` だけが管理する。** 各モジュールは互いを直接呼び出さない。
- **`detector.py` はハードウェアに依存させない。** カメラ・ジンバルのimportを持たない。
- **モデル形式（.pt / .onnx / OpenVINO）を交換しても、追跡・制御コードは変更不要にする。** detectorの出力形式を固定する。
- **ハードウェア依存は `src/hardware/` に閉じ込める。** モータやマイコンを変えても他モジュールに影響させない。
- **制御（controller）と通信（gimbal）の境界を明確にする。** controllerは指令値を返すだけで、通信しない。
- **パラメータはコードに直書きせず、`configs/*.yaml` から読む。**
- 検出結果にはフレームIDと取得時刻を持たせ、ログに残す。

## クラスID（取り違え注意）

| モデル | sports ball のクラスID |
| --- | --- |
| COCO学習済み80クラスモデル（`yolo11n.pt`） | 32 |
| COCO元アノテーションのカテゴリID | 37 |
| 追加学習したボール専用モデル | 0 |

クラスIDは `configs/inference.yaml` で切り替える。コードに直書きしない。

## 制御仕様

画像サイズ `W × H`、検出矩形中心 `(x_c, y_c)`。画像座標の原点は左上、右・下が正、単位は画素。

正規化誤差（無次元、画像中心で0）:

```
e_x = (x_c - W/2) / (W/2)
e_y = (y_c - H/2) / (H/2)
```

軸ごとのPID:

```
u(t) = Kp*e(t) + Ki*∫e dt + Kd*de/dt
```

- 出力 `u` は角速度指令または角度増分指令。軸ごとの符号・単位は実機で確認するため、設定値として持つ。
- 角速度を角度へ変換する場合は、固定値ではなく**実測した制御周期**を使う。
- まずP制御のみで実装し、I項・D項・平滑化・カルマンフィルタは後から追加できる構造にする。
- 追跡対象は信頼度と前フレーム位置で選ぶ（初期は単一ボール）。

## 安全要件（必ず実装する）

- 角度制限（可動範囲）と速度制限
- 不感帯
- 積分飽和（ワインドアップ）対策
- タイムアウト
- 古いフレームの破棄
- 対象喪失・カメラ停止・通信断のときは指令を停止する
- 緊急停止

## Gitで管理しないもの

データセット、重み（`.pt` `.onnx` `.xml` `.bin` 等）、`runs/`、`logs/`、venv。

## 動作確認用の最小コード（未実行）

```python
from ultralytics import YOLO

# COCO学習済みモデルでボールのみを検出する
model = YOLO("yolo11n.pt")
model.predict(source=0, classes=[32], device="cpu", imgsz=640, conf=0.4, show=True)
```

## 設定ファイルの責務

| ファイル | 内容 |
| --- | --- |
| `dataset.yaml` | データパス、クラス名、分割 |
| `train.yaml` | モデル、学習率、epoch、batch、画像サイズ |
| `inference.yaml` | 重み、入力サイズ、信頼度閾値、クラスID、デバイス |
| `camera.yaml` | カメラID、解像度、FPS |
| `gimbal.yaml` | 軸方向、PIDゲイン、初期角度、可動範囲、最大速度、タイムアウト |

## 未確定事項（推測で決めず、必要なら質問すること）

- ジンバルのサーボ、マイコン、通信方式（シリアルなら `pyserial`）
- PCの実測推論速度
- 使用ボールの種類・距離・照明条件
- 制御の合格閾値

ハードウェアが未確定の間は、`gimbal.py` をインターフェースとダミー（モック）実装で作り、テスト可能にしておく。

## 進捗

- [x] GitHubリポジトリ作成
- [x] フォルダ構成作成
- [x] ローカルPython環境構築
- [ ] COCO学習済みモデルの取得
- [ ] 静止画像による検出
- [ ] カメラ映像による検出
- [ ] 座標取得・FPS計測
- [ ] ジンバルの設計・組み立て、サーボ制御、単体試験、原点・可動範囲設定
- [ ] 追跡対象選択、誤差計算、P制御、統合試験、異常時処理
- [ ] （以降）PID拡張、追加学習、モデル移行・最適化、性能評価

## 将来の追加学習（参考・現時点では実装しない）

- FiftyOneでCOCO 2017から sports ball を含む画像と負例を約1,000枚部分取得、YOLO形式、80/10/10分割。
- 分割間の重複・類似フレームによるデータリークを防ぎ、テスト集合は閾値調整に使わない。
- 初期条件: `yolo11n.pt`、1クラス、50 epochs、batch 16、640×640、optimizer auto、early stopping有効。
- 評価指標: Precision、Recall、mAP@50、mAP@50:95、FPS、遅延、追従誤差、整定時間、再捕捉時間。
