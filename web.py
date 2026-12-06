"""Trang web tra cứu vi phạm tốc độ, chỉ chạy trên máy này: http://localhost:8000

Chạy:  python web.py   hoặc   python app.py --web   (bản .exe: BienSo.exe --web)
Đọc CSDL output/bienso.db do app ghi (storage.py); chạy cùng lúc với app camera được. Chỉ dùng thư viện có sẵn
của Python (http.server + sqlite3), không cần cài gì thêm. Văn bản vi phạm là trang A4: bấm "In / Lưu PDF".
"""
import html
import io
import os
import re
import sqlite3
import urllib.parse
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import config
from storage import build_xlsx, connect, find, get, plate_key, recent_violations, summary

E = html.escape

CSS = """
:root { --primary:#1E40AF; --primary-hover:#1E3A8A; --bg:#EFF6FF; --card:#FFFFFF; --text:#1E3A8A; --body:#0F172A;
  --muted:#475569; --border:#BFDBFE; --line:#E2E8F0; --red:#DC2626; --red-bg:#FEF2F2; --green:#15803D;
  --green-bg:#F0FDF4; --ring:#1E40AF; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--body); font:16px/1.5 "Segoe UI",system-ui,-apple-system,Roboto,Arial,
  sans-serif; }
a { color:var(--primary); }
:focus-visible { outline:3px solid var(--ring); outline-offset:2px; }
.skip { position:absolute; left:-999px; } .skip:focus { left:16px; top:8px; background:#fff; padding:8px 12px; }
header.top { background:var(--primary); color:#fff; }
.wrap { max-width:1080px; margin:0 auto; padding:0 16px; }
header.top .wrap { display:flex; align-items:center; justify-content:space-between; gap:12px; min-height:64px; }
.brand { display:flex; align-items:center; gap:10px; color:#fff; text-decoration:none; font-weight:700; font-size:18px; }
.btn { display:inline-flex; align-items:center; justify-content:center; gap:8px; min-height:44px; padding:0 18px;
  border-radius:10px; border:1px solid transparent; font:inherit; font-weight:600; cursor:pointer; text-decoration:none;
  transition:background-color .15s, border-color .15s; white-space:nowrap; }
.btn-primary { background:var(--primary); color:#fff; } .btn-primary:hover { background:var(--primary-hover); }
.btn-light { background:#fff; color:var(--primary); border-color:var(--border); } .btn-light:hover { background:#DBEAFE; }
.btn-ghost { background:transparent; color:#fff; border-color:rgba(255,255,255,.5); }
.btn-ghost:hover { background:rgba(255,255,255,.12); }
main { padding:24px 0 48px; }
.card { background:var(--card); border:1px solid var(--border); border-radius:14px; padding:20px; }
.search label { display:block; font-weight:700; color:var(--text); margin-bottom:6px; font-size:18px; }
.search .row { display:flex; gap:10px; flex-wrap:wrap; }
.search input { flex:1 1 260px; min-height:48px; padding:0 14px; font:inherit; font-size:20px; letter-spacing:.5px;
  border:2px solid var(--border); border-radius:10px; color:var(--body); background:#fff; }
.search input:focus { border-color:var(--primary); outline:none; box-shadow:0 0 0 3px #BFDBFE; }
.hint { color:var(--muted); font-size:14px; margin:8px 0 0; }
h1 { font-size:22px; color:var(--text); margin:28px 0 12px; }
.stats { display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:12px; margin-top:16px; }
.stat { background:#fff; border:1px solid var(--border); border-radius:12px; padding:14px 16px; }
.stat .k { color:var(--muted); font-size:14px; } .stat .v { font-size:26px; font-weight:700; color:var(--text); }
.stat.bad .v { color:var(--red); }
.plate { font-family:Consolas,"Cascadia Mono",monospace; font-weight:700; font-size:18px; letter-spacing:.5px;
  color:var(--body); white-space:nowrap; }
.table-wrap { overflow-x:auto; background:#fff; border:1px solid var(--border); border-radius:14px; }
table { width:100%; border-collapse:collapse; min-width:720px; }
th { text-align:left; font-size:14px; color:var(--muted); font-weight:600; background:#F8FAFC; padding:12px 14px;
  border-bottom:1px solid var(--line); }
td { padding:12px 14px; border-bottom:1px solid var(--line); vertical-align:middle; }
tr:last-child td { border-bottom:0; }
tr.vp td { background:var(--red-bg); }
.thumbs { display:flex; gap:8px; align-items:center; }
.thumbs img { display:block; width:112px; height:64px; object-fit:cover; border-radius:6px; border:1px solid var(--line);
  background:#F1F5F9; }
.thumbs .crop img { width:72px; height:36px; }
.nowrap { white-space:nowrap; } .sub { color:var(--muted); font-size:14px; }
.badge { display:inline-flex; align-items:center; gap:6px; padding:4px 10px; border-radius:999px; font-size:14px;
  font-weight:700; white-space:nowrap; }
.badge.bad { background:#FEE2E2; color:#B91C1C; } .badge.ok { background:#DCFCE7; color:var(--green); }
.badge.none { background:#F1F5F9; color:var(--muted); }
.speed { font-weight:700; white-space:nowrap; } .speed.bad { color:var(--red); }
.empty { text-align:center; padding:40px 16px; color:var(--muted); }
.empty strong { display:block; color:var(--text); font-size:18px; margin-bottom:4px; }
footer { color:var(--muted); font-size:14px; text-align:center; padding:24px 16px; }
@media (max-width:640px) {  /* điện thoại: mỗi lượt xe là một thẻ, không phải kéo ngang */
  table { min-width:0; } thead { display:none; } tr { display:block; border-bottom:1px solid var(--line); padding:6px 0; }
  tr:last-child { border-bottom:0; } td { display:flex; justify-content:space-between; align-items:center; gap:12px;
  border:0; padding:6px 14px; text-align:right; } td::before { content:attr(data-label); color:var(--muted);
  font-size:14px; text-align:left; } td.nowrap { white-space:normal; } .brand { font-size:16px; } }
@media (prefers-reduced-motion: reduce) { * { transition:none !important; } }
"""

