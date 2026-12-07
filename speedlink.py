"""Nối với STM32 + TFmini Plus + LCD 1602 qua cổng COM (USART2, baud 115200): đọc tốc độ, gửi biển số + tốc độ lên LCD.

Giao thức (mỗi gói một dòng ASCII):
  STM32 -> laptop: "-650 cm/s" / "+120 cm/s" / "0 cm/s"  ("-" lại gần, "+" ra xa)
  laptop -> STM32: 32 ký tự cố định + "\\n" (16 ký tự đầu = hàng 1, 16 ký tự sau = hàng 2 trên LCD 1602):
    Hàng 1: "<biển số> XVP" (vi phạm) hoặc "<biển số> KVP" (không vi phạm)
    Hàng 2: "v:25.4 km/h" (hoặc "v:-- km/h" nếu chưa đo được tốc độ)
"""
import re
import threading
import time

import serial
from serial.tools import list_ports

LCD_COLS = 16
_SPEED = re.compile(r"^(?:RX:\s*)?([+-]?\d+)\s*cm/s")


def parse_speed(line: str) -> int | None:
    """Tốc độ cm/s có dấu, hoặc None nếu dòng không phải gói tốc độ."""
    m = _SPEED.match(line.strip())
    return int(m.group(1)) if m else None


def cms_to_kmh(cms: int) -> float:
    # cả hai chiều đều tính: xe máy chỉ có biển sau nên xe chạy ra xa vẫn chụp được biển
    return abs(cms) * 0.036


class ViolationMatcher:
    """Một lần vi phạm mở một phiên chờ wait_s giây để chọn biển của xe gần nhất (khung biển to nhất)."""

    def __init__(self, wait_s: float):
        self.wait = wait_s
        self.kmh: float | None = None
        self.until = 0.0

    def violation(self, kmh: float, now: float) -> None:
        if self.kmh is None:
            self.kmh, self.until = kmh, now + self.wait
        else:  # vi phạm tiếp trong cùng phiên: cùng một xe, giữ tốc độ lớn nhất
            self.kmh = max(self.kmh, kmh)

    def pick(self, candidates: list, now: float):
        """candidates: mọi xe đang thấy, [(diện_tích, đã_đọc_xong_biển, ...)]. Xe to nhất chưa đọc xong thì chờ tiếp
        (không lấy xe nhỏ hơn đã đọc xong, để không phạt nhầm). Đóng phiên và trả (xe to nhất, km/h), hoặc
        (None, km/h) khi hết giờ mà xe đó vẫn chưa đọc được; None khi chưa có phiên hoặc còn đang chờ."""
        if self.kmh is None:
            return None
        best = max(candidates, key=lambda c: c[0], default=None)
        ready = best is not None and best[1]
        if not ready and now < self.until:
            return None
        kmh, self.kmh = self.kmh, None
        return (best if ready else None), kmh


def simulate_speed(self):
    speeds = [0, -650, -520, -300, 250, 450, 600]

    while not self._stop.is_set():
        cms = random.choice(speeds)

        print(f"[STM32 SIM] RX: {cms} cm/s")

        self.report(cms_to_kmh(cms), time.time())

        time.sleep(0.5)


class SpeedLink:
    def __init__(self, port: str, baud: int, limit_kmh: float, wait_s: float):
        try:  # serial_for_url nhận cả "COM5" lẫn "loop://" (test)
            # write_timeout: cáp lỏng không làm send_plate treo luồng nhận diện (và treo lúc thoát app)
            self.port = serial.serial_for_url(port, baud, timeout=0.5, write_timeout=1)
        except (serial.SerialException, ValueError) as e:
            ports = ", ".join(f"{p.device} ({p.description})" for p in list_ports.comports()) or "không có"
            raise SystemExit(f"Không mở được cổng {port}: {e}\nCổng đang có: {ports}\n"
                             "Nếu PuTTY / Serial Monitor đang mở cổng này thì đóng lại rồi chạy lại.")
        self.limit = limit_kmh
        self.kmh: float | None = None  # tốc độ mới nhất, để hiện lên màn hình
        self.connected = True
        self._matcher = ViolationMatcher(wait_s)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()

    def _read_loop(self) -> None:
        buf = b""
        while not self._stop.is_set():
            try:
                buf += self.port.readline()
            except (serial.SerialException, OSError) as e:
                self.connected, self.kmh = False, None
                if not self._stop.is_set():
                    print(f"⚠ Mất kết nối stm32 ({e}). Camera vẫn chạy nhưng không còn đo tốc độ.")
                return
            if not buf.endswith(b"\n"):  # readline hết timeout giữa dòng: gom tiếp, kẻo "-6" + "50 cm/s" thành 50
                buf = buf[-256:]  # dòng rác không có '\n' cũng không phình bộ nhớ
                continue
            raw, buf = buf, b""
            cms = parse_speed(raw.decode("ascii", "replace"))
            if cms is not None:
                self.report(cms_to_kmh(cms), time.time())

    def report(self, kmh: float, now: float) -> None:
        with self._lock:
            self.kmh = kmh
            if kmh > self.limit:
                self._matcher.violation(kmh, now)

    def pick(self, candidates: list, now: float):
        with self._lock:
            return self._matcher.pick(candidates, now)

    def send_plate(self, text: str, kmh: float | None, violation: bool = True) -> None:
        tag = "XVP" if violation else "KVP"
        line1 = f"{text[:LCD_COLS - len(tag) - 1]} {tag}"
        speed = "v:-- km/h" if kmh is None else f"v:{kmh:.1f} km/h"
        payload = f"{line1:<{LCD_COLS}}{speed[:LCD_COLS]:<{LCD_COLS}}\n"
        try:
            self.port.write(payload.encode("ascii", "replace"))
        except (serial.SerialException, OSError) as e:
            print(f"⚠ Không gửi được biển {text} xuống LCD: {e}")

    def close(self) -> None:
        self._stop.set()
        self.port.close()
        self._thread.join(timeout=1)
