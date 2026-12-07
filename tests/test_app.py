import os
import subprocess
import tempfile
import time
import unittest
from contextlib import closing
from unittest import mock

import numpy as np

import app
from app import (CloudDetector, camera_kind, list_cameras, open_source, pick_camera, resolve_camera,
                 resolve_source, run_stream)
from speedlink import ViolationMatcher
from storage import PlateStore, connect
from ui import Screen


class TestApp(unittest.TestCase):
    def test_open_missing_camera_exits_with_message(self):
        with self.assertRaises(SystemExit) as ctx:
            open_source("99")
        self.assertIn("Không mở được camera 99", str(ctx.exception.code))

    def test_open_missing_file_exits_with_message(self):
        with self.assertRaises(SystemExit) as ctx:
            open_source("khong_co_file.mp4")
        self.assertIn("Không mở được", str(ctx.exception.code))


class FakeCapture:
    OPEN = {0, 1, 2}  # theo thứ tự Windows liệt kê (đo 2026-11-26 thứ tự đổi giữa các lần cắm)

    def __init__(self, i, api=None):
        self.i = i

    def isOpened(self):
        return self.i in self.OPEN

    def release(self):
        pass


# (tên, gắn sẵn trên máy?) — Windows báo EnclosureLocation (Front/Back) cho camera gắn sẵn (đo 2026-11-26)
THREE = [("DroidCam Video", False), ("Integrated Camera", True), ("USB2.0 HD UVC WebCam", False)]


class TestCameraNames(unittest.TestCase):
    def test_camera_kind(self):
        self.assertEqual(camera_kind("DroidCam Video", False), "điện thoại")
        self.assertEqual(camera_kind("Integrated Camera", True), "camera laptop")
        self.assertEqual(camera_kind("USB2.0 HD UVC WebCam", False), "camera rời (USB)")
        # laptop có camera gắn sẵn tên giống webcam rời (vd. HP TrueVision, Lenovo EasyCamera): dựa vào vị trí lắp
        self.assertEqual(camera_kind("USB2.0 HD UVC WebCam", True), "camera laptop")
        self.assertEqual(camera_kind("Lenovo EasyCamera", True), "camera laptop")

    def test_list_cameras_empty_when_powershell_fails(self):
        for err in (OSError("không có powershell"), subprocess.TimeoutExpired("powershell", 10)):
            with mock.patch("app.subprocess.run", side_effect=err):
                self.assertEqual(list_cameras(), [])
        with mock.patch("app.subprocess.run", return_value=mock.Mock(returncode=1, stdout="")):
            self.assertEqual(list_cameras(), [])

    def test_list_cameras_reads_name_and_panel(self):
        out = "DroidCam Video|\r\nIntegrated Camera|Front\r\n"
        with mock.patch("app.subprocess.run", return_value=mock.Mock(returncode=0, stdout=out)):
            self.assertEqual(list_cameras(), [("DroidCam Video", False), ("Integrated Camera", True)])

    def test_resolve_camera_by_number_or_name(self):
        self.assertEqual(resolve_camera("usb", THREE), "2")
        self.assertEqual(resolve_camera("DROID", THREE), "0")
        self.assertEqual(resolve_camera("integrated", THREE), "1")
        self.assertEqual(resolve_camera("2", THREE), "2")
        self.assertIsNone(resolve_camera("abc", THREE))


class TestResolveSource(unittest.TestCase):
    def test_number_name_unknown_and_file(self):
        self.assertEqual(resolve_source("1", THREE), ("1", "Integrated Camera"))
        self.assertEqual(resolve_source("usb", THREE), ("2", "USB2.0 HD UVC WebCam"))
        self.assertEqual(resolve_source("1", []), ("1", ""))  # không lấy được tên: vẫn chạy bằng số
        with self.assertRaises(SystemExit) as ctx:
            resolve_source("webcamkhongco", THREE)
        self.assertIn("DroidCam Video", str(ctx.exception.code))  # báo kèm danh sách camera đang có
        self.assertEqual(resolve_source("xe.mp4", THREE), ("xe.mp4", ""))  # đường dẫn file: giữ nguyên

    def test_none_asks_user(self):
        with mock.patch("app.pick_camera", return_value="2") as pick:
            self.assertEqual(resolve_source(None, THREE), ("2", "USB2.0 HD UVC WebCam"))
        pick.assert_called_once_with(THREE)