NOTICE_CSS = """
body { background:#E2E8F0; }
.paper { background:#fff; width:210mm; min-height:297mm; margin:24px auto; padding:18mm 18mm 16mm; color:#0F172A;
  box-shadow:0 4px 24px rgba(15,23,42,.12); }
.tools { display:flex; gap:10px; justify-content:center; padding:16px; flex-wrap:wrap; }
.doc-head { display:flex; justify-content:space-between; gap:16px; font-size:14px; }
.doc-head .org { font-weight:700; text-transform:uppercase; }
.doc-title { text-align:center; margin:22px 0 4px; font-size:24px; font-weight:800; letter-spacing:.5px; color:#B91C1C; }
.doc-sub { text-align:center; font-style:italic; color:#475569; margin:0 0 18px; }
.sim { border:1px dashed #94A3B8; color:#475569; font-size:13px; padding:6px 10px; border-radius:6px; text-align:center;
  margin-bottom:18px; }
.facts { width:100%; border-collapse:collapse; min-width:0; }
.facts th, .facts td { border:1px solid #CBD5E1; padding:9px 12px; font-size:15px; background:#fff; }
.facts th { width:38%; color:#334155; background:#F8FAFC; font-weight:600; }
.facts tr:last-child td, .facts tr:last-child th { border-bottom:1px solid #CBD5E1; }
.facts .hl { color:#B91C1C; font-weight:800; }
.photos { display:grid; grid-template-columns:2fr 1fr; gap:12px; margin-top:16px; }
.photos figure { margin:0; } .photos img { width:100%; border:1px solid #CBD5E1; border-radius:4px; display:block; }
.photos figcaption { font-size:13px; color:#475569; margin-top:4px; text-align:center; }
.sign { display:flex; justify-content:flex-end; margin-top:28px; text-align:center; font-size:14px; }
.sign .who { font-weight:700; margin-top:4px; }
@page { size:A4; margin:0; }
@media print { body { background:#fff; } .tools, .skip { display:none !important; }
  .paper { margin:0; box-shadow:none; width:auto; min-height:auto; } }
@media (max-width:820px) { .paper { width:auto; min-height:0; margin:12px; padding:20px 16px; }
  .photos { grid-template-columns:1fr; } .doc-head { flex-direction:column; } }
"""

