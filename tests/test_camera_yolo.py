import cv2
from ultralytics import YOLO

model = YOLO(
    "artifacts/thunder/runs/train/ball_yolo11n/weights/best.pt"
)

cap = cv2.VideoCapture(0, cv2.CAP_V4L2)

cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
cap.set(cv2.CAP_PROP_FPS, 30)

try:
    while True:
        ret, frame = cap.read()

        if not ret:
            print("Capture failed")
            break

        results = model.predict(
            frame,
            imgsz=320,
            conf=0.25,
            device="cpu",
            verbose=False
        )

        annotated = results[0].plot()
        cv2.imshow("Ball Tracking", annotated)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

finally:
    cap.release()
    cv2.destroyAllWindows()