from ultralytics import YOLO
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description="Train a single-class ball detector")
    parser.add_argument("--data", type=Path, default=ROOT / "datasets/coco_ball/data.yaml")
    parser.add_argument("--model", default=str(ROOT / "yolo11n.pt"))
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--device", default="0")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--fraction", type=float, default=1.0,
                        help="Fraction of training images; validation uses the full split")
    parser.add_argument("--project", type=Path, default=ROOT / "runs/train")
    parser.add_argument("--name", default="ball_yolo11n")
    args = parser.parse_args()
    if min(args.epochs, args.batch, args.imgsz) <= 0:
        parser.error("epochs, batch and imgsz must be positive")
    if args.workers < 0 or not 0 < args.fraction <= 1:
        parser.error("workers must be nonnegative and fraction must be in (0, 1]")
    if not args.data.is_file():
        parser.error(f"Dataset YAML not found: {args.data}")

    model = YOLO(args.model)
    model.train(
        data=str(args.data.resolve()),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        workers=args.workers,
        fraction=args.fraction,
        patience=10,
        seed=42,
        project=str(args.project.resolve()),
        name=args.name,
    )


if __name__ == "__main__":
    main()
