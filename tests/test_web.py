import os
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import closing
from http.server import ThreadingHTTPServer
from unittest import mock

import numpy as np

from storage import PlateStore, connect
from web import make_handler


class TestWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = cls.tmp.name
        img = np.zeros((20, 40, 3), np.uint8)
        s = PlateStore(out, 30)
        s.save("51F12345", img, img, 0.9, now=1000, speed_kmh=26.4, limit_kmh=20, violation=True)    # id 1
        s.save("51F12345", img, img, 0.9, now=2000, speed_kmh=14, limit_kmh=20, violation=False)     # id 2
        s.save("30A99999", img, img, 0.8, now=2001, speed_kmh=12, limit_kmh=20, violation=False)     # id 3
        with closing(connect(s.db_path)) as conn, conn:  # dòng hỏng: ảnh trỏ ra ngoài thư mục output
            conn.execute("INSERT INTO luot_xe (thoi_diem, plate, display, conf, crop_path, frame_path) "
                         "VALUES ('2026-12-06 10:00:00', '99A11111', '99A-111.11', 0.9, '../../secret.jpg', "
                         "'../../secret.jpg')")                                                      # id 4
            conn.execute("INSERT INTO luot_xe (thoi_diem, plate, display, conf, crop_path, frame_path) "
                         "VALUES ('2026-12-06 10:00:01', '99A22222', '99A-222.22', 0.9, 'bienso.db', 'plates.csv')")  # id 5
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(out))
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def get(self, path):
        try:
            with urllib.request.urlopen(self.base + path, timeout=5) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def test_home_lists_recent_violations(self):
        status, _, body = self.get("/")
        page = body.decode("utf-8")
        self.assertEqual(status, 200)
        self.assertIn("51F-123.45", page)
        self.assertNotIn("30A-999.99", page)  # trang chủ chỉ liệt kê vi phạm

    def test_search_shows_all_passes_with_images_and_notice_link(self):
        status, _, body = self.get("/?q=51f-123.45")
        page = body.decode("utf-8")
        self.assertEqual(status, 200)
        self.assertIn("/anh/1/frame", page)  # ảnh lúc vi phạm
        self.assertIn("/anh/2/frame", page)
        self.assertIn("/vi-pham/1", page)
        self.assertNotIn("/vi-pham/2", page)  # lượt không vi phạm không có văn bản
        self.assertIn("26,4 km/h", page)

    def test_search_escapes(self):
        status, _, body = self.get("/?q=%3Cscript%3Ealert(1)%3C/script%3E")
        page = body.decode("utf-8")
        self.assertEqual(status, 200)
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;", page)

    def test_notice_page(self):
        status, _, body = self.get("/vi-pham/1")
        page = body.decode("utf-8")
        self.assertEqual(status, 200)
        self.assertIn("THÔNG BÁO VI PHẠM", page)
        self.assertIn("6,4 km/h", page)  # vượt 26,4 - 20
        self.assertIn("window.print()", page)
        self.assertIn("mô phỏng", page)

    def test_notice_404_for_pass_and_unknown(self):
        self.assertEqual(self.get("/vi-pham/2")[0], 404)
        self.assertEqual(self.get("/vi-pham/999")[0], 404)
        self.assertEqual(self.get("/khong-co")[0], 404)

    def test_image_served(self):
        status, headers, body = self.get("/anh/1/crop")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "image/jpeg")
        self.assertTrue(body.startswith(b"\xff\xd8"))

    def test_image_outside_output_404(self):
        self.assertEqual(self.get("/anh/4/crop")[0], 404)
        self.assertEqual(self.get("/anh/1/khac")[0], 404)
        self.assertEqual(self.get("/anh/5/crop")[0], 404)  # file khác trong output (CSDL) không được trả ra

    def test_db_busy_returns_503_page(self):
        with mock.patch("web.connect", side_effect=sqlite3.OperationalError("database is locked")):
            status, _, body = self.get("/?q=51F")
        self.assertEqual(status, 503)
        self.assertIn("đang bận", body.decode("utf-8"))

    def test_foreign_host_rejected(self):
        req = urllib.request.Request(self.base + "/?q=51F", headers={"Host": "evil.example:80"})
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(cm.exception.code, 403)

    def test_excel_download(self):
        status, headers, body = self.get("/excel")
        self.assertEqual(status, 200)
        self.assertIn("attachment", headers["Content-Disposition"])
        self.assertTrue(body.startswith(b"PK"))  # file .xlsx là zip


if __name__ == "__main__":
    unittest.main()
