#!/usr/bin/env bash
set -euo pipefail

usage() {
    printf '%s\n' '使い方: bash setup_camera.sh [pc|logi|/dev/videoN [幅 [高さ [形式 [FPS]]]]]' \
        '既定値: /dev/video0 640 480 MJPG 30' \
        '映像デバイスの表示: bash setup_camera.sh --resolve pc|logi'
}

resolve_camera() {
    local name_file name node formats
    for name_file in /sys/class/video4linux/video*/name; do
        [[ -r $name_file ]] || continue
        name=$(<"$name_file")
        case "$1:${name,,}" in
            pc:*hp\ true\ vision*|logi:*c270*) ;;
            *) continue ;;
        esac
        node=${name_file%/name}
        node=/dev/${node##*/}
        [[ -c $node ]] || continue
        formats=$(v4l2-ctl -d "$node" --list-formats-ext 2>/dev/null) || continue
        if [[ $formats == *'Type: Video Capture'* ]]; then
            printf '%s\n' "$node"
            return 0
        fi
    done
    printf '%s の映像デバイスを開けません。USB接続と /dev/video* の読み書き権限を確認してください。\n' "$1" >&2
    return 1
}

case ${1:-} in
    -h|--help)
        usage
        exit 0
        ;;
esac

if (( $# > 5 )); then
    usage >&2
    exit 2
fi

device=${1:-/dev/video0}
width=${2:-640}
height=${3:-480}
format=${4:-MJPG}
fps=${5:-30}

if ! command -v v4l2-ctl >/dev/null; then
    printf '%s\n' 'v4l2-ctl がありません。sudo apt install v4l-utils でインストールしてください。' >&2
    exit 1
fi

if [[ $device == --resolve ]]; then
    if [[ $# != 2 || ( $2 != pc && $2 != logi ) ]]; then
        usage >&2
        exit 2
    fi
    resolve_camera "$2"
    exit
fi

printf '\n%s\n' '現在のユーザーのグループ'
groups=$(id -nG)
printf '%s\n' "$groups"

printf '\n%s\n' 'カメラ一覧'
v4l2-ctl --list-devices || true

case $device in
    pc|logi) device=$(resolve_camera "$device") ;;
esac

if [[ ! -c $device ]]; then
    printf '映像デバイス %s が見つかりません。WSL への USB 接続とデバイス番号を確認してください。\n' "$device" >&2
    exit 1
fi

printf '\n%s\n' '選択したデバイスと権限'
ls -l -- "$device"
if [[ ! -r $device || ! -w $device ]]; then
    printf '%s を読み書きできません。\n' "$device" >&2
    if [[ $(stat -c %G -- "$device") == video && " $groups " != *' video '* ]]; then
        printf '%s\n' 'sudo usermod -aG video "$USER" を実行し、newgrp video で開いたシェルで再試行してください。' >&2
    fi
    exit 1
fi

printf '\n%s\n' '対応する形式・解像度・FPS'
v4l2-ctl -d "$device" --list-formats-ext

printf '\n%s\n' 'カメラの設定項目'
v4l2-ctl -d "$device" --list-ctrls-menus

printf '\n%s に %s %sx%s / %s FPS を設定し、10フレーム取得します。\n' "$device" "$format" "$width" "$height" "$fps"
if timeout 15s v4l2-ctl -d "$device" \
    --set-fmt-video="width=$width,height=$height,pixelformat=$format" \
    --set-parm="$fps" \
    --stream-mmap --stream-count=10 --stream-to=/dev/null --verbose; then
    printf '\n%s\n' 'フレーム取得に成功しました。'
else
    status=$?
    if (( status == 124 )); then
        printf '%s\n' '15秒でタイムアウトしました。対応一覧にある低い解像度や別の形式で再試行してください。' >&2
    else
        printf 'カメラ設定またはフレーム取得に失敗しました（終了コード %s）。\n' "$status" >&2
    fi
    exit "$status"
fi
