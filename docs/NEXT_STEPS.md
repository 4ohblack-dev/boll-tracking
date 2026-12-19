# Boll Tracking: 残作業・実装引き継ぎ
更新: 2026-12-19 夜（JST）

## 目的と範囲
12/20までの目標は、COCOから作ったボール専用データセットでYOLO11nを転移学習し、Raspberry Pi 5 + Camera Module V2 + パン・チルトジンバルでボールを追従させること。今回は既存Ultralytics API/CLIを使用する。ネットワーク、重み移植、損失関数、学習ループ、マスク/セグメンテーションの自作は別の学習プロジェクトに分離し、この期限の必須作業にしない。

## 12/19 夜の進捗：PCで本学習モデルのリアルタイム検出成功
- [x] Thunder Computeの本学習runから `artifacts/thunder/runs/train/ball_yolo11n/weights/best.pt` をローカルに回収し、YOLO11nの読み込みを確認（smoke testの重みと区別）。
- [x] WSL2のCPU環境（Ultralytics 8.4.233、Python 3.14.4、torch 2.15.0+cpu）でUSB接続のPCカメラを利用。最初は /dev/video* がなく、認識後も通常の取得では緑一色・検出なしだった。YOLOを介さないOpenCV撮影でも同現象を再現。
- [x] V4L2でMJPG/YUYV対応を確認。MJPG、640×480、30 FPSを明示し、OpenCVで正常な画像を取得。直接撮影の一部に映像乱れがあったため、長時間の安定性は未確認。
- [x] OpenCVとUltralytics Python APIによる本学習モデルのリアルタイムボール検出がユーザーの実行報告で成功。入力imgsz=320、conf=0.25、device=cpuのテスト例を使用。実測処理FPS、定量精度、COCOベースライン比較は未確認。カメラの公称30 FPSを推論FPSと混同しない。
- [ ] 既存Detectorへのモデル切替・カメラフォーマット設定の統合、Piへの配備、Pi Camera V2の取得、ジンバル校正、P制御、実機追従は引き続き残作業。ローカルのテストコード自体のcommit/pushは未確認。

### 再現用の最小テスト例（リポジトリルート）
`predict source=0` で映像が乱れる場合は、V4L2の設定を明示した下記構成で試す。実機画像・学習重みは公開リポジトリに含めない。

```python
import cv2
from ultralytics import YOLO

model = YOLO("artifacts/thunder/runs/train/ball_yolo11n/weights/best.pt")
cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
try:
    if not cap.isOpened():
        raise RuntimeError("Camera open failed")
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 30)
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        result = model.predict(frame, imgsz=320, conf=0.25,
                               device="cpu", verbose=False)[0]
        cv2.imshow("Ball Tracking", result.plot())
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
finally:
    cap.release()
    cv2.destroyAllWindows()
```

### 次に着手する作業
1. 同じ画像・動画でCOCO事前学習モデル (sports ball=32) と専用モデル (0) を簡易比較し、精度と処理FPSを記録する。
2. Raspberry Pi 5で使用するカメラの連続取得を検証し、専用重みを配備して推論を確認する。
3. 既存Detector/Cameraへ設定を統合し、検出中心の出力、Tracker/Controllerのdry-run、ジンバル校正とP制御を実装・検証する。
4. 実機追従と安全停止を確認し、最終結果を記録する。期限内はNCNNやPID追加項より追従完成を優先。

以下の既存手順は開発時の設計・再現用として残す。進捗判定は上記の最新報告を優先する。

