import cv2
from ultralytics import YOLO
from ultralytics.engine.results import Results
from src.hardware.camera import Camera
from pathlib import Path
import yaml
from math import atan2, degrees, hypot

class Detector:
    def __init__(self,device,model_path,*,camera_name) -> None:
        cam_config_path = Path(__file__).resolve().parents[2] / "configs" / "camera.yaml"
        with cam_config_path.open(encoding="utf-8") as f:
            profiles = yaml.safe_load(f)
            if camera_name not in profiles:
                raise ValueError(f"camera.yaml に {camera_name!r} の設定がありません")
        profile = profiles[camera_name]
        self.fx = float(profile["fx"])
        self.fy = float(profile["fy"])
        self.model = YOLO(model_path,task="detect")
        self.cam = Camera(device)

    def get_pose(self):
        ok,frame = self.cam.read()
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
    
    def get_direction(self,pose,frame_shape):
        if self.fx<=0 or self.fy<=0 or pose is None:
            return None
        height,width = frame_shape[:2]
        cx = (width-1)/2
        cy = (height-1)/2
        u,v = pose
        rx = (u-cx)/self.fx
        ry = (v-cy)/self.fy
        return rx,ry

    def to_gimbal(self,direction: tuple[float,float]| None,*,pan_dir,tilt_dir):
        if direction is None:
            return None

        rx,ry = direction
        pan_delta = pan_dir*degrees(atan2(rx,1.0))
        tilt_delta = tilt_dir*degrees(atan2(ry,hypot(rx,1.0)))
        return pan_delta,tilt_delta