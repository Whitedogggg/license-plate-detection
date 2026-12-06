"""Trang web tra cứu vi phạm tốc độ, chỉ chạy trên máy này: http://localhost:8000

Chạy:  python web.py   hoặc   python app.py --web   (bản .exe: BienSo.exe --web)
Đọc CSDL output/bienso.db do app ghi (storage.py); chạy cùng lúc với app camera được. Chỉ dùng thư viện có sẵn
của Python (http.server + sqlite3), không cần cài gì thêm. Văn bản vi phạm là trang A4: bấm "In / Lưu PDF".
"""
import html
import io
import json
import os
import re
import sqlite3
import urllib.parse
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import config
from storage import (build_xlsx, connect, find, get, overview, plate_key, recent_plates, recent_violations, suggest,
                     summary, violations)

E = html.escape

CSS = """
:root { --primary:#1E40AF; --primary-hover:#1E3A8A; --primary-soft:#DBEAFE; --bg:#EFF6FF; --card:#FFFFFF;
  --text:#1E3A8A; --body:#0F172A; --muted:#475569; --border:#BFDBFE; --line:#E2E8F0; --red:#DC2626; --red-ink:#B91C1C;
  --red-bg:#FEF2F2; --green:#15803D; --ring:#1E40AF; --shadow:0 1px 2px rgba(15,23,42,.06), 0 8px 24px rgba(30,64,175,.08); }
* { box-sizing:border-box; }
[hidden] { display:none !important; }  /* thắng tr { display:block } của giao diện điện thoại */
body { margin:0; background:var(--bg); color:var(--body); font:16px/1.5 "Segoe UI",system-ui,-apple-system,Roboto,Arial,
  sans-serif; }
a { color:var(--primary); }
:focus-visible { outline:3px solid var(--ring); outline-offset:2px; }
.skip { position:absolute; left:-999px; } .skip:focus { left:16px; top:8px; background:#fff; padding:8px 12px; z-index:9; }
.sr-only { position:absolute; width:1px; height:1px; overflow:hidden; clip:rect(0 0 0 0); white-space:nowrap; }
.wrap { max-width:1120px; margin:0 auto; padding:0 16px; }
/* đầu trang + dải tìm kiếm cùng nền xanh đậm */
header.top { background:var(--primary); color:#fff; }
header.top .wrap { display:flex; align-items:center; justify-content:space-between; gap:12px; min-height:64px; }
.brand { display:flex; align-items:center; gap:10px; color:#fff; text-decoration:none; font-weight:700; font-size:18px; }
.brand .mark { display:grid; place-items:center; width:36px; height:36px; border-radius:10px; background:rgba(255,255,255,.14); }
.top-actions { display:flex; align-items:center; gap:10px; }
.demo-badge { display:inline-flex; align-items:center; min-height:32px; padding:0 12px; border-radius:999px; background:#FEF3C7;
  color:#92400E; font-size:13px; font-weight:800; letter-spacing:.4px; white-space:nowrap; }
.hero { background:var(--primary); color:#fff; padding:8px 0 64px; }
.hero-title { font-size:30px; line-height:1.25; margin:12px 0 6px; color:#fff; }
.hero-sub { color:var(--primary-soft); margin:0 0 18px; max-width:680px; }
.search { background:#fff; border-radius:16px; padding:12px; box-shadow:0 12px 32px rgba(15,23,42,.22); }
.search .row { display:flex; gap:10px; flex-wrap:wrap; }
.field { position:relative; flex:1 1 280px; display:flex; align-items:center; }
.field svg { position:absolute; left:14px; color:var(--muted); pointer-events:none; }
.search input { width:100%; min-height:54px; padding:0 14px 0 46px; font:inherit; font-size:20px; letter-spacing:.5px;
  border:2px solid var(--border); border-radius:12px; color:var(--body); background:#fff; }
.search input:focus { border-color:var(--primary); outline:none; box-shadow:0 0 0 3px var(--primary-soft); }
.search .hint { margin:8px 4px 0; }
.quick-row { display:flex; flex-wrap:wrap; gap:8px; align-items:center; margin-top:16px; color:var(--primary-soft);
  font-size:14px; }
.quick { display:inline-flex; align-items:center; min-height:36px; padding:0 12px; border-radius:999px; color:#fff;
  border:1px solid rgba(255,255,255,.45); text-decoration:none; font:700 15px Consolas,"Cascadia Mono",monospace; }
.quick:hover { background:rgba(255,255,255,.14); }
.btn { display:inline-flex; align-items:center; justify-content:center; gap:8px; min-height:44px; padding:0 18px;
  border-radius:10px; border:1px solid transparent; font:inherit; font-weight:600; cursor:pointer; text-decoration:none;
  transition:background-color .15s, border-color .15s, color .15s; white-space:nowrap; }
.btn-primary { background:var(--primary); color:#fff; } .btn-primary:hover { background:var(--primary-hover); }
.btn-search { min-height:54px; padding:0 24px; font-size:17px; }
.btn-light { background:#fff; color:var(--primary); border-color:var(--border); } .btn-light:hover { background:var(--primary-soft); }
.btn-ghost { background:transparent; color:#fff; border-color:rgba(255,255,255,.5); }
.btn-ghost:hover { background:rgba(255,255,255,.12); }
.btn:disabled { opacity:.5; cursor:not-allowed; }
main { margin-top:-40px; padding-bottom:48px; }
.card { background:var(--card); border:1px solid var(--border); border-radius:14px; padding:20px; box-shadow:var(--shadow); }
.hint { color:var(--muted); font-size:14px; margin:8px 0 0; }
h2 { font-size:21px; color:var(--text); margin:32px 0 12px; }
.alert { margin:12px 0 0; padding:12px 14px; border-radius:10px; background:#FEF3C7; color:#92400E;
  border:1px solid #FCD34D; font-weight:600; }
.alert .sugg { display:flex; flex-wrap:wrap; gap:8px; align-items:center; margin-top:8px; font-weight:500; }
.alert .sugg a { display:inline-flex; align-items:center; min-height:36px; padding:0 12px; border-radius:999px; background:#fff;
  border:1px solid #FCD34D; color:#92400E; text-decoration:none; font:700 15px Consolas,"Cascadia Mono",monospace; }
/* thẻ số liệu */
.kpis { display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:12px; }
.kpi { background:#fff; border:1px solid var(--border); border-radius:14px; padding:16px 18px; box-shadow:var(--shadow); }
.kpi .k { color:var(--muted); font-size:14px; } .kpi .v { font-size:30px; font-weight:800; color:var(--text); line-height:1.3; }
.kpi.bad .v { color:var(--red); }
/* biển số vẽ như biển thật: nền trắng, viền đen, chữ đậm đơn cách */
.bien-so { display:inline-block; background:#fff; color:#0F172A; border:2px solid #0F172A; border-radius:6px;
  padding:1px 10px; font:800 17px/1.5 Consolas,"Cascadia Mono",monospace; letter-spacing:1px; white-space:nowrap;
  box-shadow:inset 0 0 0 2px #fff, inset 0 0 0 3px #CBD5E1; }
.bien-so.lg { font-size:28px; padding:4px 18px; border-width:3px; border-radius:8px; }
.result-head { display:flex; flex-wrap:wrap; align-items:center; gap:12px 16px; margin:4px 0 16px; }
.result-head .lbl { color:var(--muted); font-size:14px; }
.tabs { display:inline-flex; flex-wrap:wrap; gap:4px; background:#fff; border:1px solid var(--border); border-radius:12px;
  padding:4px; margin:0 0 12px; }
.tab { min-height:40px; padding:0 14px; border:0; border-radius:8px; background:transparent; font:inherit; font-weight:600;
  color:var(--muted); cursor:pointer; transition:background-color .15s, color .15s; }
.tab:hover { background:var(--bg); color:var(--text); }
.tab[aria-pressed="true"] { background:var(--primary); color:#fff; }
/* bảng lượt xe */
.table-wrap { overflow-x:auto; background:#fff; border:1px solid var(--border); border-radius:14px; box-shadow:var(--shadow); }
table { width:100%; border-collapse:collapse; min-width:760px; }
th { text-align:left; font-size:14px; color:var(--muted); font-weight:600; background:#F8FAFC; padding:12px 14px;
  border-bottom:1px solid var(--line); }
td { padding:12px 14px; border-bottom:1px solid var(--line); vertical-align:middle; }
tbody tr:last-child td { border-bottom:0; }
tbody tr:hover td { background:#F8FAFF; }
tr.vp td { background:var(--red-bg); } tr.vp:hover td { background:#FEE2E2; }
tr.vp td:first-child { box-shadow:inset 4px 0 0 var(--red); }
.thumbs { display:flex; gap:8px; align-items:center; }
.thumbs img { display:block; width:112px; height:64px; object-fit:cover; border-radius:6px; border:1px solid var(--line);
  background:#F1F5F9; }
.thumbs .crop img { width:72px; height:36px; }
.nowrap { white-space:nowrap; } .sub { color:var(--muted); font-size:14px; }
.badge { display:inline-flex; align-items:center; gap:6px; padding:4px 10px; border-radius:999px; font-size:14px;
  font-weight:700; white-space:nowrap; }
.badge.bad { background:#FEE2E2; color:var(--red-ink); } .badge.ok { background:#DCFCE7; color:var(--green); }
.badge.none { background:#F1F5F9; color:var(--muted); }
.speed { font-weight:700; white-space:nowrap; } .speed.bad { color:var(--red); }
.empty { text-align:center; padding:40px 16px; color:var(--muted); }
.empty strong { display:block; color:var(--text); font-size:18px; margin-bottom:4px; }
/* xuất văn bản vi phạm */
.export { display:flex; flex-wrap:wrap; align-items:center; gap:10px 14px; margin:0 0 12px; padding:12px 14px;
  background:#fff; border:1px solid var(--border); border-radius:12px; }
.export .check { display:inline-flex; align-items:center; gap:8px; min-height:44px; font-weight:600; cursor:pointer; }
.export .spacer { flex:1 1 auto; }
.per-car { display:flex; flex-wrap:wrap; gap:8px; align-items:center; margin:0 0 12px; }
.per-car .k { color:var(--muted); font-size:14px; margin-right:4px; }
.chip { display:inline-flex; align-items:center; gap:6px; min-height:40px; padding:0 12px; border-radius:999px;
  background:#FEE2E2; color:var(--red-ink); font-weight:700; text-decoration:none; border:1px solid #FECACA; }
.chip:hover { background:#FECACA; }
input[type=checkbox] { width:20px; height:20px; accent-color:var(--primary); cursor:pointer; }
td.pick { width:44px; }
footer { color:var(--muted); font-size:14px; text-align:center; padding:24px 16px; }
@media (max-width:640px) {  /* điện thoại: mỗi lượt xe là một thẻ, không phải kéo ngang */
  .hero-title { font-size:24px; } .brand { font-size:16px; } .brand .mark { display:none; }
  header.top .wrap { flex-wrap:wrap; padding-top:8px; padding-bottom:8px; } .top-actions .btn { padding:0 12px; }
  .kpis { grid-template-columns:1fr 1fr; } .kpi { padding:12px 14px; } .kpi .v { font-size:22px; }
  table { min-width:0; } thead { display:none; } tr { display:block; border-bottom:1px solid var(--line); padding:6px 0; }
  tbody tr:last-child { border-bottom:0; } td { display:flex; justify-content:space-between; align-items:center; gap:12px;
  border:0; padding:6px 14px; text-align:right; } td::before { content:attr(data-label); color:var(--muted);
  font-size:14px; text-align:left; } td.nowrap { white-space:normal; } tr.vp td:first-child { box-shadow:none; }
  tr.vp { box-shadow:inset 4px 0 0 var(--red); } .btn-search { flex:1 1 100%; } }
@media (prefers-reduced-motion: reduce) { * { transition:none !important; } }
"""

