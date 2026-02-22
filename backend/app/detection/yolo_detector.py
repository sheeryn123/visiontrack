"""YOLOv8 detector wrapper: model loading, inference, NMS, and class filtering.

Provides a clean interface over the ultralytics YOLO model, with configurable
confidence thresholds, IoU thresholds, and class filtering.
"""

import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)

# COCO class names (80 classes)
COCO_CLASSES = {
    0: "person", 1: "bicycle", 2: "car", 3: "motorcycle", 4: "airplane",
    5: "bus", 6: "train", 7: "truck", 8: "boat", 9: "traffic light",
    10: "fire hydrant", 11: "stop sign", 12: "parking meter", 13: "bench",
    14: "bird", 15: "cat", 16: "dog", 17: "horse", 18: "sheep", 19: "cow",
    20: "elephant", 21: "bear", 22: "zebra", 23: "giraffe", 24: "backpack",
    25: "umbrella", 26: "handbag", 27: "tie", 28: "suitcase", 29: "frisbee",
    30: "skis", 31: "snowboard", 32: "sports ball", 33: "kite", 34: "baseball bat",
    35: "baseball glove", 36: "skateboard", 37: "surfboard", 38: "tennis racket",
    39: "bottle", 40: "wine glass", 41: "cup", 42: "fork", 43: "knife",
    44: "spoon", 45: "bowl", 46: "banana", 47: "apple", 48: "sandwich",
    49: "orange", 50: "broccoli", 51: "carrot", 52: "hot dog", 53: "pizza",
    54: "donut", 55: "cake", 56: "chair", 57: "couch", 58: "potted plant",
    59: "bed", 60: "dining table", 61: "toilet", 62: "tv", 63: "laptop",
    64: "mouse", 65: "remote", 66: "keyboard", 67: "cell phone", 68: "microwave",
    69: "oven", 70: "toaster", 71: "sink", 72: "refrigerator", 73: "book",
    74: "clock", 75: "vase", 76: "scissors", 77: "teddy bear", 78: "hair drier",
    79: "toothbrush",
}

# Reverse mapping: name -> id
COCO_NAME_TO_ID = {v: k for k, v in COCO_CLASSES.items()}

# Semantic groups for convenience filtering
CLASS_GROUPS = {
    "persons": [0],
    "vehicles": [1, 2, 3, 4, 5, 6, 7, 8],
    "animals": [14, 15, 16, 17, 18, 19, 20, 21, 22, 23],
    "furniture": [13, 56, 57, 59, 60],
    "electronics": [62, 63, 64, 65, 66, 67],
}


@dataclass
class Detection:
    """A single object detection result."""
    bbox: Tuple[float, float, float, float]  # (x1, y1, x2, y2) pixel coords
    confidence: float
    class_id: int
    class_name: str

    @property
    def center(self) -> Tuple[float, float]:
        return (
            (self.bbox[0] + self.bbox[2]) / 2.0,
            (self.bbox[1] + self.bbox[3]) / 2.0,
        )

    @property
    def width(self) -> float:
        return max(0.0, self.bbox[2] - self.bbox[0])

    @property
    def height(self) -> float:
        return max(0.0, self.bbox[3] - self.bbox[1])

    @property
    def area(self) -> float:
        return self.width * self.height

    def to_tlwh(self) -> Tuple[float, float, float, float]:
        """Convert to (top_left_x, top_left_y, width, height) format."""
        return (self.bbox[0], self.bbox[1], self.width, self.height)

    def to_xyah(self) -> Tuple[float, float, float, float]:
        """Convert to (center_x, center_y, aspect_ratio, height) for Kalman filter."""
        cx, cy = self.center
        h = self.height
        a = self.width / max(h, 1e-6)
        return (cx, cy, a, h)


@dataclass
class DetectorConfig:
    """Configuration for the YOLO detector."""
    model_path: str = "yolov8n.pt"
    confidence_threshold: float = 0.5
    iou_threshold: float = 0.45
    device: str = "cpu"
    half_precision: bool = False
    max_detections: int = 300
    target_classes: Optional[List[str]] = None
    agnostic_nms: bool = False
    img_size: int = 640