ICON = {  # Lucide (ISC), vẽ bằng nét để đổi màu theo chữ; aria-hidden vì luôn đi kèm chữ
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    "download": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/>',
    "print": '<path d="M6 9V2h12v7"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/>'
             '<path d="M6 14h12v8H6z"/>',
    "back": '<path d="m15 18-6-6 6-6"/>',
    "file": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/>'
            '<path d="M16 13H8"/><path d="M16 17H8"/>',
    "gauge": '<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
}


def icon(name: str, size: int = 20) -> str:
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICON[name]}</svg>')


def num(v) -> str:
    """26.4 -> '26,4'; 20.0 -> '20' (dấu phẩy thập phân kiểu Việt Nam)."""
    s = f"{v:.1f}"
    return (s[:-2] if s.endswith(".0") else s).replace(".", ",")


def when(thoi_diem: str) -> str:
    day, clock = thoi_diem.split(" ")
    y, m, d = day.split("-")
    return f"{clock} · {d}/{m}/{y}"


def badge(vi_pham) -> str:
    if vi_pham is None:
        return '<span class="badge none">Không đo tốc độ</span>'
    return '<span class="badge bad">Vi phạm</span>' if vi_pham else '<span class="badge ok">Không vi phạm</span>'


def page(title: str, body: str, extra_css: str = "", top: bool = True) -> str:
    head = ""
    if top:
        head = (f'<header class="top"><div class="wrap"><a class="brand" href="/">{icon("gauge", 26)}'
                f'Tra cứu vi phạm tốc độ</a><a class="btn btn-ghost" href="/excel">{icon("download")}Tải Excel</a>'
                f"</div></header>")
    return (f'<!doctype html><html lang="vi"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><title>{E(title)}</title>'
            f'<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 24 24'
            f'%22%3E%3Ccircle cx=%2212%22 cy=%2212%22 r=%2211%22 fill=%22%231E40AF%22/%3E%3C/svg%3E">'
            f"<style>{CSS}{extra_css}</style></head><body>"
            f'<a class="skip" href="#noi-dung">Bỏ qua tới nội dung</a>{head}{body}</body></html>')


def rows_table(rows) -> str:
    out = []
    for r in rows:
        vp = r["vi_pham"] == 1
        clock, date = when(r["thoi_diem"]).split(" · ")
        speed = "—" if r["toc_do_kmh"] is None else f"{num(r['toc_do_kmh'])} km/h"
        limit = "—" if r["nguong_kmh"] is None else f"{num(r['nguong_kmh'])} km/h"
        action = (f'<a class="btn btn-light" href="/vi-pham/{r["id"]}">{icon("file")}Xem văn bản</a>' if vp
                  else '<span class="hint">—</span>')
        out.append(
            f'<tr class="{"vp" if vp else ""}">'
            f'<td data-label="Ảnh chụp"><div class="thumbs"><a href="/anh/{r["id"]}/frame" target="_blank" rel="noopener">'
            f'<img src="/anh/{r["id"]}/frame" alt="Ảnh toàn cảnh xe {E(r["display"])}" loading="lazy"></a>'
            f'<a class="crop" href="/anh/{r["id"]}/crop" target="_blank" rel="noopener">'
            f'<img src="/anh/{r["id"]}/crop" alt="Ảnh biển số {E(r["display"])}" loading="lazy"></a></div></td>'
            f'<td data-label="Biển số"><span class="plate">{E(r["display"])}</span></td>'
            f'<td data-label="Thời gian" class="nowrap"><span>{E(clock)}<span class="sub" style="display:block">{E(date)}</span></span></td>'
            f'<td data-label="Tốc độ"><span class="speed {"bad" if vp else ""}">{E(speed)}</span></td>'
            f'<td data-label="Ngưỡng" class="nowrap">{E(limit)}</td><td data-label="Kết quả">{badge(r["vi_pham"])}</td>'
            f'<td data-label="Văn bản">{action}</td></tr>')
    return ('<div class="table-wrap"><table><thead><tr><th scope="col">Ảnh chụp</th><th scope="col">Biển số</th>'
            '<th scope="col">Thời gian</th><th scope="col">Tốc độ</th><th scope="col">Ngưỡng</th>'
            '<th scope="col">Kết quả</th><th scope="col">Văn bản</th></tr></thead><tbody>'
            + "".join(out) + "</tbody></table></div>")