NOTICE_CSS = """
body { background:#E2E8F0; } main { margin-top:0; padding-bottom:24px; }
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
.paper + .paper { margin-top:24px; }
@page { size:A4; margin:0; }
@media print { body { background:#fff; } .tools, .skip { display:none !important; } main { padding:0; }
  .paper { margin:0; box-shadow:none; width:auto; min-height:auto; padding:14mm 16mm 10mm; break-inside:avoid; }
  .paper + .paper { break-before:page; }
  /* ảnh giới hạn chiều cao để mỗi thông báo nằm gọn 1 trang A4 (đo 2026-12-06: không giới hạn thì 1 văn bản = 3 trang) */
  .photos img { max-height:70mm; width:auto; max-width:100%; margin:0 auto; object-fit:contain; }
  .doc-title { margin-top:14px; } .sign { margin-top:16px; } .facts th, .facts td { padding:7px 10px; } }
@media screen and (max-width:820px) { .paper { width:auto; min-height:0; margin:12px; padding:20px 16px; }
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


def status_key(vi_pham) -> str:
    return "vi-pham" if vi_pham == 1 else "khong"


def page(title: str, body: str, extra_css: str = "", top: bool = True, demo: bool = False) -> str:
    head = ""
    if top:
        badge_html = '<span class="demo-badge" title="Đang xem dữ liệu mẫu trong output_demo">DỮ LIỆU MẪU</span>' if demo else ""
        head = (f'<header class="top"><div class="wrap"><a class="brand" href="/"><span class="mark">{icon("gauge", 22)}'
                f'</span>Hệ thống giám sát tốc độ</a><div class="top-actions">{badge_html}'
                f'<a class="btn btn-ghost" href="/excel">{icon("download")}Tải Excel</a></div></div></header>')
    return (f'<!doctype html><html lang="vi"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><title>{E(title)}</title>'
            f'<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 24 24'
            f'%22%3E%3Ccircle cx=%2212%22 cy=%2212%22 r=%2211%22 fill=%22%231E40AF%22/%3E%3C/svg%3E">'
            f"<style>{CSS}{extra_css}</style></head><body>"
            f'<a class="skip" href="#noi-dung">Bỏ qua tới nội dung</a>{head}{body}</body></html>')


def rows_table(rows) -> str:
    """Bảng các lượt xe; lượt vi phạm có ô chọn (name="ids") để xuất văn bản theo lựa chọn."""
    out = []
    for r in rows:
        vp = r["vi_pham"] == 1
        clock, date = when(r["thoi_diem"]).split(" · ")
        speed = "—" if r["toc_do_kmh"] is None else f"{num(r['toc_do_kmh'])} km/h"
        limit = "—" if r["nguong_kmh"] is None else f"{num(r['nguong_kmh'])} km/h"
        action = (f'<a class="btn btn-light" href="/vi-pham/{r["id"]}">{icon("file")}Xem văn bản</a>' if vp
                  else '<span class="hint">—</span>')
        pick = (f'<input type="checkbox" name="ids" value="{r["id"]}" aria-label="Chọn lượt vi phạm '
                f'{E(r["display"])} lúc {E(clock)} {E(date)}">' if vp else "")
        out.append(
            f'<tr class="{"vp" if vp else ""}" data-status="{status_key(r["vi_pham"])}">'
            f'<td data-label="Chọn" class="pick">{pick}</td>'
            f'<td data-label="Ảnh chụp"><div class="thumbs"><a href="/anh/{r["id"]}/frame" target="_blank" rel="noopener">'
            f'<img src="/anh/{r["id"]}/frame" alt="Ảnh toàn cảnh xe {E(r["display"])}" loading="lazy"></a>'
            f'<a class="crop" href="/anh/{r["id"]}/crop" target="_blank" rel="noopener">'
            f'<img src="/anh/{r["id"]}/crop" alt="Ảnh biển số {E(r["display"])}" loading="lazy"></a></div></td>'
            f'<td data-label="Biển số"><span class="bien-so">{E(r["display"])}</span></td>'
            f'<td data-label="Thời gian" class="nowrap"><span>{E(clock)}<span class="sub" style="display:block">'
            f"{E(date)}</span></span></td>"
            f'<td data-label="Tốc độ"><span class="speed {"bad" if vp else ""}">{E(speed)}</span></td>'
            f'<td data-label="Ngưỡng" class="nowrap">{E(limit)}</td><td data-label="Kết quả">{badge(r["vi_pham"])}</td>'
            f'<td data-label="Văn bản">{action}</td></tr>')
    return ('<div class="table-wrap"><table><thead><tr><th scope="col"><span class="sub">Chọn</span></th>'
            '<th scope="col">Ảnh chụp</th><th scope="col">Biển số</th>'
            '<th scope="col">Thời gian</th><th scope="col">Tốc độ</th><th scope="col">Ngưỡng</th>'
            '<th scope="col">Kết quả</th><th scope="col">Văn bản</th></tr></thead><tbody>'
            + "".join(out) + "</tbody></table></div>")


def kpi(label: str, value, bad: bool = False) -> str:
    return f'<div class="kpi {"bad" if bad else ""}"><div class="k">{E(label)}</div><div class="v">{E(str(value))}</div></div>'


def export_bar(rows, all_href: str) -> str:
    """Xuất văn bản vi phạm: các lượt đã chọn, tất cả, hoặc từng xe. Trả "" khi không có lượt vi phạm nào."""
    per_car: dict[str, list] = {}
    for r in rows:
        if r["vi_pham"] == 1:
            per_car.setdefault(r["plate"], [r["display"], 0])[1] += 1
    if not per_car:
        return ""
    # không ghi số: chip xuất MỌI vi phạm của xe, còn bảng chỉ hiện các lượt gần đây
    chips = "".join(f'<a class="chip" href="/van-ban?bien={E(urllib.parse.quote(p))}" target="_blank" rel="noopener">'
                    f'{icon("file", 16)}{E(d)}</a>' for p, (d, _n) in per_car.items())
    return (f'<div class="export" role="group" aria-label="Xuất văn bản vi phạm">'
            f'<label class="check"><input type="checkbox" id="chon-tat-ca">Chọn tất cả vi phạm</label>'
            f'<span class="spacer"></span>'
            f'<button class="btn btn-primary" id="xuat-chon" type="submit" form="chon-xuat">{icon("print")}'
            f"Xuất văn bản đã chọn <span></span></button>"
            f'<a class="btn btn-light" href="{E(all_href)}" target="_blank" rel="noopener">{icon("file")}'
            f"Xuất tất cả vi phạm</a></div>"
            f'<div class="per-car"><span class="k">Xuất từng xe:</span>{chips}</div>')


def filter_tabs(rows) -> str:
    """Lọc ngay trên trình duyệt theo kết quả; chữ kèm số lượng (không truyền tin chỉ bằng màu)."""
    n_vp = sum(1 for r in rows if r["vi_pham"] == 1)
    tabs = [("tat-ca", "Tất cả", len(rows)), ("vi-pham", "Vi phạm", n_vp), ("khong", "Không vi phạm", len(rows) - n_vp)]
    return ('<div class="tabs" role="group" aria-label="Lọc lượt xe">' + "".join(
        f'<button type="button" class="tab" data-loc="{k}" aria-pressed="{"true" if k == "tat-ca" else "false"}">'
        f"{label} ({n})</button>" for k, label, n in tabs) + "</div>")


def selectable(rows, all_href: str, tabs: bool = False) -> str:
    """Thanh xuất + bảng nằm trong form gửi các id đã chọn tới /van-ban (mở tab mới để in)."""
    return ((filter_tabs(rows) if tabs else "") + export_bar(rows, all_href)
            + '<form id="chon-xuat" action="/van-ban" method="get" target="_blank">' + rows_table(rows) + "</form>")


SCRIPT = """<script>
(() => {
  const form = document.querySelector('form.search'), q = document.getElementById('q');
  const msg = document.getElementById('thong-bao'), list = document.getElementById('goi-y-bien');
  const plateLink = (text) => {  // dựng bằng DOM + textContent: chữ người dùng gõ không thành mã HTML
    const a = document.createElement('a'); a.href = '/?q=' + encodeURIComponent(text); a.textContent = text; return a;
  };
  // tìm không thấy: ở nguyên trang hiện tại, chỉ hiện thông báo (kèm biển gần giống) dưới ô tìm kiếm
  form.addEventListener('submit', async (e) => {
    const v = q.value.trim();
    if (!v) return;
    e.preventDefault();
    try {
      const d = await (await fetch('/api/dem?q=' + encodeURIComponent(v))).json();
      if (d.so_luot > 0) { location.href = '/?q=' + encodeURIComponent(v); return; }
      msg.replaceChildren('Không tìm thấy biển số "' + v + '". Kiểm tra lại biển số, hoặc xe chưa từng đi qua điểm đo.');
      if (d.goi_y && d.goi_y.length) {
        const row = document.createElement('div'); row.className = 'sugg';
        row.append('Có thể bạn muốn tìm:', ...d.goi_y.map(plateLink));
        msg.append(row);
      }
      msg.hidden = false;
      q.select();
    } catch (err) { form.submit(); }  // lỗi mạng: tìm kiểu thường (tải lại trang)
  });
  // gợi ý biển số khi đang gõ (chờ 200 ms sau phím cuối để không gọi liên tục)
  let timer;
  q.addEventListener('input', () => {
    msg.hidden = true;
    clearTimeout(timer);
    const v = q.value.trim();
    if (v.length < 2) return;
    timer = setTimeout(async () => {
      try {
        const d = await (await fetch('/api/goi-y?q=' + encodeURIComponent(v))).json();
        list.replaceChildren(...d.goi_y.map((t) => { const o = document.createElement('option'); o.value = t; return o; }));
      } catch (err) { /* gợi ý chỉ là tiện ích: lỗi thì bỏ qua */ }
    }, 200);
  });
  // phím "/" đưa con trỏ vào ô tìm kiếm
  document.addEventListener('keydown', (e) => {
    if (e.key === '/' && document.activeElement !== q && !e.target.closest('input, textarea')) { e.preventDefault(); q.focus(); }
  });
  // tab lọc Tất cả / Vi phạm / Không vi phạm
  const tabs = [...document.querySelectorAll('.tab[data-loc]')];
  tabs.forEach((t) => t.addEventListener('click', () => {
    tabs.forEach((x) => x.setAttribute('aria-pressed', String(x === t)));
    document.querySelectorAll('tr[data-status]').forEach((tr) => {
      tr.hidden = t.dataset.loc !== 'tat-ca' && tr.dataset.status !== t.dataset.loc;
      if (tr.hidden) tr.querySelectorAll('input[name=ids]').forEach((b) => { b.checked = false; });  // không xuất dòng đang ẩn
    });
    update();
  }));
  // chọn lượt vi phạm để xuất văn bản
  const all = document.getElementById('chon-tat-ca'), btn = document.getElementById('xuat-chon');
  const boxes = [...document.querySelectorAll('input[name=ids]')];
  const shown = () => boxes.filter((b) => !b.closest('tr').hidden);  // chỉ các dòng đang hiện (theo tab lọc)
  function update() {
    const n = boxes.filter((b) => b.checked).length, v = shown().length;
    if (btn) { btn.disabled = !n; btn.querySelector('span').textContent = n ? '(' + n + ')' : ''; }
    if (all) { all.checked = n > 0 && n === v; all.indeterminate = n > 0 && n < v; all.disabled = !v; }
  }
  if (all) all.addEventListener('change', () => { shown().forEach((b) => { b.checked = all.checked; }); update(); });
  boxes.forEach((b) => b.addEventListener('change', update));
  update();
})();
</script>"""


def hero(conn, q: str) -> str:
    recent = recent_plates(conn, 6)
    quick = "".join(f'<a class="quick" href="/?q={E(urllib.parse.quote(r["plate"]))}">{E(r["display"])}</a>'
                    for r in recent)
    return (f'<section class="hero"><div class="wrap">'
            f'<h1 class="hero-title">Tra cứu vi phạm tốc độ</h1>'
            f'<p class="hero-sub">Nhập biển số để xem các lần xe đi qua điểm đo: thời gian, tốc độ, ảnh chụp, '
            f"và xuất thông báo vi phạm.</p>"
            f'<form class="search" action="/" method="get" role="search">'
            f'<label for="q" class="sr-only">Biển số xe</label><div class="row"><span class="field">{icon("search")}'
            f'<input id="q" name="q" value="{E(q)}" placeholder="VD: 51F-123.45" autocomplete="off" '
            f'list="goi-y-bien" autofocus aria-describedby="goi-y"></span>'
            f'<button class="btn btn-primary btn-search" type="submit">Tra cứu</button></div>'
            f'<datalist id="goi-y-bien"></datalist>'
            f'<p class="hint" id="goi-y">Gõ đủ hoặc một phần biển số, có hay không có dấu "-" và "." đều được. '
            f'Nhấn phím <kbd>/</kbd> để tìm nhanh.</p>'
            f'<p class="alert" id="thong-bao" role="status" aria-live="polite" hidden></p>'
            f"</form>"
            + (f'<nav class="quick-row" aria-label="Biển số gần đây"><span>Biển gần đây:</span>{quick}</nav>' if recent else "")
            + "</div></section>")


def index_page(conn, q: str, demo: bool = False) -> str:
    if not q.strip():
        total, n_vp, today_vp, top = overview(conn)
        rows = recent_violations(conn)
        body = ('<div class="kpis">' + kpi("Tổng lượt xe", total) + kpi("Số vi phạm", n_vp, bad=n_vp > 0)
                + kpi("Vi phạm hôm nay", today_vp, bad=today_vp > 0)
                + kpi("Tốc độ cao nhất", f"{num(top)} km/h" if top is not None else "—") + "</div>"
                + "<h2>Vi phạm gần đây</h2>"
                + (selectable(rows, "/van-ban?tat_ca=1") if rows else
                   '<div class="card empty"><strong>Chưa có vi phạm nào</strong>'
                   "Khi app ghi nhận xe chạy quá tốc độ, lượt đó sẽ hiện ở đây.</div>"))
    else:
        rows = find(conn, q)
        if not rows:
            shown = plate_key(q) or q
            body = (f'<div class="card empty"><strong>Không tìm thấy biển số "{E(shown)}"</strong>'
                    f"Kiểm tra lại biển số, hoặc xe chưa từng đi qua điểm đo.</div>")
        else:
            total, n_vp, top = summary(conn, q)  # đếm bằng SQL: đúng cả khi bảng chỉ hiện 200 lượt
            plates = sorted({r["display"] for r in rows})
            head = (f'<span class="bien-so lg">{E(plates[0])}</span>' if len(plates) == 1 else
                    f'<span class="lbl">{len(plates)} biển số khớp với</span><span class="bien-so lg">{E(plate_key(q))}</span>')
            body = (f'<div class="card"><div class="result-head"><span class="lbl">Kết quả tra cứu</span>{head}</div>'
                    '<div class="kpis">' + kpi("Số lượt đi qua", total) + kpi("Số lần vi phạm", n_vp, bad=n_vp > 0)
                    + kpi("Tốc độ cao nhất", f"{num(top)} km/h" if top is not None else "—") + "</div></div>"
                    + "<h2>Lịch sử đi qua</h2>"
                    + selectable(rows, "/van-ban?q=" + urllib.parse.quote(q), tabs=True)
                    + (f'<p class="hint">Chỉ hiện {len(rows)} lượt mới nhất trên tổng {total} lượt.</p>'
                       if total > len(rows) else ""))
    return page("Tra cứu vi phạm tốc độ",
                hero(conn, q) + f'<main id="noi-dung"><div class="wrap">{body}</div></main>'
                f"<footer>Dữ liệu từ app nhận diện biển số · {E(config.LOCATION)}</footer>" + SCRIPT, demo=demo)


def notice_paper(r) -> str:
    """Một tờ A4 thông báo vi phạm cho một lượt."""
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
    return (
        f'<article class="paper">'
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
        f"</div></div></article>")


EXPORT_LIMIT = 500  # số văn bản tối đa mỗi lần xuất (mỗi văn bản kèm 2 ảnh)


def notices_page(rows, truncated: bool = False) -> str:
    """Trang in: một hoặc nhiều thông báo vi phạm, mỗi tờ sang trang mới khi in / lưu PDF."""
    plates = {r["plate"] for r in rows}
    back = "/?q=" + urllib.parse.quote(next(iter(plates))) if len(plates) == 1 else "/"
    count = f" ({len(rows)} văn bản)" if len(rows) > 1 else ""
    body = (f'<div class="tools"><a class="btn btn-light" href="{E(back)}">{icon("back")}Quay lại</a>'
            f'<button class="btn btn-primary" type="button" onclick="window.print()">{icon("print")}'
            f"In / Lưu PDF{count}</button></div>"
            + (f'<p class="tools" role="status" style="color:#92400E;font-weight:600">Chỉ xuất {EXPORT_LIMIT} lượt '
               f"vi phạm mới nhất. Muốn xuất các lượt cũ hơn thì tra theo từng biển số.</p>" if truncated else "")
            + '<main id="noi-dung">' + "".join(notice_paper(r) for r in rows) + "</main>")
    title = f"Thông báo vi phạm {rows[0]['display']}" if len(rows) == 1 else f"{len(rows)} thông báo vi phạm"
    return page(title, body, NOTICE_CSS, top=False)


def make_handler(out_dir: str, demo: bool = False):
    """demo: hiện nhãn DỮ LIỆU MẪU (python app.py --web --demo)."""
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

        def json(self, data: dict) -> None:
            self.send(200, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8",
                      {"Cache-Control": "no-store"})

        def html(self, text: str, status: int = 200) -> None:
            self.send(status, text.encode("utf-8"), "text/html; charset=utf-8")

        def not_found(self, msg: str = "Không tìm thấy trang này.") -> None:
            self.html(page("Không tìm thấy", f'<main id="noi-dung" style="margin-top:24px"><div class="wrap"><div class="card empty">'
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
                self.html(page("Cơ sở dữ liệu đang bận", '<main id="noi-dung" style="margin-top:24px"><div class="wrap"><div class="card empty">'
                               "<strong>Cơ sở dữ liệu đang bận</strong>Thử tải lại trang sau vài giây.</div></div></main>"),
                          503)
            except Exception as e:  # dữ liệu lạ (CSDL sửa tay...): trang báo lỗi thay vì cắt kết nối im lặng
                print(f"⚠ Trang tra cứu: lỗi {type(e).__name__}: {e}")
                self.html(page("Có lỗi", '<main id="noi-dung" style="margin-top:24px"><div class="wrap"><div class="card empty"><strong>Có lỗi '
                               'khi đọc dữ liệu</strong>Xem cửa sổ PowerShell đang chạy trang để biết chi tiết.</div>'
                               "</div></main>"), 500)

        def route(self, url) -> None:
            with closing(connect(db_path)) as conn:
                if url.path == "/":
                    q = urllib.parse.parse_qs(url.query).get("q", [""])[0][:40]
                    return self.html(index_page(conn, q, demo))
                if m := re.fullmatch(r"/vi-pham/(\d{1,9})", url.path):
                    r = get(conn, int(m.group(1)))
                    if r is None or r["vi_pham"] != 1 or r["toc_do_kmh"] is None or r["nguong_kmh"] is None:
                        return self.not_found("Không có văn bản vi phạm cho lượt này.")
                    return self.html(notices_page([r]))
                if url.path == "/van-ban":
                    return self.export(conn, urllib.parse.parse_qs(url.query))
                if url.path == "/api/dem":
                    q = urllib.parse.parse_qs(url.query).get("q", [""])[0][:40]
                    n = summary(conn, q)[0] if plate_key(q) else 0
                    # không thấy: gợi ý các biển cùng 3 ký tự đầu (thường là cùng tỉnh + seri)
                    hint = [r["display"] for r in suggest(conn, plate_key(q)[:3], 5)] if n == 0 and plate_key(q) else []
                    return self.json({"so_luot": n, "goi_y": hint})
                if url.path == "/api/goi-y":
                    q = urllib.parse.parse_qs(url.query).get("q", [""])[0][:40]
                    return self.json({"goi_y": [r["display"] for r in suggest(conn, q)]})
                if m := re.fullmatch(r"/anh/(\d{1,9})/(crop|frame)", url.path):
                    r = get(conn, int(m.group(1)))
                    if r is None:
                        return self.not_found()
                    return self.image(r[f"{m.group(2)}_path"])
                if url.path == "/excel":
                    return self.excel()
            return self.not_found()

        def export(self, conn, qs: dict) -> None:
            """/van-ban?ids=1&ids=5 (đã chọn) | ?bien=51F12345 (từng xe) | ?q=51F (mọi kết quả) | ?tat_ca=1 (tất cả)."""
            raw_ids = qs.get("ids", [])
            if raw_ids:
                ok = len(raw_ids) <= EXPORT_LIMIT and all(re.fullmatch(r"\d{1,9}", i) for i in raw_ids)
                rows = violations(conn, ids=[int(i) for i in raw_ids]) if ok else []
            elif qs.get("bien"):
                rows = violations(conn, plate=qs["bien"][0][:40])
            elif qs.get("q") and plate_key(qs["q"][0][:40]):
                rows = [r for r in find(conn, qs["q"][0][:40], limit=EXPORT_LIMIT) if r["vi_pham"] == 1][::-1]
            elif qs.get("tat_ca"):
                rows = violations(conn)
            else:
                rows = []
            rows = [r for r in rows if r["toc_do_kmh"] is not None and r["nguong_kmh"] is not None]
            if not rows:
                return self.not_found("Chưa chọn lượt vi phạm nào để xuất (lượt không vi phạm thì không có văn bản).")
            self.html(notices_page(rows, truncated=len(rows) >= EXPORT_LIMIT))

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


class Server(ThreadingHTTPServer):
    # Windows: SO_REUSEADDR (mặc định của HTTPServer) cho 2 server cùng nghe một cổng; mở trang lần 2 sẽ không báo lỗi
    # mà trình duyệt vào nhầm server cũ. Tắt đi để lần 2 báo "Không mở được cổng".
    allow_reuse_address = False
    daemon_threads = True


def serve(out_dir: str = config.OUTPUT_DIR, port: int = config.WEB_PORT, open_browser: bool = True,
          demo: bool = False) -> None:
    os.makedirs(out_dir, exist_ok=True)
    try:  # chỉ nghe ở 127.0.0.1: máy khác trong mạng không vào được
        server = Server(("127.0.0.1", port), make_handler(out_dir, demo))
    except OSError as e:
        raise SystemExit(f"Không mở được cổng {port} ({e}). Nếu trang tra cứu đã mở rồi thì vào http://localhost:{port}")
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