class YOLODetector:
    """YOLOv8 object detection wrapper.

    Handles model loading, inference, non-maximum suppression, and
    optional class filtering. Thread-safe for inference.
    """

    def __init__(self, config: Optional[DetectorConfig] = None):
        self._config = config or DetectorConfig()
        self._model = None
        self._class_filter: Optional[List[int]] = None
        self._inference_count: int = 0
        self._total_inference_time: float = 0.0

        if self._config.target_classes:
            self._build_class_filter()

    def _build_class_filter(self) -> None:
        """Resolve target class names/groups to class IDs."""
        class_ids = set()
        for name in self._config.target_classes:
            lower = name.lower()
            if lower in CLASS_GROUPS:
                class_ids.update(CLASS_GROUPS[lower])
            elif lower in COCO_NAME_TO_ID:
                class_ids.add(COCO_NAME_TO_ID[lower])
            else:
                logger.warning("Unknown class name or group: %s", name)
        self._class_filter = sorted(class_ids) if class_ids else None

    def load(self) -> None:
        """Load the YOLOv8 model from disk."""
        try:
            from ultralytics import YOLO

            model_path = Path(self._config.model_path)
            logger.info("Loading YOLOv8 model from %s on device=%s", model_path, self._config.device)

            self._model = YOLO(str(model_path))

            if self._config.half_precision and self._config.device != "cpu":
                self._model.half()

            # Warm-up with a dummy image
            dummy = np.zeros((self._config.img_size, self._config.img_size, 3), dtype=np.uint8)
            self._model.predict(
                dummy,
                conf=self._config.confidence_threshold,
                device=self._config.device,
                verbose=False,
            )

            logger.info("YOLOv8 model loaded and warmed up successfully")
        except Exception as e:
            logger.error("Failed to load YOLOv8 model: %s", e)
            raise

    def detect(self, frame: np.ndarray) -> List[Detection]:
        """Run object detection on a single BGR frame.

        Parameters
        ----------
        frame : np.ndarray
            Input image in BGR format (H, W, C).

        Returns
        -------
        List of Detection objects sorted by confidence (descending).
        """
        if self._model is None:
            raise RuntimeError("Model not loaded. Call load() first.")

        start_time = time.time()

        results = self._model.predict(
            frame,
            conf=self._config.confidence_threshold,
            iou=self._config.iou_threshold,
            device=self._config.device,
            max_det=self._config.max_detections,
            agnostic_nms=self._config.agnostic_nms,
            classes=self._class_filter,
            verbose=False,
        )

        detections = self._parse_results(results)

        elapsed = time.time() - start_time
        self._inference_count += 1
        self._total_inference_time += elapsed

        if self._inference_count % 100 == 0:
            avg_ms = (self._total_inference_time / self._inference_count) * 1000
            logger.debug(
                "YOLO avg inference: %.1fms (%d frames)", avg_ms, self._inference_count
            )

        return detections

    def detect_batch(self, frames: List[np.ndarray]) -> List[List[Detection]]:
        """Run detection on a batch of frames.

        Parameters
        ----------
        frames : list of np.ndarray
            Batch of BGR images.

        Returns
        -------
        List of detection lists, one per input frame.
        """
        if self._model is None:
            raise RuntimeError("Model not loaded. Call load() first.")

        results = self._model.predict(
            frames,
            conf=self._config.confidence_threshold,
            iou=self._config.iou_threshold,
            device=self._config.device,
            max_det=self._config.max_detections,
            agnostic_nms=self._config.agnostic_nms,
            classes=self._class_filter,
            verbose=False,
        )

        batch_detections = []
        for result in results:
            batch_detections.append(self._parse_single_result(result))
        return batch_detections

    def _parse_results(self, results) -> List[Detection]:
        """Parse ultralytics results into Detection objects."""
        if not results or len(results) == 0:
            return []
        return self._parse_single_result(results[0])

    def _parse_single_result(self, result) -> List[Detection]:
        """Parse a single ultralytics result object."""
        detections: List[Detection] = []

        if result.boxes is None or len(result.boxes) == 0:
            return detections

        boxes = result.boxes
        for i in range(len(boxes)):
            xyxy = boxes.xyxy[i].cpu().numpy()
            conf = float(boxes.conf[i].cpu().numpy())
            cls_id = int(boxes.cls[i].cpu().numpy())
            cls_name = COCO_CLASSES.get(cls_id, f"class_{cls_id}")

            detection = Detection(
                bbox=(float(xyxy[0]), float(xyxy[1]), float(xyxy[2]), float(xyxy[3])),
                confidence=conf,
                class_id=cls_id,
                class_name=cls_name,
            )
            detections.append(detection)

        # Sort by confidence descending
        detections.sort(key=lambda d: d.confidence, reverse=True)
        return detections

    @property
    def avg_inference_ms(self) -> float:
        if self._inference_count == 0:
            return 0.0
        return (self._total_inference_time / self._inference_count) * 1000.0

    def set_confidence_threshold(self, threshold: float) -> None:
        self._config.confidence_threshold = max(0.01, min(1.0, threshold))

    def set_iou_threshold(self, threshold: float) -> None:
        self._config.iou_threshold = max(0.01, min(1.0, threshold))

    def set_target_classes(self, classes: Optional[List[str]]) -> None:
        self._config.target_classes = classes
        if classes:
            self._build_class_filter()
        else:
            self._class_filter = None
