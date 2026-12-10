import argparse
from pathlib import Path
import subprocess
from time import perf_counter

import cv2
from ultralytics import YOLO
from ultralytics.engine.results import Results

parser = argparse.ArgumentParser(description="カメラ映像でボールを検出します")
parser.add_argument("--camera", default="/dev/video0", help="pc、logi、または /dev/videoN")
device = parser.parse_args().camera
if device in ("pc", "logi"):
    setup_script = Path(__file__).resolve().parents[1] / "setup_camera.sh"
    resolved = subprocess.run(
        ["bash", str(setup_script), "--resolve", device], stdout=subprocess.PIPE, text=True
    )
    if resolved.returncode:
        raise SystemExit(resolved.returncode)
    device = resolved.stdout.strip()

model = YOLO("yolo11n.pt")
print(f"カメラ: {device}")
cap = cv2.VideoCapture(device, cv2.CAP_V4L2)

try:
    if not cap.isOpened():
        raise SystemExit("cannot open camera")
    cap.set(cv2.CAP_PROP_FOURCC,cv2.VideoWriter.fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT,480)
    cap.set(cv2.CAP_PROP_FPS,30)
    frames = 0
    started_at = perf_counter()

    while True:
        ok,frame= cap.read()
        if not ok:
            raise SystemExit("cannot get frame from camera")
        predictions = model.predict(
            frame,classes=[32],device="cpu",imgsz=640,conf=0.4,verbose=False,
        )

        result = next(iter(predictions),None)
        if not isinstance(result, Results):
            raise RuntimeError("YOLOの検出結果を取得できませんでした")

        boxes = result.boxes
        if boxes is not None:
            for box in boxes:
                x1,y1,x2,y2 = box.xyxy[0].tolist()
                cx = (x1+x2)/2
                cy = (y1+y2)/2
                print(f"中心({cx:.1f},{cy:.1f})")
        cv2.imshow("phase2",result.plot())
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
    cap.release()
    cv2.destroyAllWindows()