## 現状（根拠：更新前の調査スナップショット）
調査時の main: `ae7d27cea8f35e8b7c2adc82465a66ee015504f5` (add lib)。
- [x] CPU環境の起動・データセット生成（ローカル実行報告）。`training/prepare_dataset.py` はsports ballを抽出し、YOLOクラス0に変換する。ボールのない画像も既定20%比率で追加する。
- [x] CPU smoke test: YOLO11n、1 epoch、320px、batch 4、fraction 0.01。51 train / 199 val、best.pt / last.pt 各5.5 MBの保存と検証まで成功。mAP50=0.0204、mAP50-95=0.00342は試験結果であり、完成モデルの精度ではない。
- [ ] `training/check_dataset.py` による全件検証とプレビューの目視確認は未確認。
- [x] `setup.sh` はlocal/cloudモード、`raspybegin.sh` はGPIO関連環境を用意する。cloud/Piでの実行成功は未確認。
- [x] `src/detection/detector.py` はフレーム入力と中心座標出力を備え、`src/hardware/camera.py` のUSB/V4L2カメラ取得から分離済み。`scripts/yolo-test.py` でPC/Logitechカメラ検出とFPS測定が可能。ただしモデル切替に未対応（後述）。
- [x] `src/hardware/gimbal.py` はAngularServo + LGPIOFactory、角度制限とcloseを用意。`scripts/calib_gimbal.py` は片軸+5度の確認用。
- [ ] Pi Camera V2/CSI対応、カメラ校正、追従制御、統合試験は未確認/未実装。取得した `src/tracking/tracker.py` と `src/control/controller.py` は空。統合の候補 `scripts/run_tracking.py` は取得できなかった。
- [x] GPU本学習モデルの重み回収・PC上のリアルタイム検出成功（12/19夜の報告）。
- [ ] 性能比較、モデル変換、実機上の一連の動作は未確認。

## 優先度・日程（提案）
| 優先 | 作業 | 環境 | 目安 | 完了判定 |
|---|---|---|---|---|
| P0 | 全件データ検証、GPU環境準備・GPU試験 | PC/Thunder Compute | 45〜90分 | PASS、CUDA演算、GPU smoke test成功 |
| P0 | 本学習・評価・成果物回収 | Thunder Compute | GPU依存、計測して見積もる | best/last/評価ログをローカルに保存 |
| P0 | DetectorのクラスID切替・カメラ入力 | PC/Pi | 60〜120分 | COCOモデルと専用モデル双方のデモ |
| P0 | ジンバル校正・P追従・統合 | Pi | 90〜180分 | 安全停止を含む実機追従 |
| P1 | NCNN比較、速度/精度改善 | Pi/PC | 30〜90分 | 実測値で採用形式を判断 |
学習待ちの間にDetector、カメラ、ジンバル、追従を並行で進める。12/19はGPU学習開始と各単体検証、12/20はモデル回収・評価と統合。時間は暫定。遅延時はNCNNやPIDのD/I項を後回しにし、元のCOCOモデルでも追従を成立させる（再学習モデルでの動作確認は別途必須）。

## 1. データセット検証（PC）
リポジトリルート、既存の動作する仮想環境で実行する。すでに作成済みのデータセットを再ダウンロードしない。
```bash
source .venv/bin/activate
cat datasets/coco_ball/data.yaml
du -sh datasets/coco_ball
python training/check_dataset.py --dataset datasets/coco_ball --samples 15
```
- PASSを確認し、`runs/dataset_check/{train,val}/` の矩形、空ラベルの陰性画像、小さいボールを目視確認する。
- `data.yaml` はtrain: images/train、val: images/val、namesの0: sports ball。クラウドへの移動後にパス解決を確認する。必要時にはその環境の絶対パスをpathに設定する。
- 再生成が必要な場合だけ、COCO instances JSONを用意して `python training/prepare_dataset.py --help` の引数に従う。既存選択と異なる条件では新規出力先を使用する。
- データセット、重み、ログ、秘密情報をGitHubへ追加しない（公開リポジトリ）。

## 2. Thunder ComputeでGPU学習
新規GPUインスタンスにリポジトリをクローンし、SSH情報を用いて検証済み`datasets/coco_ball/`を転送する（例: rsync -av、末尾スラッシュに注意）。PCの.venvやCPU版torchのlockは流用しない。リポジトリルートで次を実行する。
```bash
nvidia-smi
python3 --version
# 例。実際のGPUドライバと利用可能なPyTorch wheelに合うCUDAタグを選ぶ。
bash setup.sh cloud cu126
source .venv/bin/activate
python -c 'import torch; assert torch.cuda.is_available(); print(torch.__version__, torch.cuda.get_device_name(0))'
python training/check_dataset.py --dataset datasets/coco_ball --samples 0
```
既存setup.shのcloudモードはPython 3.11〜3.13対応。OpenCV依存関係競合等でsetupが失敗する場合はエラーを解消し、pip checkとCUDA演算に成功してから進める。特にlocal GPUなし環境で成功したことは、cloud環境の成功を保証しない。