def index_page(conn, q: str) -> str:
    form = (f'<form class="card search" action="/" method="get" role="search">'
            f'<label for="q">Biển số xe</label><div class="row">'
            f'<input id="q" name="q" value="{E(q)}" placeholder="VD: 51F-123.45" autocomplete="off" autofocus '
            f'aria-describedby="goi-y">'
            f'<button class="btn btn-primary" type="submit">{icon("search")}Tra cứu</button></div>'
            f'<p class="hint" id="goi-y">Nhập đủ hoặc một phần biển số, có hay không có dấu "-" và "." đều được.</p>'
            f"</form>")
    if not q.strip():
        rows = recent_violations(conn)
        body = "<h1>Vi phạm gần đây</h1>" + (rows_table(rows) if rows else
                                              '<div class="card empty"><strong>Chưa có vi phạm nào</strong>'
                                              "Khi app ghi nhận xe chạy quá tốc độ, lượt đó sẽ hiện ở đây.</div>")
    else:
        rows = find(conn, q)
        if not rows:
            shown = plate_key(q) or q
            body = (f'<h1>Kết quả cho "{E(shown)}"</h1><div class="card empty"><strong>Không tìm thấy biển số này'
                    f"</strong>Kiểm tra lại biển số, hoặc xe chưa từng đi qua điểm đo.</div>")
        else:
            total, n_violations, top_speed = summary(conn, q)  # đếm bằng SQL: đúng cả khi bảng chỉ hiện 200 lượt
            plates = sorted({r["display"] for r in rows})
            title = plates[0] if len(plates) == 1 else f"{len(plates)} biển số khớp với \"{plate_key(q)}\""
            body = (f'<h1>Kết quả: <span class="plate">{E(title)}</span></h1>'
                    f'<div class="stats"><div class="stat"><div class="k">Số lượt đi qua</div>'
                    f'<div class="v">{total}</div></div>'
                    f'<div class="stat {"bad" if n_violations else ""}"><div class="k">Số lần vi phạm</div>'
                    f'<div class="v">{n_violations}</div></div>'
                    f'<div class="stat"><div class="k">Tốc độ cao nhất</div>'
                    f'<div class="v">{num(top_speed) + " km/h" if top_speed is not None else "—"}</div></div></div>'
                    f"<h1>Lịch sử đi qua</h1>" + rows_table(rows)
                    + (f'<p class="hint">Chỉ hiện {len(rows)} lượt mới nhất trên tổng {total} lượt.</p>'
                       if total > len(rows) else ""))
    return page("Tra cứu vi phạm tốc độ",
                f'<main id="noi-dung"><div class="wrap">{form}{body}</div></main>'
                f"<footer>Dữ liệu từ app nhận diện biển số · {E(config.LOCATION)}</footer>")


