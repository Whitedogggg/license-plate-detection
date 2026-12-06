"""Giao diện cửa sổ: thanh trạng thái, khung + nhãn biển số, cột "Biển số mới nhất" và lịch sử.

Hệ màu/kiểu chữ theo ui-ux-pro-max (Real-Time Operations, Minimal/Swiss, dark): nền slate, xanh lá = tốt,
đỏ = lỗi, vàng = cần chú ý; trạng thái luôn có chữ kèm màu (không truyền tin chỉ bằng màu); biển số dùng font
monospace (Consolas) để 0/O, 8/B dễ phân biệt. Chữ vẽ bằng Pillow (cv2.putText không có dấu tiếng Việt).
"""
import time
from collections import deque
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

PANEL_W = 360
BAR_H = 48
FOOT_H = 34
NEW_SECONDS = 5  # biển vừa đọc trong khoảng này có nhãn "MỚI"
LOW_CONF = 0.6   # dưới mức này hiện "Kiểm tra lại"

# màu RGB (Pillow); OpenCV dùng _bgr()
BG = (15, 23, 42)
CARD = (27, 35, 54)
MUTED_BG = (39, 47, 66)
BORDER = (71, 85, 105)
TEXT = (248, 250, 252)
MUTED = (148, 163, 184)
GREEN = (34, 197, 94)
AMBER = (250, 204, 21)
RED = (239, 68, 68)
DARK = (15, 23, 42)

STATES = {  # trạng thái hiển thị ở thanh trên: (chữ, màu)
    "live": ("TRỰC TIẾP", GREEN),
    "error": ("LỖI NHẬN DIỆN · đang thử lại", RED),
    "image": ("CHẾ ĐỘ ẢNH", MUTED),
}
KEYS = {
    "live": [("Q", "Thoát"), ("S", "Chụp ảnh")],
    "error": [("Q", "Thoát"), ("S", "Chụp ảnh")],
    "image": [("Phím bất kỳ", "Ảnh tiếp"), ("Q", "Thoát")],
}
SPEED_COLORS = {"ok": GREEN, "idle": MUTED, "bad": RED, "error": RED}  # ô tốc độ ở thanh dưới (--serial)


def _font(name: str, size: int):
    try:
        return ImageFont.truetype(f"C:/Windows/Fonts/{name}", size)
    except OSError:  # máy không có font Windows: font mặc định (không có dấu nhưng không lỗi)
        return ImageFont.load_default(size)


def _bgr(rgb):
    return rgb[::-1]


def conf_color(conf: float):
    return GREEN if conf >= 0.8 else AMBER if conf >= LOW_CONF else RED


