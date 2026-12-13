import argparse
from pathlib import Path
import subprocess
import sys
from time import perf_counter
import cv2

project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

from src.detection.detector import Detector
from src.hardware.camera import Camera

parser = argparse.ArgumentParser(description="カメラ映像でボールを検出します")
parser.add_argument("--camera", choices=("pc", "logi"), default="pc")
parser.add_argument("--model",default="yolo11n.pt")
parser.add_argument("--show",action="store_true")
args = parser.parse_args()

camera_name = args.camera
setup_script = project_root / "setup_camera.sh"
resolved = subprocess.run(
    ["bash", str(setup_script), "--resolve", camera_name], stdout=subprocess.PIPE, text=True
)
if resolved.returncode:
    raise SystemExit(resolved.returncode)
device = resolved.stdout.strip()

detector = Detector(args.model)
camera = Camera(device)
isshow = args.show

try:
    frames = 0
    started_at = perf_counter()

    while True:
        ok, frame = camera.read()
        if not ok or frame is None:
            raise SystemExit("カメラからフレームを取得できませんでした")

        pose, result = detector.detect(frame)
        if pose is not None:
            u,v = pose
            print(f"中心({u:.1f}, {v:.1f})")
        if isshow:
            cv2.imshow("phase2", result.plot())
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

        frames += 1
        now = perf_counter()
        elapsed = now - started_at

        if elapsed >= 1.0:
            print(f"ライブ実測FPS: {frames / elapsed:.1f}")
            frames = 0
            started_at = now

finally:
    camera.release()
    if isshow:
        cv2.destroyAllWindows()
