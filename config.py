import os
import sys

# Đường dẫn tính theo vị trí app, không theo thư mục đang đứng (mở .exe bằng shortcut vẫn đúng).
# Bản .exe (PyInstaller): dữ liệu đóng gói nằm trong sys._MEIPASS, còn kết quả ghi cạnh file .exe.
FROZEN = getattr(sys, "frozen", False)
APP_DIR = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(os.path.abspath(__file__))
BUNDLE_DIR = getattr(sys, "_MEIPASS", APP_DIR)

PLATE_MODEL = os.path.join(BUNDLE_DIR, "models", "plate.pt")
CHAR_MODEL = os.path.join(BUNDLE_DIR, "models", "chars.pt")  # đọc từng ký tự trên biển
OUTPUT_DIR = os.path.join(APP_DIR, "output")
CONF = 0.4
IMGSZ = 640
VOTES_TO_CONFIRM = 3
DEDUPE_SECONDS = 30
TRACK_TIMEOUT_SECONDS = 2
PLATE_REGEX = r"^\d{2}(?:[A-Z]{2}\d{5}|[A-Z]\d?\d{4,5})$"  # seri 2 chữ (LD, AB...) luôn đi kèm 5 số
ROBOFLOW_MODEL = "vietnam-license-plate-hjswj/2"
CAMERA_SIZE = (1280, 720)  # DroidCam xuất 720p; mặc định OpenCV chỉ xin 640x480
CLOUD_MAX_WIDTH = 640  # ảnh gửi lên Roboflow thu nhỏ còn rộng tối đa chừng này; tăng lên nếu biển ở xa bị bỏ sót
OCR_PAD = 0.06  # nới khung biển 6% mỗi phía trước khi đọc chữ; đo trên 2 ảnh mẫu: 0% đọc sai cả 2, 6% đúng cả 2
# Bắn tốc độ (--serial): STM32 + TFmini (UART1) gửi tốc độ qua UART2 (115200), app so sánh rồi gửi lại lên LCD 1602
SPEED_LIMIT_KMH = 20
SERIAL_BAUD = 115200  # USART2 của STM32 (bản Bienxe2: nối thẳng STM32 qua USB-TTL, không qua Arduino)
VIOLATION_WAIT_SECONDS = 5  # sau khi vi phạm, chờ tối đa chừng này để đọc được biển
LOCATION = "Cổng trường (điểm đo mô phỏng)"  # in trên thông báo vi phạm
WEB_PORT = 8000  # python app.py --web  ->  http://localhost:8000