def notice_page(r) -> str:
    over = r["toc_do_kmh"] - r["nguong_kmh"]
    day, clock = r["thoi_diem"].split(" ")
    y, m, d = day.split("-")
    facts = [
        ("Biển kiểm soát", f'<span class="plate">{E(r["display"])}</span>'),
        ("Thời gian vi phạm", f"{E(clock)} ngày {d}/{m}/{y}"),
        ("Địa điểm", E(config.LOCATION)),
        ("Hành vi vi phạm", "Điều khiển phương tiện chạy quá tốc độ quy định"),
        ("Tốc độ đo được", f'<span class="hl">{num(r["toc_do_kmh"])} km/h</span>'),
        ("Tốc độ cho phép", f"{num(r['nguong_kmh'])} km/h"),
        ("Vượt quá", f'<span class="hl">{num(over)} km/h</span>'),
        ("Thiết bị ghi nhận", "Cảm biến laser TFmini Plus + camera nhận diện biển số (YOLO)"),
    ]
    rows = "".join(f"<tr><th scope=\"row\">{k}</th><td>{v}</td></tr>" for k, v in facts)
    body = (
        f'<div class="tools"><a class="btn btn-light" href="/?q={urllib.parse.quote(r["plate"])}">{icon("back")}'
        f'Quay lại</a><button class="btn btn-primary" type="button" onclick="window.print()">{icon("print")}'
        f"In / Lưu PDF</button></div>"
        f'<main id="noi-dung" class="paper">'
        f'<div class="doc-head"><div><div class="org">Hệ thống giám sát tốc độ</div><div>{E(config.LOCATION)}</div>'
        f'</div><div>Số: {r["id"]:05d}/TB-VPTĐ</div></div>'
        f'<div class="doc-title">THÔNG BÁO VI PHẠM TỐC ĐỘ</div>'
        f'<p class="doc-sub">Về việc phương tiện chạy quá tốc độ cho phép</p>'
        f'<div class="sim">Văn bản mô phỏng phục vụ đồ án — không có giá trị pháp lý, không ghi mức xử phạt.</div>'
        f'<table class="facts"><tbody>{rows}</tbody></table>'
        f'<div class="photos"><figure><img src="/anh/{r["id"]}/frame" alt="Ảnh toàn cảnh lúc vi phạm">'
        f"<figcaption>Ảnh toàn cảnh lúc ghi nhận vi phạm</figcaption></figure>"
        f'<figure><img src="/anh/{r["id"]}/crop" alt="Ảnh biển số {E(r["display"])}">'
        f"<figcaption>Ảnh biển số</figcaption></figure></div>"
        f'<div class="sign"><div>Lập lúc {E(clock)} ngày {d}/{m}/{y}<div class="who">Hệ thống nhận diện tự động</div>'
        f"</div></div></main>")
    return page(f"Thông báo vi phạm {r['display']}", body, NOTICE_CSS, top=False)


