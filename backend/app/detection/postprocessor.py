"""Detection post-processing: coordinate transforms, filtering, and formatting.

Converts raw YOLO detections into normalised, zone-aware results suitable
for the tracking stage and database persistence.
"""

import logging
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np

from app.detection.yolo_detector import Detection
from app.pipeline.frame_preprocessor import PreprocessResult

logger = logging.getLogger(__name__)


@dataclass
class ProcessedDetection:
    """A detection with both pixel and normalised coordinates."""
    bbox_pixels: Tuple[float, float, float, float]  # (x1, y1, x2, y2) in original frame
    bbox_norm: Tuple[float, float, float, float]  # (x1, y1, x2, y2) normalised [0,1]
    confidence: float
    class_id: int
    class_name: str
    center_pixels: Tuple[float, float]
    center_norm: Tuple[float, float]
    area_pixels: float
    area_norm: float

    def to_tlwh(self) -> Tuple[float, float, float, float]:
        x1, y1, x2, y2 = self.bbox_pixels
        return (x1, y1, x2 - x1, y2 - y1)

    def to_xyah(self) -> Tuple[float, float, float, float]:
        cx, cy = self.center_pixels
        x1, y1, x2, y2 = self.bbox_pixels
        w, h = x2 - x1, y2 - y1
        a = w / max(h, 1e-6)
        return (cx, cy, a, h)


