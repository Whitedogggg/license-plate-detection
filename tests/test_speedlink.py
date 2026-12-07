import time
import unittest
from unittest import mock

import serial

from speedlink import SpeedLink, ViolationMatcher, cms_to_kmh, parse_speed


def wait_for(cond, timeout=2.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


class TestParse(unittest.TestCase):
    def test_parse_speed(self):
        self.assertEqual(parse_speed("RX: -650 cm/s "), -650)
        self.assertEqual(parse_speed("+12 cm/s"), 12)
        self.assertEqual(parse_speed("0 cm/s"), 0)
        self.assertIsNone(parse_speed("Mat ket noi"))
        self.assertIsNone(parse_speed("RX: abc"))
        self.assertIsNone(parse_speed(""))

    def test_kmh(self):
        self.assertAlmostEqual(cms_to_kmh(-556), 20.0, places=1)
        self.assertAlmostEqual(cms_to_kmh(650), 23.4, places=1)


class TestMatcher(unittest.TestCase):
    def test_no_violation_no_pick(self):
        self.assertIsNone(ViolationMatcher(5).pick([(100, True, "A")], now=0))

    def test_pick_immediately_largest(self):
        m = ViolationMatcher(5)
        m.violation(25, now=10)
        self.assertEqual(m.pick([(100, True, "nho"), (900, True, "to")], now=10), ((900, True, "to"), 25))
        self.assertIsNone(m.pick([(100, True, "nho")], now=10.1))  # phiên đã đóng

    def test_wait_then_pick(self):
        m = ViolationMatcher(5)
        m.violation(25, now=10)
        self.assertIsNone(m.pick([], now=12))
        self.assertEqual(m.pick([(50, True, "A")], now=14.9), ((50, True, "A"), 25))

    def test_largest_not_read_yet_waits_not_takes_smaller(self):
        # xe gần nhất (vi phạm) chưa đọc xong biển, xe xa đã đọc xong: không được phạt nhầm xe xa
        m = ViolationMatcher(5)
        m.violation(25, now=10)
        self.assertIsNone(m.pick([(900, False, "B"), (100, True, "A")], now=11))
        self.assertEqual(m.pick([(900, True, "B"), (100, True, "A")], now=12), ((900, True, "B"), 25))

    def test_largest_never_read_times_out(self):
        m = ViolationMatcher(5)
        m.violation(25, now=10)
        self.assertEqual(m.pick([(900, False, "B"), (100, True, "A")], now=15), (None, 25))

    def test_timeout(self):
        m = ViolationMatcher(5)
        m.violation(25, now=10)
        self.assertIsNone(m.pick([], now=14.9))
        self.assertEqual(m.pick([], now=15), (None, 25))
        self.assertIsNone(m.pick([], now=16))

    def test_second_violation_keeps_max_same_session(self):
        m = ViolationMatcher(5)
        m.violation(25, now=10)
        m.violation(30, now=13)  # không gia hạn phiên
        m.violation(22, now=14)
        self.assertEqual(m.pick([], now=15), (None, 30))


class TestSpeedLink(unittest.TestCase):
    def setUp(self):
        self.link = SpeedLink("loop://", 115200, limit_kmh=20, wait_s=5)

    def tearDown(self):
        self.link.close()

    def test_violation_from_serial(self):
        self.link.port.write(b"STM32 san sang\r\n-650 cm/s \r\n")
        self.assertTrue(wait_for(lambda: self.link.kmh is not None))
        self.assertAlmostEqual(self.link.kmh, 23.4, places=1)
        best, kmh = self.link.pick([(10, True, "A")], now=time.time())
        self.assertEqual(best, (10, True, "A"))

    def test_partial_line_on_timeout_is_joined(self):
        # readline hết timeout giữa dòng: phần đuôi "50 cm/s" không được hiểu thành 50 cm/s
        with mock.patch.object(self.link.port, "readline", side_effect=[b"-6", b"50 cm/s\n"] + [b""] * 1000):
            self.assertTrue(wait_for(lambda: self.link.kmh is not None))
        self.assertAlmostEqual(self.link.kmh, 23.4, places=1)

    def test_under_limit_is_not_violation(self):
        self.link.port.write(b"-320 cm/s\n")
        self.assertTrue(wait_for(lambda: self.link.kmh is not None))
        self.assertIsNone(self.link.pick([(10, True, "A")], now=time.time()))

    def test_send_plate_formats_lcd_1602_for_violation_and_pass(self):
        with mock.patch.object(self.link.port, "write") as w:
            self.link.send_plate("51A-123.45", 23.44, violation=True)
            self.link.send_plate("59X1-123.45", 12.0, violation=False)
            self.link.send_plate("30E-502.07", None, violation=False)
            self.link.send_plate("59-X1 123.45 rất dài quá", 25.0, violation=True)
        self.assertEqual(w.call_args_list[0].args[0], b"51A-123.45 XVP  v:23.4 km/h     \n")
        self.assertEqual(w.call_args_list[1].args[0], b"59X1-123.45 KVP v:12.0 km/h     \n")
        self.assertEqual(w.call_args_list[2].args[0], b"30E-502.07 KVP  v:-- km/h       \n")
        self.assertEqual(w.call_args_list[3].args[0], b"59-X1 123.45 XVPv:25.0 km/h     \n")
        for call in w.call_args_list:
            self.assertEqual(len(call.args[0]), 33)  # 16 + 16 ký tự LCD 1602 + '\n'

    def test_unplug_stops_quietly(self):
        with mock.patch.object(self.link.port, "readline", side_effect=serial.SerialException("unplugged")):
            self.assertTrue(wait_for(lambda: not self.link._thread.is_alive()))
        self.assertFalse(self.link.connected)
        self.assertIsNone(self.link.kmh)  # không hiện mãi tốc độ cũ như thể còn nối
        self.link.send_plate("51A12345", 25)  # cổng hỏng: chỉ báo, không ném lỗi


class TestOpen(unittest.TestCase):
    def test_open_error_lists_ports(self):
        with self.assertRaises(SystemExit) as cm:
            SpeedLink("COM_KHONG_CO", 115200, 20, 5)
        self.assertIn("COM_KHONG_CO", str(cm.exception.code))
        self.assertIn("Cổng đang có", str(cm.exception.code))


if __name__ == "__main__":
    unittest.main()