def make_handler(out_dir: str):
    out_dir = os.path.realpath(out_dir)
    db_path = os.path.join(out_dir, "bienso.db")
    image_dirs = {os.path.join(out_dir, "crops"), os.path.join(out_dir, "frames")}

    class Handler(BaseHTTPRequestHandler):
        def send(self, status: int, body: bytes, ctype: str, headers: dict | None = None) -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def html(self, text: str, status: int = 200) -> None:
            self.send(status, text.encode("utf-8"), "text/html; charset=utf-8")

        def not_found(self, msg: str = "Không tìm thấy trang này.") -> None:
            self.html(page("Không tìm thấy", f'<main id="noi-dung"><div class="wrap"><div class="card empty">'
                                             f'<strong>{E(msg)}</strong><a href="/">Về trang tra cứu</a></div></div>'
                                             f"</main>"), 404)

        def do_GET(self) -> None:  # noqa: N802 (tên do http.server quy định)
            port = self.server.server_address[1]
            # chặn DNS rebinding: trang lạ trỏ tên miền của nó về 127.0.0.1 sẽ gửi Host khác localhost
            if self.headers.get("Host", "") not in (f"localhost:{port}", f"127.0.0.1:{port}"):
                return self.send(403, "Chỉ mở bằng http://localhost".encode("utf-8"), "text/plain; charset=utf-8")
            try:
                self.route(urllib.parse.urlsplit(self.path))
            except sqlite3.Error as e:  # CSDL đang bị khoá lâu / hỏng: báo rõ thay vì cắt kết nối im lặng
                print(f"⚠ Trang tra cứu: lỗi CSDL {e}")
                self.html(page("Cơ sở dữ liệu đang bận", '<main id="noi-dung"><div class="wrap"><div class="card empty">'
                               "<strong>Cơ sở dữ liệu đang bận</strong>Thử tải lại trang sau vài giây.</div></div></main>"),
                          503)
            except Exception as e:  # dữ liệu lạ (CSDL sửa tay...): trang báo lỗi thay vì cắt kết nối im lặng
                print(f"⚠ Trang tra cứu: lỗi {type(e).__name__}: {e}")
                self.html(page("Có lỗi", '<main id="noi-dung"><div class="wrap"><div class="card empty"><strong>Có lỗi '
                               'khi đọc dữ liệu</strong>Xem cửa sổ PowerShell đang chạy trang để biết chi tiết.</div>'
                               "</div></main>"), 500)

        def route(self, url) -> None:
            with closing(connect(db_path)) as conn:
                if url.path == "/":
                    q = urllib.parse.parse_qs(url.query).get("q", [""])[0][:40]
                    return self.html(index_page(conn, q))
                if m := re.fullmatch(r"/vi-pham/(\d{1,9})", url.path):
                    r = get(conn, int(m.group(1)))
                    if r is None or r["vi_pham"] != 1 or r["toc_do_kmh"] is None or r["nguong_kmh"] is None:
                        return self.not_found("Không có văn bản vi phạm cho lượt này.")
                    return self.html(notice_page(r))
                if m := re.fullmatch(r"/anh/(\d{1,9})/(crop|frame)", url.path):
                    r = get(conn, int(m.group(1)))
                    if r is None:
                        return self.not_found()
                    return self.image(r[f"{m.group(2)}_path"])
                if url.path == "/excel":
                    return self.excel()
            return self.not_found()

        def image(self, rel: str) -> None:
            path = os.path.realpath(os.path.join(out_dir, rel))
            # chỉ trả ảnh .jpg trong output/crops, output/frames: CSDL bị sửa tay cũng không đọc được file khác
            if (os.path.dirname(path) not in image_dirs or not path.lower().endswith(".jpg")
                    or not os.path.isfile(path)):
                return self.not_found("Không tìm thấy ảnh.")
            try:
                with open(path, "rb") as f:
                    data = f.read()
            except OSError:
                return self.not_found("Không đọc được ảnh.")
            self.send(200, data, "image/jpeg", {"Cache-Control": "max-age=3600"})

        def excel(self) -> None:
            buf = io.BytesIO()  # dựng trong bộ nhớ: luôn mới nhất, không đụng file plates.xlsx đang mở bằng Excel
            build_xlsx(db_path).save(buf)
            self.send(200, buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                      {"Content-Disposition": 'attachment; filename="tra_cuu_vi_pham.xlsx"'})

        def log_message(self, fmt, *args) -> None:  # không in mỗi request ra cửa sổ đen
            pass

    return Handler


def serve(out_dir: str = config.OUTPUT_DIR, port: int = config.WEB_PORT, open_browser: bool = True) -> None:
    os.makedirs(out_dir, exist_ok=True)
    try:  # chỉ nghe ở 127.0.0.1: máy khác trong mạng không vào được
        server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(out_dir))
    except OSError:
        raise SystemExit(f"Cổng {port} đang được dùng (trang tra cứu đã mở rồi?). Mở http://localhost:{port}")
    url = f"http://localhost:{port}"
    print(f"Trang tra cứu vi phạm: {url}   (dữ liệu: {out_dir})\nNhấn Ctrl+C để tắt.")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    serve()
