import unittest

import numpy as np

from ocr import PlateReader, clamp_box, split_rows


class TestOcrHelpers(unittest.TestCase):
    def test_clamp_box(self):
        self.assertEqual(clamp_box((-5, -5, 50, 20), 100, 100), (0, 0, 50, 20))
        self.assertEqual(clamp_box((90, 90, 150, 150), 100, 100), (90, 90, 100, 100))
        self.assertIsNone(clamp_box((50, 50, 50, 60), 100, 100))  # rộng bằng 0
        self.assertIsNone(clamp_box((120, 0, 150, 10), 100, 100))  # nằm ngoài khung

    def test_clamp_box_pad(self):
        self.assertEqual(clamp_box((100, 100, 200, 150), 1000, 1000, pad=0.1), (90, 95, 210, 155))
        self.assertEqual(clamp_box((0, 0, 100, 50), 100, 50, pad=0.1), (0, 0, 100, 50))  # nới không vượt mép ảnh

    def test_split_rows(self):
        self.assertEqual(len(split_rows(np.zeros((40, 160, 3), np.uint8))), 1)  # 4:1
        rows = split_rows(np.zeros((100, 140, 3), np.uint8))  # 1.4:1
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0].shape[0] + rows[1].shape[0], 100)

    def test_read_tiny_crop_returns_empty(self):
        reader = PlateReader.__new__(PlateReader)  # không nạp EasyOCR: crop quá nhỏ phải trả "" trước khi gọi OCR
        self.assertEqual(reader.read(np.zeros((1, 1, 3), np.uint8)), ("", None))
        self.assertEqual(reader.read(np.zeros((0, 10, 3), np.uint8)), ("", None))


if __name__ == "__main__":
    unittest.main()
