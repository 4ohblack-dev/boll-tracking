import cv2
from ultralytics import YOLO
from ultralytics.engine.results import Results

class Detector:
    def __init__(self,camera,model_path) -> None:
        self.model = YOLO(model_path,task="detect")
        self.cap = cv2.VideoCapture(camera,cv2.CAP_V4L2)
        if not self.cap.isOpened():
            raise SystemExit("cannot open camera")

        self.cap.set(cv2.CAP_PROP_FOURCC,cv2.VideoWriter.fourcc(*"MJPG"))
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH,640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT,480)
        self.cap.set(cv2.CAP_PROP_FPS,30)

    def get_pose(self):
        ok,frame = self.cap.read()
        if not ok:
            raise SystemExit("cannot get frame from camera")
        predictions = self.model.predict(
            frame,classes=[32],device="cpu",imgsz=640,conf=0.4,verbose=False,
        )
        result = next(iter(predictions),None)
        if not isinstance(result, Results):
            raise RuntimeError("YOLOの検出結果を取得できませんでした")

        boxes = result.boxes
        if boxes is None or len(boxes)==0:
            return None,result
        best_index = int(boxes.conf.argmax().item())
        x1,y1,x2,y2 = boxes.xyxy[best_index].tolist()
        pose = ((x1 + x2)/2 , (y1 + y2)/2)
        return pose , result
    
    def get_direction(self):
        pass
    def to_gimbal(self):
        pass