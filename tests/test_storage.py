import csv
import os
import re
import tempfile
import time
import unittest
from unittest import mock

import numpy as np

from storage import PlateStore


class TestStorage(unittest.TestCase):
    def test_save_dedupe_and_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = PlateStore(tmp, 30)
            img = np.zeros((10, 10, 3), np.uint8)
            self.assertTrue(s.save("51F12345", img, img, 0.9, now=1000))
            self.assertFalse(s.save("51F12345", img, img, 0.9, now=1010))  # trùng trong 30 giây
            self.assertTrue(s.save("51F12345", img, img, 0.9, now=1031))
            self.assertTrue(s.save("30A99999", img, img, 0.9, now=1031))
            with open(os.path.join(tmp, "plates.csv"), encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[0]["display"], "51F-123.45")
            for r in rows:
                self.assertRegex(os.path.basename(r["crop_path"]), r"^[0-9A-Z_]+\.jpg$")
                self.assertTrue(os.path.isfile(r["crop_path"]))
                self.assertTrue(os.path.isfile(r["frame_path"]))

    def test_date_and_time_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            img = np.zeros((10, 10, 3), np.uint8)
            now = time.mktime((2026, 11, 26, 10, 25, 29, 0, 0, -1))
            PlateStore(tmp, 30).save("29A00003", img, img, 0.9, now=now)
            with open(os.path.join(tmp, "plates.csv"), encoding="utf-8-sig", newline="") as f:
                row = next(csv.DictReader(f))
            self.assertEqual((row["ngay"], row["gio"]), ("26/11/2026", "10:25:29"))

    def test_speed_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            img = np.zeros((10, 10, 3), np.uint8)
            s = PlateStore(tmp, 30)
            s.save("29A00003", img, img, 0.9, now=1)
            s.save("30A99999", img, img, 0.9, now=1, speed_kmh=23.44)
            with open(os.path.join(tmp, "plates.csv"), encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual([r["toc_do_kmh"] for r in rows], ["", "23.4"])

    def test_old_header_file_is_kept_aside(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.path.join(tmp, "plates.csv")
            with open(old, "w", encoding="utf-8-sig", newline="") as f:
                f.write("time,plate,display,conf,crop_path,frame_path\r\n2026-11-26 10:25:29,29A00003,29A-000.03,0.67,a,b\r\n")
            img = np.zeros((10, 10, 3), np.uint8)
            PlateStore(tmp, 30).save("30A99999", img, img, 0.9, now=1)
            backups = [n for n in os.listdir(tmp) if n.startswith("plates_cu_")]
            self.assertEqual(len(backups), 1)  # dữ liệu cũ còn nguyên trong file đổi tên
            with open(os.path.join(tmp, backups[0]), encoding="utf-8-sig") as f:
                self.assertIn("29A00003", f.read())
            with open(old, encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual([r["plate"] for r in rows], ["30A99999"])

    def test_save_into_vietnamese_folder(self):
        # cv2.imwrite trả False khi đường dẫn có dấu (đo 2026-11-26): bạn bè giải nén app vào "Desktop\Nguyễn"
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "Nguyễn Văn A", "output")
            img = np.zeros((10, 10, 3), np.uint8)
            self.assertTrue(PlateStore(out, 30).save("51F12345", img, img, 0.9, now=1))
            self.assertEqual(len(os.listdir(os.path.join(out, "crops"))), 1)

    def test_csv_locked_by_excel_does_not_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = PlateStore(tmp, 30)
            img = np.zeros((10, 10, 3), np.uint8)
            with mock.patch("storage.open", side_effect=PermissionError("locked"), create=True):
                self.assertFalse(s.save("51F12345", img, img, 0.9, now=1000))
            self.assertEqual(os.listdir(os.path.join(tmp, "crops")), [])  # không để lại ảnh lẻ không có dòng CSV
            self.assertTrue(s.save("51F12345", img, img, 0.9, now=1001))  # đóng Excel xong lưu lại được ngay

    def test_display_uses_top_row_length(self):
        with tempfile.TemporaryDirectory() as tmp:
            img = np.zeros((10, 10, 3), np.uint8)
            PlateStore(tmp, 30).save("29X62566", img, img, 0.9, now=1, top_len=4)
            with open(os.path.join(tmp, "plates.csv"), encoding="utf-8-sig", newline="") as f:
                self.assertEqual(next(csv.DictReader(f))["display"], "29X6-2566")

    def test_rejects_unsafe_plate(self):
        with tempfile.TemporaryDirectory() as tmp:
            img = np.zeros((10, 10, 3), np.uint8)
            with self.assertRaises(ValueError):
                PlateStore(tmp, 30).save("../51F", img, img, 0.9, now=1)


if __name__ == "__main__":
    unittest.main()
