from ultralytics import YOLO
import argparse

parser = argparse.ArgumentParser()

parser.add_argument("--epochs", type=int, default=50)
parser.add_argument("--batch", type=int, default=16)
parser.add_argument("--imgsz", type=int, default=640)
parser.add_argument("--device", default="0")

args = parser.parse_args()

model = YOLO("yolo11n.pt")

model.train(
    data="datasets/coco_ball/data.yaml",
    epochs=50,
    imgsz=640,
    batch=16,
    device=0,
    workers=4,
    patience=10,
    seed=42,
    project="runs/train",
    name="ball_yolo11n",
)