# Tra cứu vi phạm — plan thực hiện

**Spec:** `docs/superpowers/specs/2026-12-06-tra-cuu-vi-pham-design.md`. Người dùng đã giao toàn quyền: "ní làm hết luôn
nhé, không cần tôi duyệt gì nữa đâu".

**Kiến trúc:**
- `storage.PlateStore` làm nhiệm vụ lưu: ghi ảnh, CSV, thêm vào SQLite rồi tạo lại `plates.xlsx`. Các hàm đọc
  (`find`, `get`, `recent_violations`) cũng đặt ở đây.
- `web.py` chỉ đọc qua các hàm trên.
- `app.run_stream` quyết định lúc nào lưu theo phương án A.
- `ui.Screen` vẽ viền màu theo trạng thái vi phạm.

## Ràng buộc chung

- Không thêm package nào ngoài `openpyxl` (đã cài 3.1.5).
- Web chỉ nghe ở `127.0.0.1`, mọi truy vấn SQL đều dùng tham số, mọi chữ đưa ra HTML đều qua `html.escape`.
- Ảnh chỉ trả về khi đường dẫn đã resolve vẫn nằm trong `OUTPUT_DIR`.
- Chạy không có `--serial` thì vẫn lưu ngay khi chốt biển như cũ; tốc độ và vi phạm để NULL.

## Những chỗ dễ lỗi

1. Excel đang mở `plates.xlsx`: báo lỗi rồi bỏ qua, không làm sập app (`test_xlsx_locked`).
2. Ô tìm kiếm có ký tự HTML hoặc `%`: không chèn được mã và không làm hỏng câu SQL (`test_search_escapes`).
3. Đường dẫn ảnh trong CSDL trỏ ra ngoài `OUTPUT_DIR`: trả 404 (`test_image_outside_output_404`).
4. Track vi phạm sau đó biến mất: không lưu thêm một lượt "không vi phạm" (`test_violation_saved_once`).
5. Có vi phạm nhưng không đọc được biển: không ném `TypeError` (`test_violation_without_plate`).

### Việc 1: `config` + `storage` (SQLite + xlsx) + test
- [x] Thêm vào `config`: `DB_PATH`, `XLSX_PATH`, `LOCATION`, `WEB_PORT`.
- [x] `PlateStore.save(..., speed_kmh=None, limit_kmh=None, violation=None) -> bool`: ghi CSV như cũ, thêm dòng vào
  `luot_xe` (ảnh lưu đường dẫn tương đối), rồi gọi `export_xlsx`.
- [x] Thêm các hàm `find(conn, q)`, `get(conn, id)`, `recent_violations(conn, n)`, `export_xlsx(db_path, xlsx_path)`
  và `connect(db_path)`.
- [x] Test: ghi và đọc, tìm theo biển có dấu, Excel có tô màu, file Excel bị khóa.

### Việc 2: `app.run_stream` theo phương án A, sửa `send_plate`, thêm `--web` + test
- [x] Xe vi phạm thì lưu `violation=True`; track biến mất hoặc khi thoát thì lưu `violation=False` với tốc độ lớn
  nhất đã đo; đánh dấu track đã lưu.
- [x] Gọi `send_plate("Khong doc duoc", kmh)`. Sửa `FakeLink` và test của `speedlink` cho khớp.
- [x] `--web`: chạy `web.serve()` rồi thoát.

### Việc 3: `ui` viền đỏ/xanh + tốc độ + test
- [x] `add_saved(crop, plate, conf, kmh=None, violation=None)`. Thẻ lớn và thẻ lịch sử có viền RED hoặc GREEN, kèm
  dòng tốc độ và nhãn `VI PHẠM`.

### Việc 4: `web.py` + test + hướng dẫn
- [x] Các route: `/`, `/vi-pham/<id>`, `/anh/<id>/<crop|frame>`, `/excel`.
- [x] Test chạy trên cổng ngẫu nhiên.
- [x] Chụp ảnh desktop và mobile.
- [x] Cập nhật `requirements.txt` và `HUONG_DAN.md`.

## Kết quả (2026-12-06)

- 98/98 test đạt (`PYTHONIOENCODING=utf-8 .venv/Scripts/python -m unittest discover tests`).
- Chụp màn hình bằng Playwright, dữ liệu demo trong scratchpad (không ghi vào `output/` thật):
  - Trang tìm kiếm trên desktop 1366px: không tràn ngang.
  - Mobile 390px: mỗi lượt xe là một thẻ, nút cao 44px.
  - Trang văn bản A4: không lỗi console.
- Review `ecc:code-reviewer` (không có lỗi CRITICAL hay HIGH): đã sửa 4 lỗi MEDIUM:
  - Gán tốc độ cho xe gần nhất.
  - Tracker đổi ID không sinh thêm dòng.
  - Dọn track trước khi lưu.
  - File tạm Excel riêng cho mỗi lần xuất.
- Đã sửa thêm các ý LOW: kiểm tra Host, chỉ trả ảnh trong `crops/` và `frames/`, cập nhật các câu hướng dẫn cũ.
- Review `ecc:silent-failure-hunter`: 2 lỗi HIGH đã sửa:
  - Lưu vi phạm lỗi thì có thử lại.
  - Thứ tự ghi mới: ảnh, rồi CSDL, rồi CSV.
- Kiểm lại lần 2 lộ thêm 1 lỗi HIGH (vi phạm bị hạ thành "không vi phạm"), đã sửa và có test.
- Đổi hành vi: Excel khoá `plates.csv` thì lượt xe vẫn được lưu vào CSDL (trước đây bỏ cả lượt).
- **CHƯA THỬ THẬT:** STM32, camera ở chế độ `--serial`, bản `.exe`.
