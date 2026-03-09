"""Tests for YOLOv8 detector wrapper: Detection dataclass, class maps,
config, mock inference, and NMS behaviour.
"""

from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from app.detection.yolo_detector import (
    COCO_CLASSES,
    COCO_NAME_TO_ID,
    CLASS_GROUPS,
    Detection,
    DetectorConfig,
    YOLODetector,
)


# ---------------------------------------------------------------------------
# Detection dataclass
# ---------------------------------------------------------------------------

class TestDetection:
    def test_center_calculation(self):
        det = Detection(bbox=(100, 50, 200, 150), confidence=0.9, class_id=0, class_name="person")
        cx, cy = det.center
        assert cx == pytest.approx(150.0)
        assert cy == pytest.approx(100.0)

    def test_width_height(self):
        det = Detection(bbox=(10, 20, 110, 220), confidence=0.8, class_id=2, class_name="car")
        assert det.width == pytest.approx(100.0)
        assert det.height == pytest.approx(200.0)

    def test_area(self):
        det = Detection(bbox=(0, 0, 50, 100), confidence=0.7, class_id=0, class_name="person")
        assert det.area == pytest.approx(5000.0)

    def test_zero_area_degenerate_bbox(self):
        det = Detection(bbox=(100, 100, 100, 100), confidence=0.5, class_id=0, class_name="person")
        assert det.area == pytest.approx(0.0)

    def test_negative_bbox_clamps_to_zero(self):
        det = Detection(bbox=(200, 200, 100, 100), confidence=0.5, class_id=0, class_name="person")
        assert det.width == 0.0  # max(0, negative) = 0
        assert det.area == 0.0

    def test_to_tlwh(self):
        det = Detection(bbox=(50, 30, 150, 180), confidence=0.9, class_id=0, class_name="person")
        tlwh = det.to_tlwh()
        assert tlwh == pytest.approx((50.0, 30.0, 100.0, 150.0))

    def test_to_xyah(self):
        det = Detection(bbox=(50, 30, 150, 180), confidence=0.9, class_id=0, class_name="person")
        cx, cy, a, h = det.to_xyah()
        assert cx == pytest.approx(100.0)
        assert cy == pytest.approx(105.0)
        assert h == pytest.approx(150.0)
        assert a == pytest.approx(100.0 / 150.0)


# ---------------------------------------------------------------------------
# Class maps
# ---------------------------------------------------------------------------

class TestClassMaps:
    def test_coco_has_80_classes(self):
        assert len(COCO_CLASSES) == 80

    def test_reverse_map_consistency(self):
        for cid, name in COCO_CLASSES.items():
            assert COCO_NAME_TO_ID[name] == cid

    def test_person_is_class_zero(self):
        assert COCO_CLASSES[0] == "person"
        assert COCO_NAME_TO_ID["person"] == 0

    def test_class_groups_contain_valid_ids(self):
        for group_name, ids in CLASS_GROUPS.items():
            for cid in ids:
                assert cid in COCO_CLASSES, f"{group_name} has invalid class id {cid}"


# ---------------------------------------------------------------------------
# DetectorConfig
# ---------------------------------------------------------------------------

class TestDetectorConfig:
    def test_defaults(self):
        cfg = DetectorConfig()
        assert cfg.confidence_threshold == 0.5
        assert cfg.iou_threshold == 0.45
        assert cfg.device == "cpu"
        assert cfg.max_detections == 300

    def test_custom_config(self):
        cfg = DetectorConfig(
            model_path="yolov8s.pt",
            confidence_threshold=0.7,
            target_classes=["person", "car"],
        )
        assert cfg.model_path == "yolov8s.pt"
        assert cfg.confidence_threshold == 0.7
        assert cfg.target_classes == ["person", "car"]


# ---------------------------------------------------------------------------
# YOLODetector
# ---------------------------------------------------------------------------

class TestYOLODetector:
    def test_init_without_model(self):
        detector = YOLODetector()
        assert detector._model is None
        assert detector.avg_inference_ms == 0.0

    def test_detect_raises_if_model_not_loaded(self, sample_frame):
        detector = YOLODetector()
        with pytest.raises(RuntimeError, match="Model not loaded"):
            detector.detect(sample_frame)

    def test_class_filter_build_single_name(self):
        cfg = DetectorConfig(target_classes=["person"])
        detector = YOLODetector(config=cfg)
        assert detector._class_filter == [0]

    def test_class_filter_build_group(self):
        cfg = DetectorConfig(target_classes=["vehicles"])
        detector = YOLODetector(config=cfg)
        assert set(detector._class_filter) == set(CLASS_GROUPS["vehicles"])

    def test_class_filter_unknown_ignored(self):
        cfg = DetectorConfig(target_classes=["nonexistent_class"])
        detector = YOLODetector(config=cfg)
        assert detector._class_filter is None

    def test_set_confidence_threshold_clamps(self):
        detector = YOLODetector()
        detector.set_confidence_threshold(0.0)
        assert detector._config.confidence_threshold == 0.01
        detector.set_confidence_threshold(5.0)
        assert detector._config.confidence_threshold == 1.0

    def test_set_iou_threshold_clamps(self):
        detector = YOLODetector()
        detector.set_iou_threshold(-1.0)
        assert detector._config.iou_threshold == 0.01

    def test_set_target_classes_updates_filter(self):
        detector = YOLODetector()
        assert detector._class_filter is None
        detector.set_target_classes(["person", "car"])
        assert 0 in detector._class_filter
        assert 2 in detector._class_filter

    def test_set_target_classes_none_clears_filter(self):
        cfg = DetectorConfig(target_classes=["person"])
        detector = YOLODetector(config=cfg)
        assert detector._class_filter is not None
        detector.set_target_classes(None)
        assert detector._class_filter is None

    def test_parse_results_empty(self):
        detector = YOLODetector()
        result = detector._parse_results([])
        assert result == []

    def test_parse_single_result_mock(self):
        """Test parsing with a mock ultralytics result object."""
        detector = YOLODetector()
        import torch

        mock_result = MagicMock()
        mock_boxes = MagicMock()
        mock_boxes.xyxy = torch.tensor([[10.0, 20.0, 100.0, 200.0], [50.0, 60.0, 150.0, 250.0]])
        mock_boxes.conf = torch.tensor([0.95, 0.80])
        mock_boxes.cls = torch.tensor([0.0, 2.0])
        mock_boxes.__len__ = lambda self: 2
        mock_result.boxes = mock_boxes

        detections = detector._parse_single_result(mock_result)
        assert len(detections) == 2
        assert detections[0].confidence > detections[1].confidence
        assert detections[0].class_name == "person"
        assert detections[1].class_name == "car"
