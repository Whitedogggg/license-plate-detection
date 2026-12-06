"""Lưu ảnh biển số + ảnh toàn cảnh, ghi CSV, CSDL SQLite (output/bienso.db) và Excel đã định dạng (plates.xlsx).

Cùng biển trong khoảng chống trùng chỉ lưu 1 lần (vi phạm và không vi phạm tính riêng). Các hàm find/get/
recent_violations đọc CSDL cho trang web tra cứu.
"""
import csv
import os
import re
import sqlite3
import tempfile
import time
from contextlib import closing, suppress

import cv2
import numpy as np

from plate_text import format_plate

FIELDS = ["ngay", "gio", "plate", "display", "conf", "crop_path", "frame_path", "toc_do_kmh"]  # tốc độ: chỉ khi --serial

SCHEMA = """
CREATE TABLE IF NOT EXISTS luot_xe (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    thoi_diem  TEXT NOT NULL,  -- 'YYYY-MM-DD HH:MM:SS' theo giờ máy
    plate      TEXT NOT NULL,  -- 51F12345
    display    TEXT NOT NULL,  -- 51F-123.45
    conf       REAL NOT NULL,
    toc_do_kmh REAL,           -- NULL: không đo tốc độ
    nguong_kmh REAL,
    vi_pham    INTEGER,        -- 1 / 0; NULL: không đo tốc độ
    crop_path  TEXT NOT NULL,  -- tương đối so với thư mục output: chép cả thư mục sang máy khác vẫn mở được ảnh
    frame_path TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_luot_xe_plate ON luot_xe(plate);
"""


def connect(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, timeout=5)  # web đọc cùng lúc app ghi: chờ khoá tối đa 5 s thay vì lỗi ngay
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")  # web đọc không chặn app ghi (và ngược lại)
    conn.executescript(SCHEMA)
    return conn


def plate_key(text: str) -> str:
    """'51f-123.45' -> '51F12345': chỉ giữ chữ và số, nên không còn ký tự đặc biệt nào lọt vào LIKE."""
    return re.sub(r"[^0-9A-Z]", "", text.upper())


def find(conn: sqlite3.Connection, query: str, limit: int = 200) -> list[sqlite3.Row]:
    key = plate_key(query)
    if not key:
        return []
    return conn.execute("SELECT * FROM luot_xe WHERE plate LIKE ? ORDER BY id DESC LIMIT ?",
                        (f"%{key}%", limit)).fetchall()


