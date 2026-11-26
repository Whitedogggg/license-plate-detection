import os
import sys

# Đường dẫn tính theo vị trí app, không theo thư mục đang đứng (mở .exe bằng shortcut vẫn đúng).
# Bản .exe (PyInstaller): dữ liệu đóng gói nằm trong sys._MEIPASS, còn kết quả ghi cạnh file .exe.
FROZEN = getattr(sys, "frozen", False)
APP_DIR = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(os.path.abspath(__file__))
BUNDLE_DIR = getattr(sys, "_MEIPASS", APP_DIR)

PLATE_MODEL = os.path.join(BUNDLE_DIR, "models", "plate.pt")
OUTPUT_DIR = os.path.join(APP_DIR, "output")
EASYOCR_DIR = os.path.join(BUNDLE_DIR, "easyocr_models") if FROZEN else None  # None: EasyOCR dùng ~/.EasyOCR
CONF = 0.4
IMGSZ = 640
TWO_ROW_RATIO = 2.0  # rộng/cao nhỏ hơn mức này coi là biển 2 dòng (xe máy)
VOTES_TO_CONFIRM = 3
DEDUPE_SECONDS = 30
TRACK_TIMEOUT_SECONDS = 2
PLATE_REGEX = r"^\d{2}[A-Z]{1,2}\d?\d{4,5}$"
ROBOFLOW_MODEL = "vietnam-license-plate-hjswj/2"
CAMERA_SIZE = (1280, 720)  # DroidCam xuất 720p; mặc định OpenCV chỉ xin 640x480
CLOUD_MAX_WIDTH = 640  # ảnh gửi lên Roboflow thu nhỏ còn rộng tối đa chừng này; tăng lên nếu biển ở xa bị bỏ sót
OCR_PAD = 0.06  # nới khung biển 6% mỗi phía trước khi đọc chữ; đo trên 2 ảnh mẫu: 0% đọc sai cả 2, 6% đúng cả 2
