"""Dữ liệu mẫu để thử trang web tra cứu khi chưa có xe chạy thật: python app.py --web --demo (BienSo.exe --web --demo).

Ghi vào thư mục riêng output_demo/ (không lẫn với output/ thật). Ảnh là ảnh thật trong samples/test_camera, biển số
là đáp án đúng trong samples/test_camera/DAP_AN.md; tốc độ là số giả lập, ngưỡng 20 km/h.
"""
import os
import time
from contextlib import closing

import config
from storage import PlateStore, connect, imread

DEMO_DIR = os.path.join(config.APP_DIR, "output_demo")
SAMPLES_DIR = os.path.join(config.APP_DIR, "samples", "test_camera")
LIMIT_KMH = 20

# (ảnh, biển, số ký tự dòng trên cho biển 2 dòng, [(mấy ngày trước, giờ, phút, km/h), ...])
SAMPLES = [
    ("01_wiki.jpg", "51A57276", 3, [(6, 7, 15, 26.4), (3, 17, 42, 14.2), (0, 8, 5, 31.8)]),
    ("02_wiki.jpg", "50LD05701", None, [(5, 9, 30, 22.6), (1, 18, 10, 17.0)]),
    ("04_wiki.jpg", "65P23212", 4, [(4, 6, 50, 28.9)]),
    ("05_wiki.jpg", "51G65655", None, [(2, 12, 20, 15.5), (0, 9, 45, 18.3)]),
    ("06_wiki.jpg", "65A00450", None, [(3, 10, 0, 12.8)]),
    ("09_wiki.jpg", "30N9357", None, [(2, 16, 35, 24.1)]),
    ("10_wiki.jpg", "57M1995", None, [(1, 7, 25, 19.6)]),
    ("11_duong.jpg", "29A87180", None, [(4, 13, 5, 16.4), (2, 8, 55, 11.9), (0, 10, 30, 13.7)]),
    ("12_duong.jpg", "30E50207", 3, [(1, 15, 15, 35.2), (0, 11, 0, 23.3)]),
    ("13_duong.jpg", "30E41231", 3, [(3, 7, 40, 16.8)]),
    ("14_duong.jpg", "30G19909", None, [(0, 20, 40, 19.9)]),
]


def seed_demo(out_dir: str = DEMO_DIR, samples_dir: str = SAMPLES_DIR) -> int:
    """Tạo dữ liệu mẫu nếu out_dir chưa có lượt xe nào. Trả số lượt đã thêm (0 nếu đã có sẵn dữ liệu)."""
    store = PlateStore(out_dir, dedupe_seconds=0)
    with closing(connect(store.db_path)) as conn:
        if conn.execute("SELECT COUNT(*) FROM luot_xe").fetchone()[0]:
            return 0
    midnight = time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1))
    passes = []
    for image, plate, top_len, times in SAMPLES:
        frame = imread(os.path.join(samples_dir, image))
        if frame is None:
            continue
        for days, hour, minute, kmh in times:
            when = midnight - days * 86400 + hour * 3600 + minute * 60
            if when > time.time():  # giờ chưa tới của hôm nay: lùi về hôm qua
                when -= 86400
            passes.append((when, plate, top_len, frame, kmh))
    for when, plate, top_len, frame, kmh in sorted(passes, key=lambda p: p[0]):  # id tăng theo thời gian như thật
        store.save(plate, frame, frame, 0.9, now=when, top_len=top_len, speed_kmh=kmh, limit_kmh=LIMIT_KMH,
                   violation=kmh > LIMIT_KMH)
    return len(passes)