def get(conn: sqlite3.Connection, row_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM luot_xe WHERE id = ?", (row_id,)).fetchone()


def recent_violations(conn: sqlite3.Connection, limit: int = 20) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM luot_xe WHERE vi_pham = 1 ORDER BY id DESC LIMIT ?", (limit,)).fetchall()


def violations(conn: sqlite3.Connection, ids: list[int] | None = None, plate: str | None = None,
               limit: int = 500) -> list[sqlite3.Row]:
    """Lượt VI PHẠM để xuất văn bản: theo danh sách id đã chọn, theo đúng một biển số, hoặc tất cả. Lấy `limit` lượt
    MỚI NHẤT (khi quá nhiều thì bỏ lượt cũ, không bỏ lượt mới), trả theo thứ tự thời gian (cũ trước)."""
    if ids is not None and not ids:
        return []
    sql, args = "SELECT * FROM luot_xe WHERE vi_pham = 1", []
    if ids is not None:
        sql += f" AND id IN ({','.join('?' * len(ids))})"  # chỉ ghép dấu ?, giá trị vẫn truyền bằng tham số
        args += ids
    if plate is not None:
        sql += " AND plate = ?"
        args.append(plate_key(plate))
    return conn.execute(sql + " ORDER BY id DESC LIMIT ?", (*args, limit)).fetchall()[::-1]


def overview(conn: sqlite3.Connection) -> tuple[int, int, int, float | None]:
    """(tổng lượt, số vi phạm, vi phạm hôm nay, tốc độ cao nhất) cho các thẻ số liệu ở trang chủ."""
    today = time.strftime("%Y-%m-%d")
    row = conn.execute("SELECT COUNT(*), COALESCE(SUM(vi_pham = 1), 0), "
                       "COALESCE(SUM(vi_pham = 1 AND thoi_diem >= ?), 0), MAX(toc_do_kmh) FROM luot_xe",
                       (today,)).fetchone()
    return row[0], row[1], row[2], row[3]


def recent_plates(conn: sqlite3.Connection, limit: int = 6) -> list[sqlite3.Row]:
    """Các biển khác nhau đi qua gần nhất (mới nhất trước), cho nút "biển gần đây"."""
    return conn.execute("SELECT plate, display, MAX(id) AS last FROM luot_xe GROUP BY plate ORDER BY last DESC LIMIT ?",
                        (limit,)).fetchall()


def suggest(conn: sqlite3.Connection, query: str, limit: int = 8) -> list[sqlite3.Row]:
    """Các biển khác nhau có chứa chuỗi đã gõ (gợi ý khi gõ / khi không tìm thấy)."""
    key = plate_key(query)
    if not key:
        return []
    return conn.execute("SELECT plate, display FROM luot_xe WHERE plate LIKE ? GROUP BY plate ORDER BY plate LIMIT ?",
                        (f"%{key}%", limit)).fetchall()


def summary(conn: sqlite3.Connection, query: str) -> tuple[int, int, float | None]:
    """(số lượt, số lần vi phạm, tốc độ cao nhất) của mọi lượt khớp, không bị giới hạn số dòng như find()."""
    row = conn.execute("SELECT COUNT(*), COALESCE(SUM(vi_pham = 1), 0), MAX(toc_do_kmh) FROM luot_xe WHERE plate LIKE ?",
                       (f"%{plate_key(query)}%",)).fetchone()
    return row[0], row[1], row[2]


def result_text(vi_pham) -> str:
    return "Không đo" if vi_pham is None else "VI PHẠM" if vi_pham else "Không vi phạm"


XLSX_COLUMNS = [  # (tiêu đề, độ rộng)
    ("STT", 6), ("Ngày", 12), ("Giờ", 10), ("Biển số", 14), ("Tốc độ (km/h)", 14), ("Ngưỡng (km/h)", 14),
    ("Kết quả", 15), ("Độ tin cậy", 12), ("Ảnh biển số", 14), ("Ảnh toàn cảnh", 15),
]


def build_xlsx(db_path: str):
    """Bảng Excel đã định dạng (openpyxl Workbook) của mọi lượt xe trong CSDL."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    with closing(connect(db_path)) as conn:
        rows = conn.execute("SELECT * FROM luot_xe ORDER BY id").fetchall()
    wb = Workbook()
    ws = wb.active
    ws.title = "Lượt xe"
    thin = Side(style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    center = Alignment(horizontal="center", vertical="center")
    ws.append([title for title, _ in XLSX_COLUMNS])
    for i, (_, width) in enumerate(XLSX_COLUMNS, start=1):
        c = ws.cell(1, i)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1E40AF")
        c.alignment, c.border = Alignment(horizontal="center", vertical="center", wrap_text=True), border
        ws.column_dimensions[c.column_letter].width = width
    ws.row_dimensions[1].height = 30
    red_fill, zebra = PatternFill("solid", fgColor="FEE2E2"), PatternFill("solid", fgColor="F8FAFC")
    for n, r in enumerate(rows, start=1):
        day, clock = r["thoi_diem"].split(" ")
        y, m, d = day.split("-")
        ws.append([n, f"{d}/{m}/{y}", clock, r["display"], r["toc_do_kmh"], r["nguong_kmh"], result_text(r["vi_pham"]),
                   r["conf"], "Mở ảnh", "Mở ảnh"])
        row = ws.max_row
        fill = red_fill if r["vi_pham"] else zebra if n % 2 == 0 else None
        for col in range(1, len(XLSX_COLUMNS) + 1):
            c = ws.cell(row, col)
            c.border, c.alignment = border, center
            if fill:
                c.fill = fill
        ws.cell(row, 4).font = Font(bold=True, name="Consolas")
        ws.cell(row, 5).number_format = ws.cell(row, 6).number_format = "0.0"
        ws.cell(row, 8).number_format = "0%"
        ws.cell(row, 7).font = Font(bold=True, color="B91C1C" if r["vi_pham"] else "15803D" if r["vi_pham"] == 0
                                    else "64748B")
        for col, path in ((9, r["crop_path"]), (10, r["frame_path"])):  # link tương đối: file xlsx nằm cạnh crops/
            ws.cell(row, col).hyperlink = path
            ws.cell(row, col).font = Font(color="1D4ED8", underline="single")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    return wb


def export_xlsx(db_path: str, xlsx_path: str) -> None:
    """Tạo lại toàn bộ file Excel từ CSDL (ghi ra file tạm rồi thay, để không bao giờ để lại file hỏng).

    shortcut: ghi lại cả file mỗi lần lưu (~vài chục ms với vài nghìn dòng), đủ cho demo; dữ liệu lớn thì chỉ xuất khi bấm.
    Ném PermissionError khi Excel đang mở file.
    """
    wb = build_xlsx(db_path)
    # tên tạm riêng mỗi lần: app (mỗi lần lưu) và web (/excel) xuất cùng lúc không ghi đè file tạm của nhau
    fd, tmp = tempfile.mkstemp(suffix=".xlsx", dir=os.path.dirname(xlsx_path) or ".")
    os.close(fd)
    try:
        wb.save(tmp)
        os.replace(tmp, xlsx_path)
    except BaseException:  # mọi lỗi (kể cả của openpyxl): không bỏ lại file tạm trong output/
        with suppress(OSError):
            os.remove(tmp)
        raise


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
        self.last_saved: dict[tuple, float] = {}  # (biển, vi_pham) -> lúc lưu
        self.csv_path = os.path.join(out_dir, "plates.csv")
        self.db_path = os.path.join(out_dir, "bienso.db")
        self.xlsx_path = os.path.join(out_dir, "plates.xlsx")
        self._xlsx_warned = False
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

    def recently_saved(self, plate: str, violation: bool | None, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        return now - self.last_saved.get((plate, violation), float("-inf")) < self.dedupe

    def save(self, plate: str, crop, frame, conf: float, now: float | None = None, top_len: int | None = None,
             speed_kmh: float | None = None, limit_kmh: float | None = None, violation: bool | None = None) -> bool:
        """violation: True/False khi có đo tốc độ, None khi không. Chống trùng tính riêng theo violation: xe vừa lưu
        lượt "không vi phạm" mà vi phạm ngay sau đó vẫn được lưu."""
        if not re.fullmatch(r"[0-9A-Z]+", plate):  # chữ biển đi vào tên file
            raise ValueError(f"Biển số không hợp lệ để lưu: {plate!r}")
        now = time.time() if now is None else now
        if self.recently_saved(plate, violation, now):
            return False

        stamp = time.strftime("%Y%m%d_%H%M%S", time.localtime(now))
        name = f"{stamp}_{plate}{'_vipham' if violation else ''}.jpg"  # khác tên lượt thường cùng giây
        crop_path = os.path.join(self.out_dir, "crops", name)
        frame_path = os.path.join(self.out_dir, "frames", name)
        try:  # đĩa đầy giữa chừng: imwrite có thể ném lỗi và để lại file cụt
            ok = imwrite(crop_path, crop) and imwrite(frame_path, frame)
        except Exception:
            ok = False
        if not ok:
            self._remove(crop_path, frame_path)
            raise OSError(f"Không ghi được ảnh vào {self.out_dir}")
        rel = lambda p: os.path.relpath(p, self.out_dir).replace("\\", "/")  # noqa: E731
        try:  # CSDL là nguồn chính (web tra cứu + Excel): ghi được CSDL mới tính là đã lưu
            with closing(connect(self.db_path)) as conn, conn:
                conn.execute(
                    "INSERT INTO luot_xe (thoi_diem, plate, display, conf, toc_do_kmh, nguong_kmh, vi_pham, crop_path,"
                    " frame_path) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)), plate, format_plate(plate, top_len),
                     conf, speed_kmh, limit_kmh, None if violation is None else int(violation), rel(crop_path),
                     rel(frame_path)))
        except Exception:
            self._remove(crop_path, frame_path)  # không để ảnh mồ côi; người gọi báo lỗi và lần sau thử lại
            raise
        self.last_saved[(plate, violation)] = now
        self._append_csv(now, plate, top_len, conf, crop_path, frame_path, speed_kmh)
        try:
            export_xlsx(self.db_path, self.xlsx_path)
            self._xlsx_warned = False
        except Exception as e:  # thường là Excel đang mở plates.xlsx; lượt xe đã nằm trong CSDL, lần lưu sau tạo lại
            if not self._xlsx_warned:
                print(f"⚠ Không cập nhật được {self.xlsx_path} ({e}). Nếu Excel đang mở file này thì đóng lại, "
                      "lần lưu sau tự cập nhật.")
                self._xlsx_warned = True
        return True

    @staticmethod
    def _remove(*paths: str) -> None:
        for p in paths:
            with suppress(OSError):
                os.remove(p)

    def _append_csv(self, now, plate, top_len, conf, crop_path, frame_path, speed_kmh) -> None:
        """plates.csv giữ cho tương thích bản cũ; lỗi ở đây (Excel đang mở file) chỉ làm lỡ một dòng CSV."""
        new_file = not os.path.exists(self.csv_path)
        try:
            with open(self.csv_path, "a", encoding="utf-8-sig" if new_file else "utf-8", newline="") as f:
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
        except OSError as e:
            print(f"⚠ Không ghi được {self.csv_path} ({e}; đang mở bằng Excel?). Biển {plate} vẫn đã lưu vào "
                  "bienso.db và plates.xlsx.")
