"""Cắt vùng biển số, tách biển 2 dòng và đọc chữ bằng EasyOCR."""
import re

import cv2
import numpy as np

from config import EASYOCR_DIR, TWO_ROW_RATIO
from plate_text import cut_after_dot, normalize

ALLOWLIST = "0123456789ABCDEFGHKLMNPRSTUVXYZ.-"  # có R: biển rơ-moóc (vd. 61R-023.09)
ROW_HEIGHT = 64
MIN_H, MIN_W = 8, 16


def clamp_box(box, w: int, h: int, pad: float = 0.0):
    """Nới box thêm pad (tỉ lệ rộng/cao) mỗi phía, kẹp vào khung w x h; trả None nếu vùng rỗng."""
    x1, y1, x2, y2 = box
    px, py = (x2 - x1) * pad, (y2 - y1) * pad
    x1, y1, x2, y2 = (int(v) for v in (x1 - px, y1 - py, x2 + px, y2 + py))
    x1, x2 = max(0, x1), min(w, x2)
    y1, y2 = max(0, y1), min(h, y2)
    if x2 <= x1 or y2 <= y1:
        return None
    return x1, y1, x2, y2


def split_rows(crop: np.ndarray) -> list[np.ndarray]:
    h, w = crop.shape[:2]
    if w / h >= TWO_ROW_RATIO:
        return [crop]
    return [crop[: h // 2], crop[h // 2:]]


class PlateReader:
    def __init__(self):
        import easyocr  # nạp chậm (~vài giây), chỉ khi thật sự đọc chữ

        # bản .exe mang sẵn model (EASYOCR_DIR) để máy không có mạng vẫn chạy; bản dev dùng ~/.EasyOCR như cũ
        self.reader = easyocr.Reader(["en"], gpu=False, verbose=False, model_storage_directory=EASYOCR_DIR,
                                     download_enabled=EASYOCR_DIR is None)

    def read(self, crop: np.ndarray) -> tuple[str, int | None]:
        """Trả (chữ biển đã normalize, số ký tự dòng trên nếu là biển 2 dòng, ngược lại None)."""
        if crop is None or crop.shape[0] < MIN_H or crop.shape[1] < MIN_W:  # quá nhỏ để đọc, và tránh dòng cao 0 px khi tách
            return "", None
        rows = []
        for row in split_rows(crop):
            scale = ROW_HEIGHT / row.shape[0]
            row = cv2.resize(row, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
            gray = cv2.cvtColor(row, cv2.COLOR_BGR2GRAY)
            rows.append(cut_after_dot("".join(self.reader.readtext(gray, allowlist=ALLOWLIST, detail=0, paragraph=True))))
        # normalize chỉ bỏ ký tự ngoài [0-9A-Z] chứ không thêm/bớt chữ, nên độ dài dòng trên khớp với chuỗi kết quả
        top_len = len(re.sub(r"[^0-9A-Z]", "", rows[0].upper())) if len(rows) == 2 else None
        return normalize("".join(rows)), top_len
