import argparse
from pathlib import Path
import subprocess
import sys
from time import perf_counter
import cv2
from ultralytics import YOLO
from ultralytics.engine.results import Results

project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

from src.detection.detector import Detector

parser = argparse.ArgumentParser(description="カメラ映像でボールを検出します")
parser.add_argument("--camera", default="/dev/video0", help="pc、logi、または /dev/videoN")
parser.add_argument("--model",default="yolo11n.pt")
parser.add_argument("--show",action="store_true")
device = parser.parse_args().camera
model_path = parser.parse_args().model
isshow = parser.parse_args().show

if device in ("pc", "logi"):
    setup_script = project_root / "setup_camera.sh"
    resolved = subprocess.run(
        ["bash", str(setup_script), "--resolve", device], stdout=subprocess.PIPE, text=True
    )
    if resolved.returncode:
        raise SystemExit(resolved.returncode)
    device = resolved.stdout.strip()

detector = Detector(device,model_path)

try:
    if not detector.cap.isOpened():
        raise SystemExit("cannot open camera")
    detector.cap.set(cv2.CAP_PROP_FOURCC,cv2.VideoWriter.fourcc(*"MJPG"))
    detector.cap.set(cv2.CAP_PROP_FRAME_WIDTH,640)
    detector.cap.set(cv2.CAP_PROP_FRAME_HEIGHT,480)
    detector.cap.set(cv2.CAP_PROP_FPS,30)
    frames = 0
    started_at = perf_counter()

    while True:
        pose, result = detector.get_pose()
        if pose is not None:
            cx,cy = pose
            print(f"中心({cx:.1f}, {cy:.1f})")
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
    detector.cap.release()
    if isshow:
        cv2.destroyAllWindows()
