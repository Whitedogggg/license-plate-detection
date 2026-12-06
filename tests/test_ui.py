import unittest

import numpy as np

from ui import AMBER, GREEN, PANEL_W, RED, Screen, conf_color


class TestScreen(unittest.TestCase):
    def test_render_adds_side_panel(self):
        s = Screen("Model: trên máy")
        out = s.render(np.zeros((720, 1280, 3), np.uint8), [((100, 100, 300, 160), "51F-123.45", True)], fps=9.5)
        self.assertEqual(out.shape, (720, 1280 + PANEL_W, 3))
        self.assertEqual(out.dtype, np.uint8)

    def test_recent_keeps_newest_first_and_limits_history(self):
        s = Screen("Model: cloud", history=5)
        crop = np.full((40, 160, 3), 255, np.uint8)
        for i in range(7):
            s.add_saved(crop, f"51F-123.4{i}", 0.9)
        self.assertEqual(s.saved, 7)
        self.assertEqual([r[1] for r in s.recent], [f"51F-123.4{i}" for i in (6, 5, 4, 3, 2)])

    def test_edge_cases_do_not_crash(self):
        s = Screen("Model: trên máy")
        s.add_saved(np.zeros((1, 1, 3), np.uint8), "30A-9999", 0.5)  # ảnh cắt 1 px
        boxes = [((0, 0, 50, 20), "...", False),            # khung sát mép trên: nhãn phải nằm trong ảnh
                 ((600, 400, 640, 480), "29X6-2566", True)]  # khung sát mép dưới-phải
        out = s.render(np.zeros((480, 640, 3), np.uint8), boxes, fps=None)  # chế độ ảnh: không có FPS
        self.assertEqual(out.shape, (480, 640 + PANEL_W, 3))


    def test_short_frame_with_full_history(self):
        s = Screen("Model: trên máy", history=5)
        for i in range(5):
            s.add_saved(np.full((40, 160, 3), 200, np.uint8), f"51F-123.4{i}", 0.9)
        out = s.render(np.zeros((300, 400, 3), np.uint8), [], fps=1.0)  # 5 dòng x 92 px không vừa ảnh cao 300
        self.assertEqual(out.shape, (300, 400 + PANEL_W, 3))


    def test_error_state_shows_red_status(self):
        s = Screen("Model: cloud")
        frame = np.zeros((720, 1280, 3), np.uint8)
        live = s.render(frame, [], fps=20, state="live")
        err = s.render(frame, [], fps=20, state="error")
        def red(img):  # số điểm ảnh đỏ trên thanh trạng thái (BGR)
            bar = img[:48, :1280].astype(int)
            return int(((bar[:, :, 2] > 200) & (bar[:, :, 1] < 100) & (bar[:, :, 0] < 100)).sum())
        self.assertEqual(red(live), 0)
        self.assertGreater(red(err), 20)  # chấm + chữ "LỖI NHẬN DIỆN" màu đỏ

    def test_hero_border_red_for_violation_green_for_pass(self):
        def border_px(violation):
            s = Screen("x")
            s.add_saved(np.full((40, 160, 3), 200, np.uint8), "51F-123.45", 0.9, kmh=25 if violation else 12,
                        violation=violation)
            out = s.render(np.zeros((720, 1280, 3), np.uint8), [], fps=1)
            return tuple(int(v) for v in out[120, 1280 + 16])  # cạnh trái thẻ "BIỂN SỐ MỚI NHẤT" (BGR)
        self.assertEqual(border_px(True), RED[::-1])
        self.assertEqual(border_px(False), GREEN[::-1])

    def test_history_rows_show_status_color(self):
        s = Screen("x")
        crop = np.full((40, 160, 3), 200, np.uint8)
        s.add_saved(crop, "51F-123.45", 0.9, kmh=25, violation=True)  # sẽ xuống dòng lịch sử
        s.add_saved(crop, "30A-999.99", 0.9, kmh=12, violation=False)
        out = s.render(np.zeros((720, 1280, 3), np.uint8), [], fps=1)
        hist = out[300:400, 1280:1280 + PANEL_W].reshape(-1, 3).astype(int)
        reds = ((hist[:, 2] > 200) & (hist[:, 1] < 100) & (hist[:, 0] < 100)).sum()
        self.assertGreater(reds, 50)  # viền + chữ tốc độ đỏ của dòng vi phạm

    def test_conf_color_levels(self):
        self.assertEqual(conf_color(0.92), GREEN)
        self.assertEqual(conf_color(0.75), AMBER)
        self.assertEqual(conf_color(0.48), RED)  # như biển 50-AG đọc 48% trong ảnh chụp 2026-11-26

    def test_new_tag_expires_and_panel_redraws(self):
        s = Screen("x")
        s.add_saved(np.full((40, 160, 3), 200, np.uint8), "51F-123.45", 0.9)
        fresh = s.render(np.zeros((720, 1280, 3), np.uint8), [], fps=1).copy()
        thumb, plate, when, conf, ts, *rest = s.recent[0]
        s.recent[0] = (thumb, plate, when, conf, ts - 10, *rest)  # 10 giây trước: hết "MỚI"
        old = s.render(np.zeros((720, 1280, 3), np.uint8), [], fps=1)
        self.assertFalse(np.array_equal(fresh[:, 1280:], old[:, 1280:]))


if __name__ == "__main__":
    unittest.main()