GPU smoke test:
```bash
yolo detect train model=yolo11n.pt data=datasets/coco_ball/data.yaml epochs=1 imgsz=320 batch=4 fraction=0.01 device=0 workers=2 project="$PWD/runs/train" name=gpu_smoke_test seed=42
```
成功後、元のCOCO学習済み重みから本学習（smoke test重みからの継続ではない）。
```bash
yolo detect train model=yolo11n.pt data=datasets/coco_ball/data.yaml epochs=50 imgsz=640 batch=16 fraction=1.0 device=0 workers=4 patience=10 seed=42 project="$PWD/runs/train" name=ball_yolo11n
```
VRAM不足時はbatchを8/4等に下げる。初回epochの時間・VRAMを確認し、期限や費用に応じてepochsを調整する。途中保存からの再開可否はlast.ptを使って検証する。
注意: 現状の `training/train.py` はargparseで取得したargsをmodel.trainに渡さず、epochs等が固定値。CLIならこの問題を回避できる。後でスクリプトを使うならargsを実際の呼び出しに反映し、data/model/fraction/seed/project/name等も設定可能にする。

## 3. 評価・成果物回収
実際に表示されたsave_dirを使用する（同名runがあれば自動で連番になる）。
```bash
# 例: 初回のball_yolo11n
RUN="$PWD/runs/train/ball_yolo11n"
yolo detect val model="$RUN/weights/best.pt" data=datasets/coco_ball/data.yaml imgsz=640 device=0
```
- precision / recall / mAP50 / mAP50-95、学習曲線、val予測画像、偽陽性・見逃し（小さいボール、遮蔽、陰性画像）を記録する。
- 元のCOCOモデルと専用モデルは同じ未学習の実機動画/画像で比較し、検出率・誤検出・遅延を記録する。COCOモデルのsports ballはID32、専用モデルはID0なので、COCOモデルを専用ラベル（ID0）のまま同一val CLIで評価して比較しない。定量比較する場合は予測ラベルを明示的に対応付ける。
- 実機の撮影条件を含め評価し、再学習モデルが必ず改善するとは仮定しない。
- run一式（best.pt、last.pt、args.yaml、results.csv、グラフ、環境情報）を回収する。ファイルサイズと読み込みを確認し、必要ならsha256sumを照合。取得を確認してからGPUインスタンスを停止/削除する。

## 4. Detectorの修正・モデル配備（学習と並行）
対象: `src/detection/detector.py`、`scripts/yolo-test.py`。
現在はmodel.predictの `classes=[32]`、device=cpu、imgsz=640、conf=0.4 が固定。専用モデルのクラスIDは0なので、現状のままbest.ptへ切替えると検出がフィルタで除外される。
- モデルのnamesからsports ballのIDを解決する（またはconfig/CLIで明示指定して存在を検証）。COCO=32、専用=0、対象名なしは明示エラー。モデルパスとimgsz/conf/deviceは設定可能にする。
- `detect(frame)` の中心座標/Results返却を維持し、画像サイズ・confidence・bboxも統合側で扱えるようにする。未検出はNone、空画像は異常として扱う。
- 元モデルを使う既存のPCカメラテストを退行させない。モデル切替後に下記で確認する。
```bash
python scripts/yolo-test.py --camera pc --model yolo11n.pt --show
# weights/に回収した重みを配置してから
python scripts/yolo-test.py --camera pc --model weights/ball_best.pt --show
```
logiにも対応。GUIがなければ--showを外す。成功条件: 両モデルで対象の中心が出力され、対象がないときは誤った制御指令が発生しない。
NCNNは任意の最適化。比較時の入力サイズを揃え、出力ディレクトリ全体を転送する。
```bash
yolo export model=weights/ball_best.pt format=ncnn imgsz=320
```
Piではまず.ptの動作確認を行い、NCNN形式（出力されたモデルディレクトリ）と比べる。320/640の小物体精度および実測FPS・遅延のトレードオフで選ぶ。