class TestPickCamera(unittest.TestCase):
    def pick(self, cams, answer, opened=None):
        with mock.patch("app.cv2.VideoCapture", FakeCapture),                 mock.patch.object(FakeCapture, "OPEN", opened if opened is not None else set(range(len(cams) or 2))),                 mock.patch("builtins.input", return_value=answer):
            return pick_camera(cams)

    def test_enter_prefers_usb_webcam(self):
        self.assertEqual(self.pick(THREE, ""), "2")

    def test_enter_prefers_phone_over_laptop(self):
        self.assertEqual(self.pick([("Integrated Camera", True), ("DroidCam Video", False)], ""), "1")

    def test_builtin_camera_with_usb_like_name_is_not_preferred(self):  # lỗi reviewer chỉ ra: HP/Lenovo
        self.assertEqual(self.pick([("USB2.0 HD UVC WebCam", True), ("DroidCam Video", False)], ""), "1")

    def test_choose_by_number_and_ignore_invalid(self):
        self.assertEqual(self.pick(THREE, "1"), "1")
        self.assertEqual(self.pick(THREE, "7"), "2")  # số không có: lấy mặc định

    def test_works_without_names(self):  # không lấy được tên (PowerShell bị chặn): vẫn chọn bằng số
        self.assertEqual(self.pick([], "0"), "0")

    def test_no_camera_exits_with_message(self):
        with self.assertRaises(SystemExit) as ctx:
            self.pick(THREE, "", opened=set())
        self.assertIn("Không tìm thấy camera", str(ctx.exception.code))


class FakeRoboflow:
    def __init__(self):
        self.sent_shape = None

    def detect(self, frame):
        self.sent_shape = frame.shape
        return [((100.0, 50.0, 300.0, 150.0), 0.9)]  # toạ độ trên ảnh đã thu nhỏ


class TestCloudDetector(unittest.TestCase):
    def test_sends_downscaled_frame_and_scales_boxes_back(self):
        det = CloudDetector.__new__(CloudDetector)  # không gọi API thật
        det.rf = FakeRoboflow()
        boxes = det.detect(np.zeros((720, 1280, 3), np.uint8))
        self.assertEqual(det.rf.sent_shape[:2], (360, 640))
        self.assertEqual(boxes, [((200.0, 100.0, 600.0, 300.0), 0.9)])

    def test_small_frame_is_sent_as_is(self):
        det = CloudDetector.__new__(CloudDetector)
        det.rf = FakeRoboflow()
        self.assertEqual(det.detect(np.zeros((360, 640, 3), np.uint8)), [((100.0, 50.0, 300.0, 150.0), 0.9)])
        self.assertEqual(det.rf.sent_shape[:2], (360, 640))


class FlakyModel:
    """Lần gọi đầu lỗi mạng (như Wi-Fi chập chờn khi dùng cloud), các lần sau bình thường."""

    def __init__(self):
        self.calls = 0

    def track(self, frame):
        self.calls += 1
        if self.calls == 1:
            raise ConnectionError("mất mạng")
        return []


class FakeCam:
    def __init__(self, n):
        self.n = n

    def read(self):
        time.sleep(0.01)
        self.n -= 1
        return self.n >= 0, np.zeros((72, 128, 3), np.uint8)


class TestRunStream(unittest.TestCase):
    def test_network_error_does_not_close_app(self):
        model = FlakyModel()
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch("app.cv2.imshow"), mock.patch("app.cv2.waitKey", return_value=-1), \
                mock.patch("app.cv2.getWindowProperty", return_value=1), mock.patch("app.setup_window"):
            run_stream(FakeCam(30), model, None, PlateStore(tmp, 30), Screen("x"))
        self.assertGreater(model.calls, 1)  # vẫn nhận diện tiếp sau lỗi


class OnePlateModel:
    """Một xe ở khung đầu, biến mất sau `frames` khung (frames=None: không bao giờ biến mất)."""

    def __init__(self, frames=None):
        self.frames, self.calls = frames, 0

    def track(self, frame):
        self.calls += 1
        return [((20, 20, 100, 50), 1, 0.9)] if self.frames is None or self.calls <= self.frames else []


class FixedReader:
    def __init__(self, text="51A12345"):
        self.text = text

    def read(self, crop):
        return self.text, None


class FakeLink:
    """Như SpeedLink nhưng không mở cổng COM; dùng ViolationMatcher thật."""

    def __init__(self, kmh=None, violation_kmh=None, wait_s=5):
        self.limit, self.kmh, self.sent, self.connected = 20, kmh, [], True
        self._m = ViolationMatcher(wait_s)
        if violation_kmh is not None:
            self.kmh = violation_kmh
            self._m.violation(violation_kmh, time.time())

    def pick(self, candidates, now):
        return self._m.pick(candidates, now)

    def send_plate(self, text, kmh, violation=True):
        self.sent.append((text, kmh, violation))


class TwoCarModel:
    """Xe gần (khung to, track 1) và xe xa (khung nhỏ, track 2) cùng lúc."""

    def track(self, frame):
        return [((10, 10, 110, 60), 1, 0.9), ((100, 5, 120, 12), 2, 0.9)]


class SeqReader:
    """Đọc ra biển theo cỡ ảnh cắt: ảnh to là xe gần."""

    def read(self, crop):
        return ("51A12345" if crop.shape[1] > 60 else "30A99999"), None


class IdSwitchModel:
    """Cùng một xe: track 1 ở 10 khung đầu, sau đó tracker đổi sang track 7."""

    def __init__(self):
        self.calls = 0

    def track(self, frame):
        self.calls += 1
        return [((20, 20, 100, 50), 1 if self.calls <= 10 else 7, 0.9)]