class Screen:
    def __init__(self, mode: str, history: int = 5):
        self.mode = mode
        self.recent = deque(maxlen=history)  # (ảnh thu nhỏ BGR, biển số, giờ, độ tin cậy, thời điểm); mới nhất đầu
        self.saved = 0
        self.f_title = _font("segoeuib.ttf", 18)
        self.f_text = _font("segoeui.ttf", 16)
        self.f_small = _font("segoeui.ttf", 14)
        self.f_tag = _font("segoeuib.ttf", 12)
        self.f_label = _font("consolab.ttf", 22)
        self.f_plate_big = _font("consolab.ttf", 36)
        self.f_plate = _font("consolab.ttf", 22)

    def add_saved(self, crop, plate: str, conf: float, kmh: float | None = None, violation: bool | None = None) -> None:
        """Gọi khi một biển vừa được lưu (có thể từ luồng nền: deque.appendleft an toàn giữa các luồng).
        violation: True = viền đỏ + "VI PHẠM", False = viền xanh, None = không đo tốc độ (kiểu cũ)."""
        self.recent.appendleft((crop.copy(), plate, time.strftime("%H:%M:%S"), conf, time.time(), kmh, violation))
        self.saved += 1

    def render(self, frame, boxes, fps: float | None, state: str = "live", info: str = "", speed=None) -> np.ndarray:
        """boxes: [(x1, y1, x2, y2), nhãn, đã_chốt]. Trả ảnh BGR rộng thêm PANEL_W bên phải.

        Mỗi khung chỉ dán chữ đã vẽ sẵn (_sprite) và cột phải đã vẽ sẵn (_panel); đổi cả ảnh sang Pillow mỗi
        khung tốn ~27 ms và làm hình camera tụt từ ~24 xuống ~10 hình/giây (đo 2026-11-26).
        """
        h, w = frame.shape[:2]
        canvas = np.empty((h, w + PANEL_W, 3), np.uint8)
        canvas[:, :w] = frame
        canvas[:, w:] = self._panel(h)
        for (x1, y1, x2, y2), label, done in boxes:
            self._box(canvas, x1, y1, x2, y2, label, done, w, h)
        self._top_bar(canvas, w, fps, state)
        self._bottom_bar(canvas, w, h, state, info, speed)
        return canvas

    def _box(self, canvas, x1, y1, x2, y2, label, done, w, h) -> None:
        color = _bgr(GREEN if done else AMBER)
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 2)
        c = max(8, min(28, (x2 - x1) // 4, (y2 - y1) // 3))  # góc nhấn đậm: dễ thấy trên hình rối
        for (px, py), (dx, dy) in (((x1, y1), (1, 1)), ((x2, y1), (-1, 1)), ((x1, y2), (1, -1)), ((x2, y2), (-1, -1))):
            cv2.line(canvas, (px, py), (px + dx * c, py), color, 5)
            cv2.line(canvas, (px, py), (px, py + dy * c), color, 5)
        alpha, _ = _sprite(label, self.f_label, DARK)
        th, tw = alpha.shape[0] + 12, alpha.shape[1] + 20
        ly = y1 - th - 4 if y1 - th - 4 >= BAR_H else min(y2 + 4, h - FOOT_H - th)  # sát thanh trên: xuống dưới
        lx = min(max(x1, 0), max(0, w - tw))
        cv2.rectangle(canvas, (lx, ly), (lx + tw, ly + th), color, -1)
        _blit(canvas, (alpha, _bgr(DARK)), lx + 10, ly + 6)

    def _top_bar(self, canvas, w, fps, state) -> None:
        _shade(canvas[:BAR_H, :w])
        cv2.line(canvas, (0, BAR_H - 1), (w - 1, BAR_H - 1), _bgr(BORDER), 1)
        x = _blit(canvas, _sprite("BIỂN SỐ XE", self.f_title, TEXT), 16, BAR_H // 2, center_y=True) + 20
        text, color = STATES.get(state, STATES["live"])
        pill = _sprite(text, self.f_tag, color)
        pw = pill[0].shape[1] + 34
        cv2.rectangle(canvas, (x, 12), (x + pw, BAR_H - 12), _bgr(MUTED_BG), -1)
        cv2.circle(canvas, (x + 14, BAR_H // 2), 5, _bgr(color), -1, cv2.LINE_AA)
        _blit(canvas, pill, x + 26, BAR_H // 2, center_y=True)
        stats = self.mode + (f"   ·   FPS {fps:.0f}" if fps is not None else "") + f"   ·   Đã lưu {self.saved}"
        _blit(canvas, _sprite(stats, self.f_small, MUTED), x + pw + 18, BAR_H // 2, center_y=True)
        clock = _sprite(time.strftime("%H:%M:%S   %d/%m/%Y"), self.f_text, TEXT)
        _blit(canvas, clock, w - clock[0].shape[1] - 16, BAR_H // 2, center_y=True)

    def _bottom_bar(self, canvas, w, h, state, info, speed=None) -> None:
        y0 = h - FOOT_H
        _shade(canvas[y0:h, :w])
        x = 12
        for key, action in KEYS.get(state, KEYS["live"]):
            cap = _sprite(key, self.f_tag, TEXT)
            kw = cap[0].shape[1] + 14
            cv2.rectangle(canvas, (x, y0 + 7), (x + kw, h - 7), _bgr(MUTED_BG), -1)
            cv2.rectangle(canvas, (x, y0 + 7), (x + kw, h - 7), _bgr(BORDER), 1)
            _blit(canvas, cap, x + 7, y0 + FOOT_H // 2, center_y=True)
            x = _blit(canvas, _sprite(action, self.f_small, MUTED), x + kw + 8, y0 + FOOT_H // 2, center_y=True) + 22
        right = w - 16
        if speed:  # (chữ, mức): ô viền màu sát phải, info lùi sang trái
            text, level = speed
            s = _sprite(text, self.f_label, SPEED_COLORS.get(level, MUTED))
            sw = s[0].shape[1]
            cv2.rectangle(canvas, (right - sw - 20, y0 + 3), (right, h - 3), _bgr(MUTED_BG), -1)
            cv2.rectangle(canvas, (right - sw - 20, y0 + 3), (right, h - 3), _bgr(SPEED_COLORS.get(level, BORDER)), 1)
            _blit(canvas, s, right - sw - 10, y0 + FOOT_H // 2, center_y=True)
            right -= sw + 20 + 16
        if info and right > x:
            s = _sprite(info, self.f_small, MUTED)
            _blit(canvas[:, :right], s, max(x, right - s[0].shape[1]), y0 + FOOT_H // 2, center_y=True)

    def _panel(self, h: int) -> np.ndarray:
        """Cột phải; chỉ vẽ lại khi có biển mới, khi nhãn MỚI hết hạn, hoặc khi đổi chiều cao."""
        recent = list(self.recent)  # chụp lại vì luồng nền có thể thêm trong lúc vẽ
        is_new = bool(recent) and time.time() - recent[0][4] < NEW_SECONDS
        key = (h, self.saved, is_new)
        if getattr(self, "_panel_key", None) == key:
            return self._panel_img
        img = Image.new("RGB", (PANEL_W, h), BG)
        d = ImageDraw.Draw(img)
        d.line((0, 0, 0, h), fill=BORDER)
        pad, cw = 16, PANEL_W - 32
        d.text((pad, 24), "BIỂN SỐ MỚI NHẤT", font=self.f_tag, fill=MUTED, anchor="lm")
        hero = recent[0] if recent else None
        status = hero[6] if hero else None  # True vi phạm / False không / None không đo tốc độ
        hero_h = 218 if hero is None or (hero[5] is None and status is None) else 238  # thêm dòng tốc độ
        if status is None:
            outline, width = (GREEN, 2) if is_new else (BORDER, 1)
        else:
            outline, width = (RED if status else GREEN), 3
        d.rounded_rectangle((pad, 40, pad + cw, 40 + hero_h), radius=10, fill=CARD, outline=outline, width=width)
        if hero is None:
            d.multiline_text((pad + 16, 60), "Chưa có biển nào.\n\nHướng camera vào biển số,\ngiữ yên 2–3 giây.",
                             font=self.f_text, fill=MUTED, spacing=6)
        else:
            crop, plate, when, conf, _, kmh, violation = hero
            _paste_fit(img, crop, pad + 12, 52, cw - 24, 96)
            d.text((pad + 12, 158), plate, font=self.f_plate_big, fill=TEXT)
            meta_y = 206
            if hero_h > 218:
                speed = "-- km/h" if kmh is None else f"{kmh:.0f} km/h"
                d.text((pad + 12, 214), speed, font=self.f_plate, fill=RED if violation else GREEN, anchor="lm")
                meta_y = 246
            self._meta(d, pad + 12, meta_y, when, conf)
            right = pad + cw - 12
            if violation:  # chữ kèm màu: không truyền tin chỉ bằng màu viền
                right -= self._tag(d, right, 58, "VI PHẠM", RED, TEXT) + 6
            elif violation is False:
                right -= self._tag(d, right, 58, "ĐÚNG TỐC ĐỘ", GREEN, DARK) + 6
            if is_new:
                self._tag(d, right, 58, "MỚI", GREEN if violation is None else TEXT, DARK)
            if conf < LOW_CONF:
                self._tag(d, pad + cw - 12, meta_y - 9, "Kiểm tra lại", AMBER, DARK)
        hist_y = 40 + hero_h + 26
        rows = max(0, (h - hist_y - 30) // 78)
        older = recent[1:1 + rows]
        if older:
            d.text((pad, hist_y), f"LỊCH SỬ  ·  {self.saved} biển đã lưu", font=self.f_tag, fill=MUTED, anchor="lm")
            y = hist_y + 16
            for crop, plate, when, conf, _, kmh, violation in older:
                edge = None if violation is None else RED if violation else GREEN
                d.rounded_rectangle((pad, y, pad + cw, y + 68), radius=8, fill=CARD, outline=edge, width=2)
                _paste_fit(img, crop, pad + 8, y + 8, 92, 52)
                d.text((pad + 112, y + 8), plate, font=self.f_plate, fill=TEXT)
                self._meta(d, pad + 112, y + 46, when, conf)
                if conf < LOW_CONF:  # góc trên phải của thẻ, không đè lên số %
                    self._tag(d, pad + cw - 8, y + 8, "Kiểm tra lại", AMBER, DARK)
                elif edge is not None:  # tốc độ ở góc trên phải; "VP" kèm màu đỏ cho xe vi phạm
                    speed = ("-- km/h" if kmh is None else f"{kmh:.0f} km/h") + (" · VP" if violation else "")
                    d.text((pad + cw - 10, y + 19), speed, font=self.f_tag, fill=edge, anchor="rm")
                y += 78
        self._panel_key, self._panel_img = key, np.asarray(img)[:, :, ::-1].copy()
        return self._panel_img

    def _meta(self, d: ImageDraw.ImageDraw, x: int, y: int, when: str, conf: float) -> None:
        """Giờ đọc + thanh độ tin cậy + số %. Người gọi thêm nhãn "Kiểm tra lại" khi conf < LOW_CONF (chữ, không chỉ màu)."""
        d.text((x, y), when, font=self.f_small, fill=MUTED, anchor="lm")
        bx, bw = x + 70, 60
        d.rounded_rectangle((bx, y - 3, bx + bw, y + 3), radius=3, fill=MUTED_BG)
        d.rounded_rectangle((bx, y - 3, bx + max(6, int(bw * conf)), y + 3), radius=3, fill=conf_color(conf))
        d.text((bx + bw + 8, y), f"{conf:.0%}", font=self.f_small, fill=MUTED, anchor="lm")

    def _tag(self, d: ImageDraw.ImageDraw, right: int, top: int, text: str, bg, fg) -> int:
        """Nhãn bo góc canh phải tại `right`; trả độ rộng để đặt nhãn kế bên."""
        l, t, r, b = d.textbbox((0, 0), text, font=self.f_tag)
        tw, th = r - l + 12, b - t + 8
        d.rounded_rectangle((right - tw, top, right, top + th), radius=5, fill=bg)
        d.text((right - tw + 6 - l, top + 4 - t), text, font=self.f_tag, fill=fg)
        return tw


def _paste_fit(img: Image.Image, crop, x: int, y: int, bw: int, bh: int) -> None:
    """Dán ảnh cắt biển số vừa khung bw x bh, giữ tỉ lệ, căn trái giữa."""
    h, w = crop.shape[:2]
    s = min(bw / max(w, 1), bh / max(h, 1))
    tw, th = max(1, int(w * s)), max(1, int(h * s))
    thumb = cv2.resize(crop, (tw, th), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    img.paste(Image.fromarray(thumb[:, :, ::-1]), (x, y + (bh - th) // 2))


def _shade(region: np.ndarray) -> None:
    """Nền tối mờ cho thanh trên/dưới để chữ đọc được trên mọi hình camera."""
    region[:] = (region * 0.25 + np.array(_bgr(BG)) * 0.75).astype(np.uint8)


@lru_cache(maxsize=512)
def _sprite(text: str, font, color) -> tuple[np.ndarray, tuple]:
    """Vẽ một dòng chữ bằng Pillow một lần: trả (độ trong 0..1 cỡ chữ, màu BGR) để dán nhanh bằng numpy."""
    l, t, r, b = font.getbbox(text)
    mask = Image.new("L", (max(1, r - l), max(1, b - t)), 0)
    ImageDraw.Draw(mask).text((-l, -t), text, font=font, fill=255)
    return np.asarray(mask, np.float32)[:, :, None] / 255.0, _bgr(color)


def _blit(canvas: np.ndarray, sprite, x: int, y: int, center_y: bool = False) -> int:
    """Dán chữ vào canvas tại (x, y), tự cắt phần tràn mép. Trả toạ độ x ngay sau chữ."""
    alpha, color = sprite
    sh, sw = alpha.shape[:2]
    if center_y:
        y -= sh // 2
    H, W = canvas.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + sw, W), min(y + sh, H)
    if x1 > x0 and y1 > y0:
        a = alpha[y0 - y:y1 - y, x0 - x:x1 - x]
        region = canvas[y0:y1, x0:x1]
        region[:] = (region * (1 - a) + np.array(color, np.float32) * a).astype(np.uint8)
    return x + sw


def setup_window(name: str, width: int, height: int) -> None:
    """Cửa sổ co giãn được, mặc định vừa màn hình (khung hình + cột bên phải có thể rộng hơn màn hình laptop)."""
    cv2.namedWindow(name, cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)
    try:
        import ctypes

        sw, sh = ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1)
        s = min(1.0, 0.92 * sw / width, 0.85 * sh / height)
    except (AttributeError, OSError):  # không phải Windows
        s = 1.0
    cv2.resizeWindow(name, int(width * s), int(height * s))
