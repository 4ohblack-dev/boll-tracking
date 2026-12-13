from pathlib import Path

from numpy import uint8
from numpy.typing import NDArray
from ultralytics import YOLO
from ultralytics.engine.results import Results


class Detector:
    def __init__(self, model_path: str | Path) -> None:
        self.model = YOLO(model_path, task="detect")

    def detect(
        self, frame: NDArray[uint8]
    ) -> tuple[tuple[float, float] | None, Results]:
        predictions = self.model.predict(
            frame,
            classes=[32],
            device="cpu",
            imgsz=640,
            conf=0.4,
            verbose=False,
        )
        result = next(iter(predictions), None)
        if not isinstance(result, Results):
            raise RuntimeError("YOLOの検出結果を取得できませんでした")

        boxes = result.boxes
        if boxes is None:
            return None, result

        scores = boxes.conf
        coordinates = boxes.xyxy
        if len(scores) == 0:
            return None, result

        best_index = int(scores.argmax().item())
        x1, y1, x2, y2 = coordinates[best_index].tolist()
        center = ((x1 + x2) / 2, (y1 + y2) / 2)
        return center, result
