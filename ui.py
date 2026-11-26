"""Giao diện cửa sổ: khung biển số, thanh trạng thái, cột "Biển số vừa đọc".

Chữ vẽ bằng Pillow vì cv2.putText không có dấu tiếng Việt; khung và nền vẽ bằng OpenCV cho nhanh.
"""
import time
from collections import deque
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

PANEL_W = 340
BAR_H = 40
THUMB_H, THUMB_W = 60, 120
ROW_H = 92

# màu RGB cho Pillow; bản BGR cho OpenCV lấy bằng [::-1]
BG = (17, 24, 39)
PANEL = (31, 41, 55)
DIVIDER = (55, 65, 81)
TEXT = (243, 244, 246)
MUTED = (156, 163, 175)
GREEN = (34, 197, 94)
AMBER = (250, 204, 21)
DARK = (17, 24, 39)


def _font(name: str, size: int):
    try:
        return ImageFont.truetype(f"C:/Windows/Fonts/{name}", size)
    except OSError:  # máy không có font Segoe UI: dùng font mặc định (không có dấu nhưng không lỗi)
        return ImageFont.load_default(size)


def _bgr(rgb):
    return rgb[::-1]


class Screen:
    def __init__(self, mode: str, history: int = 5):
        self.mode = mode
        self.recent = deque(maxlen=history)  # (ảnh thu nhỏ BGR, biển số, giờ, độ tin cậy); mới nhất đứng đầu
        self.saved = 0
        self.f_title = _font("segoeuib.ttf", 20)
        self.f_text = _font("segoeui.ttf", 16)
        self.f_small = _font("segoeui.ttf", 14)
        self.f_plate = _font("segoeuib.ttf", 22)
        self.f_label = _font("segoeuib.ttf", 20)

    def add_saved(self, crop, plate: str, conf: float) -> None:
        """Gọi khi một biển vừa được lưu (có thể từ luồng nền: deque.appendleft an toàn giữa các luồng)."""
        h, w = crop.shape[:2]
        tw = max(1, min(THUMB_W, round(w * THUMB_H / max(h, 1))))
        self.recent.appendleft((cv2.resize(crop, (tw, THUMB_H)), plate, time.strftime("%H:%M:%S"), conf))
        self.saved += 1

    def render(self, frame, boxes, fps: float | None, hint: str = "q / Esc: thoát    s: chụp ảnh") -> np.ndarray:
        """boxes: [(x1, y1, x2, y2), nhãn, đã_chốt]. Trả ảnh BGR rộng thêm PANEL_W bên phải.

        Mỗi khung chỉ dán chữ đã vẽ sẵn (_sprite) và cột bên phải đã vẽ sẵn (_panel); đổi cả ảnh sang Pillow
        mỗi khung tốn ~27 ms và làm hình camera tụt từ ~24 xuống ~10 hình/giây (đo 2026-11-26).
        """
        h, w = frame.shape[:2]
        canvas = np.empty((h, w + PANEL_W, 3), np.uint8)
        canvas[:, :w] = frame
        canvas[:, w:] = self._panel(h)
        for (x1, y1, x2, y2), _, done in boxes:
            cv2.rectangle(canvas, (x1, y1), (x2, y2), _bgr(GREEN if done else AMBER), 3)
        # thanh trạng thái trên và dòng gợi ý dưới: nền tối mờ để chữ đọc được trên mọi hình
        for y0, y1 in ((0, BAR_H), (h - 28, h)):
            strip = canvas[y0:y1, :w]
            strip[:] = (strip * 0.35 + np.array(_bgr(BG)) * 0.65).astype(np.uint8)
        cv2.circle(canvas, (17, BAR_H // 2), 5, _bgr(GREEN), -1, cv2.LINE_AA)  # chấm xanh: app đang chạy
        status = self.mode + (f"     FPS {fps:.1f}" if fps is not None else "") + f"     Đã lưu: {self.saved}"
        _blit(canvas, _sprite(status, self.f_text, TEXT), 32, BAR_H // 2, center_y=True)
        _blit(canvas, _sprite(hint, self.f_small, MUTED), 12, h - 14, center_y=True)
        for (x1, y1, x2, y2), label, done in boxes:
            alpha, color = _sprite(label, self.f_label, DARK)
            th, tw = alpha.shape[0] + 10, alpha.shape[1] + 16
            ly = y1 - th - 2 if y1 - th - 2 >= BAR_H else min(y2 + 2, h - th)  # sát thanh trạng thái: xuống dưới khung
            lx = min(max(x1, 0), w - tw)
            cv2.rectangle(canvas, (lx, ly), (lx + tw, ly + th), _bgr(GREEN if done else AMBER), -1)
            _blit(canvas, (alpha, color), lx + 8, ly + 5)
        return canvas

    def _panel(self, h: int) -> np.ndarray:
        """Cột "Biển số vừa đọc"; chỉ vẽ lại khi có biển mới hoặc đổi chiều cao."""
        key = (h, self.saved)
        if getattr(self, "_panel_key", None) == key:
            return self._panel_img
        # chụp lại vì luồng nền có thể thêm trong lúc vẽ; chỉ lấy số dòng vừa chiều cao ảnh
        recent = list(self.recent)[:max(0, (h - 64 - 28) // ROW_H)]
        img = Image.new("RGB", (PANEL_W, h), PANEL)
        d = ImageDraw.Draw(img)
        d.line((0, 0, 0, h), fill=DIVIDER)
        d.text((16, 22), "Biển số vừa đọc", font=self.f_title, fill=TEXT, anchor="lm")
        if not recent:
            d.multiline_text((16, 64), "Chưa có biển nào.\nHướng camera vào biển số,\ngiữ yên 2–3 giây.",
                             font=self.f_text, fill=MUTED, spacing=6)
        y = 64
        for thumb, plate, when, conf in recent:
            img.paste(Image.fromarray(thumb[:, :, ::-1]), (16, y))
            d.text((16 + THUMB_W + 12, y + 2), plate, font=self.f_plate, fill=TEXT)
            d.text((16 + THUMB_W + 12, y + 34), f"{when}  ·  {conf:.0%}", font=self.f_small, fill=MUTED)
            d.line((16, y + ROW_H - 12, PANEL_W - 16, y + ROW_H - 12), fill=DIVIDER)
            y += ROW_H
        self._panel_key, self._panel_img = key, np.asarray(img)[:, :, ::-1].copy()
        return self._panel_img


@lru_cache(maxsize=512)
def _sprite(text: str, font, color) -> tuple[np.ndarray, tuple]:
    """Vẽ một dòng chữ bằng Pillow một lần: trả (độ trong 0..1 cỡ chữ, màu BGR) để dán nhanh bằng numpy."""
    l, t, r, b = font.getbbox(text)
    mask = Image.new("L", (max(1, r - l), max(1, b - t)), 0)
    ImageDraw.Draw(mask).text((-l, -t), text, font=font, fill=255)
    return np.asarray(mask, np.float32)[:, :, None] / 255.0, _bgr(color)


def _blit(canvas: np.ndarray, sprite, x: int, y: int, center_y: bool = False) -> None:
    """Dán chữ vào canvas tại (x, y), tự cắt phần tràn mép."""
    alpha, color = sprite
    sh, sw = alpha.shape[:2]
    if center_y:
        y -= sh // 2
    H, W = canvas.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + sw, W), min(y + sh, H)
    if x1 <= x0 or y1 <= y0:
        return
    a = alpha[y0 - y:y1 - y, x0 - x:x1 - x]
    region = canvas[y0:y1, x0:x1]
    region[:] = (region * (1 - a) + np.array(color, np.float32) * a).astype(np.uint8)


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
