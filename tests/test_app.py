import tempfile
import time
import unittest
from unittest import mock

import numpy as np

from app import CloudDetector, open_source, pick_camera, run_stream
from storage import PlateStore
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
    OPEN = {0, 1}  # máy có webcam laptop (0) và DroidCam (1)

    def __init__(self, i, api=None):
        self.i = i

    def isOpened(self):
        return self.i in self.OPEN

    def release(self):
        pass


class TestPickCamera(unittest.TestCase):
    def test_enter_picks_last_camera(self):  # Enter: lấy camera cuối, thường là DroidCam
        with mock.patch("app.cv2.VideoCapture", FakeCapture), mock.patch("builtins.input", return_value=""):
            self.assertEqual(pick_camera(), "1")

    def test_choose_by_number_and_ignore_invalid(self):
        with mock.patch("app.cv2.VideoCapture", FakeCapture), mock.patch("builtins.input", return_value="0"):
            self.assertEqual(pick_camera(), "0")
        with mock.patch("app.cv2.VideoCapture", FakeCapture), mock.patch("builtins.input", return_value="7"):
            self.assertEqual(pick_camera(), "1")

    def test_no_camera_exits_with_message(self):
        with mock.patch("app.cv2.VideoCapture", FakeCapture), mock.patch.object(FakeCapture, "OPEN", set()):
            with self.assertRaises(SystemExit) as ctx:
                pick_camera()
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


if __name__ == "__main__":
    unittest.main()