class DetectionPostprocessor:
    """Post-processes raw detections from YOLO.

    Handles:
    - Coordinate transformation from letterboxed to original frame coords
    - Normalisation of bounding boxes
    - Confidence re-filtering with adjustable threshold
    - Minimum/maximum size filtering
    - Non-maximum suppression (secondary pass if needed)
    - Class-specific confidence adjustments
    """

    def __init__(
        self,
        min_confidence: float = 0.3,
        min_box_area: float = 100.0,
        max_box_ratio: float = 10.0,
        class_confidence_overrides: Optional[Dict[str, float]] = None,
        merge_iou_threshold: float = 0.85,
    ):
        self._min_confidence = min_confidence
        self._min_box_area = min_box_area
        self._max_box_ratio = max_box_ratio
        self._class_conf = class_confidence_overrides or {}
        self._merge_iou = merge_iou_threshold

    def process(
        self,
        detections: List[Detection],
        preprocess_result: Optional[PreprocessResult] = None,
        frame_width: int = 640,
        frame_height: int = 480,
    ) -> List[ProcessedDetection]:
        """Process raw detections into normalised, filtered results.

        Parameters
        ----------
        detections : list of Detection
            Raw detections from the YOLO detector.
        preprocess_result : PreprocessResult, optional
            If provided, maps detections from preprocessed to original coords.
        frame_width, frame_height : int
            Original frame dimensions (used if preprocess_result is None).
        """
        if preprocess_result is not None:
            frame_height, frame_width = preprocess_result.original_shape

        processed: List[ProcessedDetection] = []

        for det in detections:
            # Transform coordinates if letterboxed
            if preprocess_result is not None:
                bbox_pixels = self._transform_bbox(det.bbox, preprocess_result)
            else:
                bbox_pixels = det.bbox

            # Apply class-specific confidence override
            min_conf = self._class_conf.get(det.class_name, self._min_confidence)
            if det.confidence < min_conf:
                continue

            # Validate bounding box
            x1, y1, x2, y2 = bbox_pixels
            w = x2 - x1
            h = y2 - y1

            if w <= 0 or h <= 0:
                continue

            area = w * h
            if area < self._min_box_area:
                continue

            aspect_ratio = max(w, h) / max(min(w, h), 1e-6)
            if aspect_ratio > self._max_box_ratio:
                continue

            # Clip to frame boundaries
            x1 = max(0.0, min(x1, frame_width))
            y1 = max(0.0, min(y1, frame_height))
            x2 = max(0.0, min(x2, frame_width))
            y2 = max(0.0, min(y2, frame_height))

            # Normalise
            nx1 = x1 / frame_width
            ny1 = y1 / frame_height
            nx2 = x2 / frame_width
            ny2 = y2 / frame_height

            cx = (x1 + x2) / 2.0
            cy = (y1 + y2) / 2.0
            ncx = cx / frame_width
            ncy = cy / frame_height

            area_norm = (nx2 - nx1) * (ny2 - ny1)

            processed.append(
                ProcessedDetection(
                    bbox_pixels=(x1, y1, x2, y2),
                    bbox_norm=(nx1, ny1, nx2, ny2),
                    confidence=det.confidence,
                    class_id=det.class_id,
                    class_name=det.class_name,
                    center_pixels=(cx, cy),
                    center_norm=(ncx, ncy),
                    area_pixels=area,
                    area_norm=area_norm,
                )
            )

        # Secondary NMS to merge overlapping boxes of same class
        processed = self._merge_overlapping(processed)

        return processed

    def _transform_bbox(
        self,
        bbox: Tuple[float, float, float, float],
        result: PreprocessResult,
    ) -> Tuple[float, float, float, float]:
        """Map bbox from preprocessed (letterboxed) coords to original frame coords."""
        x1, y1, x2, y2 = bbox
        scale = result.scale
        pad_left = result.pad_left
        pad_top = result.pad_top

        orig_x1 = (x1 - pad_left) / scale
        orig_y1 = (y1 - pad_top) / scale
        orig_x2 = (x2 - pad_left) / scale
        orig_y2 = (y2 - pad_top) / scale

        return (orig_x1, orig_y1, orig_x2, orig_y2)

    def _merge_overlapping(
        self, detections: List[ProcessedDetection]
    ) -> List[ProcessedDetection]:
        """Merge highly overlapping detections of the same class."""
        if len(detections) <= 1:
            return detections

        # Group by class
        class_groups: Dict[int, List[ProcessedDetection]] = {}
        for det in detections:
            class_groups.setdefault(det.class_id, []).append(det)

        merged: List[ProcessedDetection] = []
        for cls_id, group in class_groups.items():
            group.sort(key=lambda d: d.confidence, reverse=True)
            keep = []
            suppressed = set()

            for i, det_i in enumerate(group):
                if i in suppressed:
                    continue
                keep.append(det_i)
                for j in range(i + 1, len(group)):
                    if j in suppressed:
                        continue
                    iou = self._compute_iou(det_i.bbox_pixels, group[j].bbox_pixels)
                    if iou > self._merge_iou:
                        suppressed.add(j)

            merged.extend(keep)

        merged.sort(key=lambda d: d.confidence, reverse=True)
        return merged

    @staticmethod
    def _compute_iou(
        box1: Tuple[float, float, float, float],
        box2: Tuple[float, float, float, float],
    ) -> float:
        """Compute Intersection over Union between two bounding boxes."""
        x1 = max(box1[0], box2[0])
        y1 = max(box1[1], box2[1])
        x2 = min(box1[2], box2[2])
        y2 = min(box1[3], box2[3])

        intersection = max(0.0, x2 - x1) * max(0.0, y2 - y1)
        area1 = max(0.0, box1[2] - box1[0]) * max(0.0, box1[3] - box1[1])
        area2 = max(0.0, box2[2] - box2[0]) * max(0.0, box2[3] - box2[1])
        union = area1 + area2 - intersection

        if union <= 0:
            return 0.0
        return intersection / union

    def filter_by_zone(
        self,
        detections: List[ProcessedDetection],
        zone_points: List[Dict],
    ) -> List[ProcessedDetection]:
        """Filter detections to only those whose centres fall inside the zone polygon."""
        filtered = []
        for det in detections:
            if self._point_in_polygon(det.center_norm, zone_points):
                filtered.append(det)
        return filtered

    @staticmethod
    def _point_in_polygon(point: Tuple[float, float], polygon: List[Dict]) -> bool:
        """Ray-casting point-in-polygon test."""
        x, y = point
        n = len(polygon)
        if n < 3:
            return False

        inside = False
        j = n - 1
        for i in range(n):
            xi, yi = polygon[i]["x"], polygon[i]["y"]
            xj, yj = polygon[j]["x"], polygon[j]["y"]
            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
                inside = not inside
            j = i
        return inside
