import csv
import os
import re
import sqlite3
import tempfile
import time
import unittest
from contextlib import closing
from unittest import mock

import numpy as np

import storage
from storage import (PlateStore, connect, find, get, overview, recent_plates, recent_violations, suggest,
                     summary, violations)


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

    def test_csv_locked_by_excel_still_saves_to_db(self):
        # CSDL là nguồn chính (web + Excel): Excel khoá plates.csv chỉ làm lỡ một dòng CSV, lượt xe vẫn được lưu
        with tempfile.TemporaryDirectory() as tmp:
            s = PlateStore(tmp, 30)
            img = np.zeros((10, 10, 3), np.uint8)
            with mock.patch("storage.open", side_effect=PermissionError("locked"), create=True):
                self.assertTrue(s.save("51F12345", img, img, 0.9, now=1000))
            with closing(connect(s.db_path)) as conn:
                self.assertEqual(len(find(conn, "51F")), 1)
            self.assertEqual(len(os.listdir(os.path.join(tmp, "crops"))), 1)

    def test_db_error_leaves_no_orphan_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = PlateStore(tmp, 30)
            img = np.zeros((10, 10, 3), np.uint8)
            with mock.patch("storage.connect", side_effect=sqlite3.OperationalError("database is locked")):
                with self.assertRaises(sqlite3.OperationalError):
                    s.save("51F12345", img, img, 0.9, now=1000)
            self.assertEqual(os.listdir(os.path.join(tmp, "crops")), [])  # không để ảnh mồ côi
            self.assertFalse(os.path.exists(s.csv_path))  # CSV không lệch với CSDL
            self.assertTrue(s.save("51F12345", img, img, 0.9, now=1001))  # hết khoá là lưu lại được ngay

    def test_image_write_error_leaves_no_orphan(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = PlateStore(tmp, 30)
            img = np.zeros((10, 10, 3), np.uint8)
            real = storage.imwrite
            n = {"i": 0}

            def second_fails(path, im):  # ảnh biển ghi xong, ảnh toàn cảnh lỗi (đĩa đầy)
                n["i"] += 1
                if n["i"] == 2:
                    raise OSError("No space left on device")
                return real(path, im)

            with mock.patch("storage.imwrite", second_fails), self.assertRaises(OSError):
                s.save("51F12345", img, img, 0.9, now=1000)
            self.assertEqual(os.listdir(os.path.join(tmp, "crops")), [])

    def test_xlsx_any_error_does_not_fail_saved_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = PlateStore(tmp, 30)
            img = np.zeros((10, 10, 3), np.uint8)
            with mock.patch("storage.export_xlsx", side_effect=ValueError("dữ liệu lạ")):
                self.assertTrue(s.save("51F12345", img, img, 0.9, now=1000))

    def test_summary_counts_beyond_list_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = PlateStore(tmp, 0)  # không chống trùng: lưu 3 lượt liền
            img = np.zeros((10, 10, 3), np.uint8)
            for i, (k, v) in enumerate([(25, True), (12, False), (30, True)]):
                s.save("51F12345", img, img, 0.9, now=1000 + i, speed_kmh=k, limit_kmh=20, violation=v)
            with closing(connect(s.db_path)) as conn:
                self.assertEqual(len(find(conn, "51F", limit=1)), 1)
                self.assertEqual(tuple(summary(conn, "51F")), (3, 2, 30))

    def test_display_uses_top_row_length(self):
        with tempfile.TemporaryDirectory() as tmp:
            img = np.zeros((10, 10, 3), np.uint8)
            PlateStore(tmp, 30).save("29X62566", img, img, 0.9, now=1, top_len=4)
            with open(os.path.join(tmp, "plates.csv"), encoding="utf-8-sig", newline="") as f:
                self.assertEqual(next(csv.DictReader(f))["display"], "29X6-2566")

    def test_db_rows_relative_paths_and_find(self):
        with tempfile.TemporaryDirectory() as tmp:
            img = np.zeros((10, 10, 3), np.uint8)
            s = PlateStore(tmp, 30)
            s.save("51F12345", img, img, 0.9, now=1000, speed_kmh=25.04, limit_kmh=20, violation=True)
            s.save("30A99999", img, img, 0.8, now=1001, speed_kmh=12, limit_kmh=20, violation=False)
            s.save("29A00003", img, img, 0.7, now=1002)  # không đo tốc độ
            with closing(connect(s.db_path)) as conn:
                hit = find(conn, "51f-123.45")  # gõ thường, có dấu
                self.assertEqual([r["plate"] for r in hit], ["51F12345"])
                self.assertEqual((hit[0]["toc_do_kmh"], hit[0]["nguong_kmh"], hit[0]["vi_pham"]), (25.04, 20, 1))
                self.assertFalse(os.path.isabs(hit[0]["crop_path"]))
                self.assertTrue(os.path.isfile(os.path.join(tmp, hit[0]["crop_path"])))
                self.assertEqual([r["plate"] for r in find(conn, "A")], ["29A00003", "30A99999"])  # mới nhất trước
                self.assertEqual(find(conn, "%_'"), [])  # ký tự lạ bị bỏ: không lọt vào LIKE
                self.assertEqual([r["plate"] for r in recent_violations(conn)], ["51F12345"])
                self.assertIsNone(get(conn, 999))
                self.assertIsNone(get(conn, 3)["vi_pham"])  # không đo tốc độ: không phải "không vi phạm"

    def test_violation_not_blocked_by_earlier_pass(self):
        # cùng xe vừa lưu lượt "không vi phạm" (xe trước đó), 10 s sau vi phạm: vẫn phải lưu vi phạm
        with tempfile.TemporaryDirectory() as tmp:
            img = np.zeros((10, 10, 3), np.uint8)
            s = PlateStore(tmp, 30)
            self.assertTrue(s.save("51F12345", img, img, 0.9, now=1000, speed_kmh=10, limit_kmh=20, violation=False))
            self.assertTrue(s.save("51F12345", img, img, 0.9, now=1010, speed_kmh=30, limit_kmh=20, violation=True))
            self.assertFalse(s.save("51F12345", img, img, 0.9, now=1020, speed_kmh=31, limit_kmh=20, violation=True))

    def test_xlsx_styled(self):
        import openpyxl
        with tempfile.TemporaryDirectory() as tmp:
            img = np.zeros((10, 10, 3), np.uint8)
            s = PlateStore(tmp, 30)
            s.save("51F12345", img, img, 0.9, now=1000, speed_kmh=25, limit_kmh=20, violation=True)
            s.save("30A99999", img, img, 0.8, now=1001, speed_kmh=12, limit_kmh=20, violation=False)
            ws = openpyxl.load_workbook(s.xlsx_path).active
            header = [c.value for c in ws[1]]
            self.assertIn("Biển số", header)
            self.assertTrue(ws["A1"].font.bold)
            self.assertEqual(ws.freeze_panes, "A2")
            plates = {ws.cell(r, header.index("Biển số") + 1).value: r for r in (2, 3)}
            red_row, ok_row = plates["51F-123.45"], plates["30A-999.99"]
            self.assertEqual(ws.cell(red_row, 1).fill.fgColor.rgb[-6:], "FEE2E2")
            self.assertNotEqual(ws.cell(ok_row, 1).fill.fgColor.rgb[-6:], "FEE2E2")
            self.assertEqual(ws.cell(red_row, header.index("Kết quả") + 1).value, "VI PHẠM")

    def test_xlsx_locked_does_not_lose_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            img = np.zeros((10, 10, 3), np.uint8)
            s = PlateStore(tmp, 30)
            with mock.patch("storage.os.replace", side_effect=PermissionError("Excel đang mở")):
                self.assertTrue(s.save("51F12345", img, img, 0.9, now=1000))
            with closing(connect(s.db_path)) as conn:
                self.assertEqual(len(find(conn, "51F")), 1)  # CSDL vẫn có, chỉ Excel chưa cập nhật

    def test_violations_filters(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = PlateStore(tmp, 0)
            img = np.zeros((10, 10, 3), np.uint8)
            s.save("51F12345", img, img, 0.9, now=1000, speed_kmh=25, limit_kmh=20, violation=True)   # 1
            s.save("51F12345", img, img, 0.9, now=1001, speed_kmh=12, limit_kmh=20, violation=False)  # 2
            s.save("30A99999", img, img, 0.9, now=1002, speed_kmh=31, limit_kmh=20, violation=True)   # 3
            with closing(connect(s.db_path)) as conn:
                ids = lambda rows: [r["id"] for r in rows]  # noqa: E731
                self.assertEqual(ids(violations(conn, ids=[1, 2, 3])), [1, 3])
                self.assertEqual(ids(violations(conn, ids=[])), [])
                self.assertEqual(ids(violations(conn, plate="51f-123.45")), [1])
                self.assertEqual(ids(violations(conn)), [1, 3])

    def test_demo_seed_is_idempotent(self):
        from demo_data import seed_demo
        with tempfile.TemporaryDirectory() as tmp:
            n = seed_demo(tmp)
            self.assertGreater(n, 10)
            self.assertEqual(seed_demo(tmp), 0)  # đã có dữ liệu: không thêm lần nữa
            with closing(connect(os.path.join(tmp, "bienso.db"))) as conn:
                self.assertGreater(len(violations(conn)), 3)
                self.assertTrue(find(conn, "51A-572.76"))

    def test_overview_recent_and_suggest(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = PlateStore(tmp, 0)
            img = np.zeros((10, 10, 3), np.uint8)
            now = time.time()
            s.save("51F12345", img, img, 0.9, now=now - 86400 * 3, speed_kmh=25, limit_kmh=20, violation=True)
            s.save("51F12399", img, img, 0.9, now=now - 60, speed_kmh=33, limit_kmh=20, violation=True)
            s.save("30A99999", img, img, 0.9, now=now - 30, speed_kmh=12, limit_kmh=20, violation=False)
            with closing(connect(s.db_path)) as conn:
                self.assertEqual(tuple(overview(conn)), (3, 2, 1, 33))  # tổng, vi phạm, vi phạm hôm nay, cao nhất
                self.assertEqual([r["plate"] for r in recent_plates(conn, 5)], ["30A99999", "51F12399", "51F12345"])
                self.assertEqual([r["display"] for r in suggest(conn, "51f")], ["51F-123.45", "51F-123.99"])
                self.assertEqual(suggest(conn, "%"), [])

    def test_rejects_unsafe_plate(self):
        with tempfile.TemporaryDirectory() as tmp:
            img = np.zeros((10, 10, 3), np.uint8)
            with self.assertRaises(ValueError):
                PlateStore(tmp, 30).save("../51F", img, img, 0.9, now=1)


if __name__ == "__main__":
    unittest.main()