class TestSpeedMode(unittest.TestCase):
    def run_with(self, link, tmp, model=None, reader=None):
        """Trả các dòng trong CSDL; self.left_at_save = số khung video còn lại lúc mỗi lần lưu."""
        store, cam = PlateStore(tmp, 30), FakeCam(40)
        self.left_at_save = []
        real_save = store.save

        def save(*a, **kw):
            self.left_at_save.append(cam.n)
            return real_save(*a, **kw)

        store.save = save
        with mock.patch("app.cv2.imshow"), mock.patch("app.cv2.waitKey", return_value=-1), \
                mock.patch("app.cv2.getWindowProperty", return_value=1), mock.patch("app.setup_window"), \
                mock.patch.object(app.config, "TRACK_TIMEOUT_SECONDS", 0.05):
            run_stream(cam, model or OnePlateModel(), reader or FixedReader(), store, Screen("x"), sync=True,
                       link=link)
        if not os.path.exists(store.db_path):
            return []
        with closing(connect(store.db_path)) as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM luot_xe ORDER BY id")]

    def test_no_violation_is_saved_as_pass_with_speed(self):
        with tempfile.TemporaryDirectory() as tmp:
            link = FakeLink(kmh=12)
            rows = self.run_with(link, tmp)
            self.assertEqual([(r["plate"], r["toc_do_kmh"], r["vi_pham"]) for r in rows], [("51A12345", 12, 0)])
            self.assertEqual(link.sent, [("51A-123.45", 12, False)])

    def test_pass_saved_when_track_leaves(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = self.run_with(FakeLink(kmh=12), tmp, model=OnePlateModel(frames=8))
            self.assertEqual(len(rows), 1)
            self.assertGreater(self.left_at_save[0], 0)  # lưu lúc xe rời hình, khi video còn chạy (không phải lúc thoát)

    def test_speed_goes_to_nearest_car_only(self):
        # laser chỉ đo xe gần nhất (khung to nhất): xe xa không được gán tốc độ đó
        with tempfile.TemporaryDirectory() as tmp:
            rows = self.run_with(FakeLink(kmh=12), tmp, model=TwoCarModel(), reader=SeqReader())
            speeds = {r["plate"]: r["toc_do_kmh"] for r in rows}
            self.assertEqual(speeds, {"51A12345": 12, "30A99999": None})

    def test_new_track_id_after_violation_not_saved_as_pass(self):
        # tracker đổi ID của cùng xe sau khi đã lưu vi phạm: không thêm dòng "không vi phạm" và không gửi KVP đè XVP
        with tempfile.TemporaryDirectory() as tmp:
            link = FakeLink(violation_kmh=25)
            rows = self.run_with(link, tmp, model=IdSwitchModel())
            self.assertEqual([(r["plate"], r["vi_pham"]) for r in rows], [("51A12345", 1)])
            self.assertEqual(link.sent, [("51A-123.45", 25, True)])

    def test_violation_saved_once_and_sent(self):
        with tempfile.TemporaryDirectory() as tmp:
            link = FakeLink(violation_kmh=25)
            rows = self.run_with(link, tmp, model=OnePlateModel(frames=8))
            self.assertEqual([(r["plate"], r["toc_do_kmh"], r["vi_pham"]) for r in rows], [("51A12345", 25, 1)])
            self.assertEqual(link.sent, [("51A-123.45", 25, True)])

    def test_failed_violation_save_is_retried_never_downgraded(self):
        # lưu vi phạm lần đầu lỗi (CSDL khoá): khi xe rời hình phải lưu lại là VI PHẠM, không thành "không vi phạm"
        with tempfile.TemporaryDirectory() as tmp:
            calls = {"n": 0}
            real = PlateStore.save

            def flaky(self, *a, **kw):
                calls["n"] += 1
                if calls["n"] == 1:
                    raise OSError("database is locked")
                return real(self, *a, **kw)

            with mock.patch.object(PlateStore, "save", flaky):
                rows = self.run_with(FakeLink(violation_kmh=25), tmp, model=OnePlateModel(frames=8))
            self.assertEqual([(r["plate"], r["toc_do_kmh"], r["vi_pham"]) for r in rows], [("51A12345", 25, 1)])

    def test_violation_without_plate(self):
        with tempfile.TemporaryDirectory() as tmp:
            link = FakeLink(violation_kmh=25, wait_s=0)
            rows = self.run_with(link, tmp, reader=FixedReader("???"))  # không đọc được biển nào
            self.assertEqual(rows, [])
            self.assertEqual(link.sent, [("Khong doc", 25, True)])

    def test_without_link_saves_as_before(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = self.run_with(None, tmp)
            self.assertEqual([(r["plate"], r["toc_do_kmh"], r["vi_pham"]) for r in rows], [("51A12345", None, None)])


if __name__ == "__main__":
    unittest.main()
