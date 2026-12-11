
## 開発環境について

requirements-local.txt にROS2やMoveIt関連のパッケージが大量に含まれている。これはボール追跡に不要であり、Raspberry Piなど別環境でのインストール失敗につながる可能性がある。

原因として、localbegin.sh の以下の処理が考えられる。
pip freeze > requirements-local.txt

必要なライブラリの整理と、不要なライブラリのインストール解除、アンインストール
setup_camera.sh が必要とする v4l-utils が一括環境構築に含まれていない。

## カメラパラメタの設定

今のパラメタは仮の値なので、設定が必要

## gimbalとyoloの統合

## detectorの独立性

Detectorの独立性
現在の Detector は初期化時にカメラを生成し、推論を実行する際にも自身でフレームを取得している。

これでは、USBカメラからPicamera2に変更する場合や、録画映像・静止画を入力する場合の拡張性が低くなる。