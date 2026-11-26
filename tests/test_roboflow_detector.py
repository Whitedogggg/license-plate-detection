import os
import unittest
from unittest import mock

from roboflow_detector import RoboflowDetector, predictions_to_boxes

# Dạng JSON đo thật từ vietnam-license-plate-hjswj/2 ngày 2026-11-25 (ảnh 1280x365).
SAMPLE = {
    "image": {"width": 1280, "height": 365},
    "predictions": [
        {"x": 661.5, "y": 180.5, "width": 1237.0, "height": 297.0, "confidence": 0.67, "class": "0", "class_id": 0},
        {"x": 10, "y": 10, "width": 4, "height": 4, "confidence": 0.2, "class": "0", "class_id": 0},
    ],
}


class TestRoboflowDetector(unittest.TestCase):
    def test_predictions_to_boxes_center_to_corners_and_conf_filter(self):
        boxes = predictions_to_boxes(SAMPLE, min_conf=0.4)
        self.assertEqual(boxes, [((43.0, 32.0, 1280.0, 329.0), 0.67)])

    def test_predictions_to_boxes_empty(self):
        self.assertEqual(predictions_to_boxes({"predictions": []}, 0.4), [])
        self.assertEqual(predictions_to_boxes({}, 0.4), [])

    def test_missing_api_key_exits_with_message(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(SystemExit) as ctx:
                RoboflowDetector("vietnam-license-plate-hjswj/2", 0.4)
        self.assertIn("ROBOFLOW_API_KEY", str(ctx.exception.code))


if __name__ == "__main__":
    unittest.main()