## 5. Raspberry Pi 5カメラ・ジンバル単体試験
Pi OS/Python/パッケージ対応を確認してから `bash raspybegin.sh` を利用し、`.venv`を有効化する。Camera Module V2はCSI/libcameraなので既存Cameraクラス（USB/V4L2固定）だけでは対応済みとみなさない。
```bash
rpicam-hello --list-cameras
rpicam-hello -n -t 3000
# Picamera2が未導入で、対応するRaspberry Pi OSの場合
sudo apt install -y python3-picamera2
source .venv/bin/activate
python -c 'from picamera2 import Picamera2; print("Picamera2 OK")'
```
- `src/hardware/camera.py` にPiCamera用クラス/バックエンドを追加。既存USBのread/release互換インターフェースを維持する。実際のフレームサイズ・色順（BGR）・タイムスタンプを確認する。640x480を初期値にし、解像度/FPSを測定する。終了時にカメラを解放。
- `configs/camera.yaml` のfx,fyは全プロファイルで100という仮値。初期追従は正規化画像誤差で実行し、角度換算が必要なら使用解像度でfx,fy,cx,cyを校正する。
- ジンバルは `configs/gimbal.yaml` と配線・サーボ仕様・電源を照合する。別プロジェクトのGPIO設定は流用しない。現設定ではpan/tiltの方向はnullで、Gimbalクラスもdirectionを使用していないため、実機で両軸の符号と機械的可動域を確認しconfigへ反映する。
- 機構を干渉させない状態、サーボに適した電源と共通GND、すぐに停止できる状態で小角度の単体試験を行う。
```bash
python -m scripts.calib_gimbal
```
指令角と動作方向、初期角、可動域を記録する。

## 6. 追従制御の実装（P0）
既存のCamera、Detector、Gimbalを再利用する。提案構成は `src/tracking/tracker.py`（ターゲット選択/未検出処理）、`src/control/controller.py`（制御）、`scripts/run_tracking.py`（統合入口、新規実装）。既存APIを維持し、各層を分離する。
- Camera → Detector → Tracker → Controller → Gimbal の順に統合する。
- 最初はP制御（位置誤差に比例した角速度指令）。画像幅W、高さH、検出中心u,vから ex=(u-W/2)/(W/2), ey=(v-H/2)/(H/2)。
- 毎周期の単調時計からdtを求め、theta_next=clamp(theta + direction * Kp * e * dt)。Kpの単位はdeg/s、最大角速度・実機角度範囲・dt上限を設定する。方向は軸ごとの校正結果。
- デッドゾーン、信頼度しきい値、未検出/フレーム異常時の停止（新規角度更新なし）、連続検出での再開、複数候補時のターゲット切替抑制を設ける。初回は一定ターゲットの維持を優先。
- GPIO出力なしのdry-run（中心、正規化誤差、dt、指令角、処理FPSを記録）で符号と停止処理を確認し、小ゲインから実機へ。Ctrl+C/例外/カメラ切断時もfinallyでリソース解放し、実機で定めた安全停止状態へ移行する。
- Pで不十分ならD/Iを個別に追加して比較する。Iには飽和対策と未検出時のリセットが必要。高FPS化・精密PID調整は必須完了後。

## 7. 受入検証
- [ ] 元COCO重み、ボール専用重みで同じカメラ入力から検出できる（ID切替を確認）。
- [ ] カメラV2の連続取得、実機FPS、推論時間、ループ遅延を記録。
- [ ] 静止・低速移動ボールをパン/チルト双方で追い、画面中心へ向かう。
- [ ] 目安として中心誤差が画像半幅/半高の10%以内に収束する（暫定、実機で調整）。振動・遅延・誤検出を観察し試験条件を記録。
- [ ] 対象消失、画面端、複数ボール、カメラ異常、Ctrl+C、角度上限で安全に動作/停止。
- [ ] 連続動作の動画、重み/設定、実行コマンド、結果を保存。再起動・再実行で同じ手順を再現。
- [ ] GitHubに小さなコード変更/設定例/手順だけをコミットする。大容量データ、モデル成果物、個人情報、接続情報は除外する。

この文書は残作業の設計/手順であり、実装や実機検証そのものを完了したことを意味しない。

## 参考（実装コマンド）
- [Ultralytics Train](https://docs.ultralytics.com/modes/train)
- [Ultralytics Val](https://docs.ultralytics.com/modes/val)
- [NCNN integration](https://docs.ultralytics.com/integrations/ncnn)
- [Raspberry Pi Camera software](https://www.raspberrypi.com/documentation/accessories/camera-software.html)
