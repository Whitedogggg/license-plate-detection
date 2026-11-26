"""Cắt vùng biển số và đọc chữ bằng model YOLO26 nhận diện từng ký tự (models/chars.pt).

Đã bỏ EasyOCR (2026-11-26): chars.pt đọc đúng 12/13 ảnh mẫu so với 9/13 và nhanh gấp 6, còn easyocr kéo theo
opencv-python-headless làm cửa sổ app không hiện được.
"""
import cv2
import numpy as np

from plate_text import is_valid, normalize

MIN_H, MIN_W = 8, 16
DESKEW_DEG = 5  # nghiêng hơn mức này thì xoay ảnh biển cho thẳng rồi đọc lại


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


# Model đọc ký tự (models/chars.pt) huấn luyện trên dataset fat-y39us/character-license-plate v1: tên class
# '0'..'29' là vị trí ký tự trong chuỗi này (xem bảng mẫu từng class, 2026-11-26). Không có R (biển rơ-moóc).
CHARS = "123456789ABCDEFGHKLMNPSTUVXYZ0"


def _rows(boxes) -> list[list]:
    """Chia ký tự thành 1 hoặc 2 dòng (trên trước), mỗi dòng xếp trái sang phải."""
    boxes = sorted(boxes, key=lambda b: (b[1] + b[3]) / 2)
    centers = [(b[1] + b[3]) / 2 for b in boxes]
    char_h = float(np.median([b[3] - b[1] for b in boxes]))
    gaps = [centers[i + 1] - centers[i] for i in range(len(centers) - 1)]
    split = max(range(len(gaps)), key=gaps.__getitem__) + 1 if gaps else 0
    # 2 dòng khi giữa hai nhóm có khoảng trống dọc lớn; biển 1 dòng nghiêng chỉ lệch dần từng chút
    rows = [boxes[:split], boxes[split:]] if gaps and gaps[split - 1] > 0.5 * char_h else [boxes]
    return [sorted(r, key=lambda b: b[0]) for r in rows]


def chars_to_text(boxes) -> tuple[str, int | None]:
    """[(x1, y1, x2, y2, ký_tự)] -> (chuỗi theo thứ tự đọc, số ký tự dòng trên nếu là biển 2 dòng)."""
    if not boxes:
        return "", None
    texts = ["".join(b[4] for b in r) for r in _rows(boxes)]
    return "".join(texts), (len(texts[0]) if len(texts) == 2 else None)


def tilt_angle(boxes) -> float:
    """Góc nghiêng (độ, dương = chữ đi xuống về bên phải) của dòng ký tự dài nhất; 0 nếu quá ít ký tự."""
    if len(boxes) < 3:
        return 0.0
    row = max(_rows(boxes), key=len)
    if len(row) < 3:
        return 0.0
    xs, ys = [(b[0] + b[2]) / 2 for b in row], [(b[1] + b[3]) / 2 for b in row]
    return float(np.degrees(np.arctan(np.polyfit(xs, ys, 1)[0])))


def rotate(img: np.ndarray, angle: float) -> np.ndarray:
    """Xoay ảnh biển quanh tâm cho thẳng, nới khung để không mất góc ký tự."""
    h, w = img.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    cos, sin = abs(m[0, 0]), abs(m[0, 1])
    nw, nh = int(h * sin + w * cos), int(h * cos + w * sin)
    m[0, 2] += nw / 2 - w / 2
    m[1, 2] += nh / 2 - h / 2
    return cv2.warpAffine(img, m, (nw, nh), borderMode=cv2.BORDER_REPLICATE)


class CharReader:
    """Đọc chữ bằng model YOLO26 phát hiện từng ký tự: read(crop) -> (chữ đã normalize, top_len)."""

    def __init__(self, path: str):
        from ultralytics import YOLO

        self.model = YOLO(path)

    def read(self, crop: np.ndarray) -> tuple[str, int | None]:
        if crop is None or crop.shape[0] < MIN_H or crop.shape[1] < MIN_W:
            return "", None
        text, top_len, angle = self._read(crop)
        if abs(angle) > DESKEW_DEG:
            # biển nghiêng: đọc lần 2 trên ảnh đã xoay thẳng (đo 2026-11-26: nghiêng 25° từ 2/12 lên 5–6/12 đúng)
            st_text, st_top, _ = self._read(rotate(crop, angle))
            if is_valid(st_text, st_top):
                return st_text, st_top
        if not is_valid(text, top_len):
            # biển xanh/đỏ chữ trắng: model học chủ yếu chữ đen nền sáng; đảo màu thì đọc đúng (ảnh 06_wiki)
            inv_text, inv_top, _ = self._read(255 - crop)
            if is_valid(inv_text, inv_top):
                return inv_text, inv_top
        # đã thử gộp "xoay + đảo màu" cho biển xanh nghiêng: trên 84 ảnh xoay đo 2026-11-26 không đúng thêm ảnh nào
        return text, top_len

    def _read(self, crop: np.ndarray) -> tuple[str, int | None, float]:
        """(chữ đã normalize, top_len, góc nghiêng ước lượng từ vị trí các ký tự)."""
        r = self.model.predict(crop, imgsz=320, conf=0.25, verbose=False)[0]
        boxes = [(*xyxy, CHARS[int(r.names[int(c)])]) for xyxy, c in zip(r.boxes.xyxy.tolist(), r.boxes.cls.tolist())]
        text, top_len = chars_to_text(boxes)
        return normalize(text), top_len, tilt_angle(boxes)
