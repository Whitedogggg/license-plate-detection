import unittest

import numpy as np

from ocr import CHARS, CharReader, chars_to_text, clamp_box, tilt_angle


class TestOcrHelpers(unittest.TestCase):
    def test_clamp_box(self):
        self.assertEqual(clamp_box((-5, -5, 50, 20), 100, 100), (0, 0, 50, 20))
        self.assertEqual(clamp_box((90, 90, 150, 150), 100, 100), (90, 90, 100, 100))
        self.assertIsNone(clamp_box((50, 50, 50, 60), 100, 100))  # rộng bằng 0
        self.assertIsNone(clamp_box((120, 0, 150, 10), 100, 100))  # nằm ngoài khung

    def test_clamp_box_pad(self):
        self.assertEqual(clamp_box((100, 100, 200, 150), 1000, 1000, pad=0.1), (90, 95, 210, 155))
        self.assertEqual(clamp_box((0, 0, 100, 50), 100, 50, pad=0.1), (0, 0, 100, 50))  # nới không vượt mép ảnh

    def test_read_tiny_crop_returns_empty(self):
        reader = CharReader.__new__(CharReader)  # không nạp model: crop quá nhỏ phải trả "" trước khi đọc
        self.assertEqual(reader.read(np.zeros((1, 1, 3), np.uint8)), ("", None))
        self.assertEqual(reader.read(np.zeros((0, 10, 3), np.uint8)), ("", None))


class InvertOnlyReader(CharReader):
    """Giả lập model: biển xanh chữ trắng chỉ đọc đúng khi đảo màu (đo 2026-11-26 trên ảnh 06_wiki)."""

    def __init__(self):
        self.calls = 0

    def _read(self, crop):
        self.calls += 1
        # kết quả thật đo được: ảnh gốc ("65D0450", dòng trên 2 ký tự) -> không hợp lệ; đảo màu ("65A00450", 3)
        return ("65A00450", 3, 0.0) if crop.mean() > 128 else ("65D0450", 2, 0.0)


class TestCharReaderInvert(unittest.TestCase):
    def test_invalid_read_retries_on_inverted_crop(self):
        r = InvertOnlyReader()
        self.assertEqual(r.read(np.full((40, 160, 3), 30, np.uint8)), ("65A00450", 3))  # nền xanh tối
        self.assertEqual(r.calls, 2)

    def test_valid_read_does_not_retry(self):
        r = InvertOnlyReader()
        self.assertEqual(r.read(np.full((40, 160, 3), 220, np.uint8)), ("65A00450", 3))
        self.assertEqual(r.calls, 1)


class TiltedReader(CharReader):
    """Giả lập biển nghiêng 15°: lần đọc đầu sai thứ tự ký tự, ảnh đã xoay thẳng thì đọc đúng."""

    def __init__(self, angle):
        self.angle, self.calls = angle, 0

    def _read(self, crop):
        self.calls += 1
        return ("29A87180", None, 0.0) if self.calls > 1 else ("29A81780", None, self.angle)


class TestDeskew(unittest.TestCase):
    def test_tilt_angle(self):
        t = np.tan(np.radians(15))
        row = [(x, 100 + x * t, x + 10, 140 + x * t, "8") for x in range(0, 100, 12)]
        self.assertAlmostEqual(tilt_angle(row), 15, delta=0.5)
        flat = [(x, 0, x + 10, 40, "8") for x in range(0, 100, 12)]
        self.assertAlmostEqual(tilt_angle(flat), 0, delta=0.5)
        self.assertEqual(tilt_angle(flat[:2]), 0.0)  # quá ít ký tự: không đoán góc

    def test_tilt_angle_two_rows_uses_longer_row(self):
        t = np.tan(np.radians(-10))
        top = [(x, 0 + x * t, x + 10, 40 + x * t, "8") for x in range(0, 48, 12)]
        bottom = [(x, 60 + x * t, x + 10, 100 + x * t, "8") for x in range(0, 60, 12)]
        self.assertAlmostEqual(tilt_angle(top + bottom), -10, delta=0.5)

    def test_tilted_plate_is_rotated_and_reread(self):
        r = TiltedReader(15.0)
        self.assertEqual(r.read(np.full((60, 200, 3), 200, np.uint8)), ("29A87180", None))
        self.assertEqual(r.calls, 2)

    def test_straight_plate_is_not_rotated(self):
        r = TiltedReader(2.0)
        self.assertEqual(r.read(np.full((60, 200, 3), 200, np.uint8)), ("29A81780", None))
        self.assertEqual(r.calls, 1)


class TestCharsToText(unittest.TestCase):
    def test_one_row_sorted_left_to_right(self):
        boxes = [(60, 10, 70, 40, "8"), (0, 10, 10, 40, "2"), (12, 10, 22, 40, "9"), (24, 10, 34, 40, "A")]
        self.assertEqual(chars_to_text(boxes), ("29A8", None))

    def test_two_rows_split_by_height(self):
        # biển xe máy 29X6 / 2566: dòng trên y 0-40, dòng dưới y 50-90, đưa vào lộn xộn
        top = [(0, 0, 10, 40, "2"), (12, 2, 22, 40, "9"), (30, 0, 40, 40, "X"), (42, 1, 52, 41, "6")]
        bottom = [(0, 50, 10, 90, "2"), (12, 50, 22, 90, "5"), (24, 52, 34, 90, "6"), (36, 50, 46, 90, "6")]
        self.assertEqual(chars_to_text(bottom[::-1] + top), ("29X62566", 4))

    def test_tilted_one_row_stays_one_row(self):
        # biển 1 dòng hơi nghiêng: tâm y lệch dần nhưng không có khoảng trống lớn
        boxes = [(i * 12, i * 3, i * 12 + 10, i * 3 + 40, ch) for i, ch in enumerate("30E41231")]
        self.assertEqual(chars_to_text(boxes), ("30E41231", None))

    def test_empty(self):
        self.assertEqual(chars_to_text([]), ("", None))

    def test_class_name_to_char(self):
        # dataset fat-y39us/character-license-plate v1: tên class là vị trí trong CHARS (xem bảng mẫu 2026-11-26)
        self.assertEqual([CHARS[int(n)] for n in ("0", "8", "9", "10", "28", "29")], ["1", "9", "A", "B", "Z", "0"])


if __name__ == "__main__":
    unittest.main()
