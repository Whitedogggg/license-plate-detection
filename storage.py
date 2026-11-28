"""Lưu ảnh biển số + ảnh toàn cảnh và ghi CSV; cùng biển trong khoảng chống trùng chỉ lưu 1 lần."""
import csv
import os
import re
import time

import cv2
import numpy as np

from plate_text import format_plate

FIELDS = ["ngay", "gio", "plate", "display", "conf", "crop_path", "frame_path", "toc_do_kmh"]  # tốc độ: chỉ khi --serial


# cv2.imwrite/imread trên Windows không mở được đường dẫn có dấu (vd. "C:\Users\Nguyễn"): mã hoá trong bộ nhớ
# rồi để numpy đọc/ghi file, vì numpy dùng đường dẫn Unicode của Python.
def imwrite(path: str, img) -> bool:
    ok, buf = cv2.imencode(os.path.splitext(path)[1], img)
    if ok:
        buf.tofile(path)
    return ok


def imread(path: str):
    """Trả None nếu không đọc được, như cv2.imread."""
    try:
        return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
    except OSError:
        return None


class PlateStore:
    def __init__(self, out_dir: str, dedupe_seconds: int):
        self.out_dir = out_dir
        self.dedupe = dedupe_seconds
        self.last_saved: dict[str, float] = {}
        self.csv_path = os.path.join(out_dir, "plates.csv")
        self._set_aside_old_format()
        os.makedirs(os.path.join(out_dir, "crops"), exist_ok=True)
        os.makedirs(os.path.join(out_dir, "frames"), exist_ok=True)

    def _set_aside_old_format(self) -> None:
        """File CSV có tiêu đề cột khác FIELDS (bản cũ): đổi tên giữ lại, để không ghi lẫn hai kiểu cột."""
        if not os.path.exists(self.csv_path):
            return
        with open(self.csv_path, encoding="utf-8-sig", newline="") as f:
            header = next(csv.reader(f), None)
        if header != FIELDS:
            stamp = time.strftime("%Y%m%d_%H%M%S")
            os.rename(self.csv_path, os.path.join(self.out_dir, f"plates_cu_{stamp}.csv"))

    def save(self, plate: str, crop, frame, conf: float, now: float | None = None, top_len: int | None = None,
             speed_kmh: float | None = None) -> bool:
        if not re.fullmatch(r"[0-9A-Z]+", plate):  # chữ biển đi vào tên file
            raise ValueError(f"Biển số không hợp lệ để lưu: {plate!r}")
        now = time.time() if now is None else now
        if now - self.last_saved.get(plate, float("-inf")) < self.dedupe:
            return False

        stamp = time.strftime("%Y%m%d_%H%M%S", time.localtime(now))
        name = f"{stamp}_{plate}.jpg"
        crop_path = os.path.join(self.out_dir, "crops", name)
        frame_path = os.path.join(self.out_dir, "frames", name)
        new_file = not os.path.exists(self.csv_path)
        try:  # mở CSV trước khi ghi ảnh: Excel đang mở file thì bỏ qua cả lượt, không để lại ảnh lẻ
            f = open(self.csv_path, "a", encoding="utf-8-sig" if new_file else "utf-8", newline="")
        except PermissionError:
            print(f"⚠ Không ghi được {self.csv_path} (đang mở bằng Excel?). Đóng Excel đi; biển {plate} chưa được lưu.")
            return False
        with f:
            if not (imwrite(crop_path, crop) and imwrite(frame_path, frame)):
                raise OSError(f"Không ghi được ảnh vào {self.out_dir}")
            w = csv.DictWriter(f, fieldnames=FIELDS)
            if new_file:
                w.writeheader()
            w.writerow({
                "ngay": time.strftime("%d/%m/%Y", time.localtime(now)),
                "gio": time.strftime("%H:%M:%S", time.localtime(now)),
                "plate": plate,
                "display": format_plate(plate, top_len),
                "conf": f"{conf:.2f}",
                "crop_path": crop_path,
                "frame_path": frame_path,
                "toc_do_kmh": "" if speed_kmh is None else f"{speed_kmh:.1f}",
            })
        self.last_saved[plate] = now
        return True
