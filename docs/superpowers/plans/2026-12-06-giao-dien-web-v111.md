# Dựng lại giao diện web tra cứu + tối ưu + phát hành v1.1.1

**Yêu cầu:** "ní sử dụng skill ui-ux-pro-max để dựng lại giao diện giúp tôi nhé, xong ní check lại 1 lần nữa xem còn cần
làm gì nữa không, tối ưu được thêm cái gì không, xong rồi build và up github giúp tôi, mà sao tôi thấy dung lượng của app
Bienxe2.zip này lại cao hơn app của mình nhỉ?"

**Mức 2:** một phân hệ (web tra cứu) gồm `web.py`, `storage.py`, test và hướng dẫn. Người dùng giao làm luôn, gồm cả build
và phát hành.

## Phân tích (graphify + đo thật)

- `index_page`, `rows_table`, `export_bar`, `notices_page` trong `web.py` chỉ do `route()` gọi. Các hàm đọc dữ liệu nằm ở
  `storage.py` (`graphify affected` đã xác nhận).
- Dung lượng (`pyi-archive_viewer`, 2026-12-06): `Bienxe2/app.exe` chứa 375 MB, bản v1.1.0 chứa 311 MB. Bản kia nặng hơn
  vì:
  - có `av.libs` 25 MB (PyAV, đi theo inference_sdk/supervision);
  - `torch` +16 MB và `scipy` +9 MB do khác phiên bản;
  - có `lxml`, `pywin32`.
- Tối ưu được: `polars` 49 MB chỉ dùng cho huấn luyện, vẽ biểu đồ và benchmark (import nằm trong hàm). Chặn `polars`
  rồi chạy nhận diện cùng ByteTrack trên 5 ảnh mẫu: đọc đúng 5/5.

## Thiết kế (ui-ux-pro-max: Accessible & Ethical, UX "No Results" + "Autocomplete" + "Bulk Actions")

- Dải tiêu đề lớn:
  - Ô tìm kiếm có gợi ý khi gõ (`<datalist>`, lấy từ `/api/goi-y`).
  - Các nút "biển gần đây".
  - Nhãn DỮ LIỆU MẪU khi chạy `--demo`.
- Trang chủ: 4 thẻ số liệu (tổng lượt, vi phạm, vi phạm hôm nay, tốc độ cao nhất) và danh sách vi phạm gần đây.
- Kết quả tìm:
  - Biển số vẽ như biển thật.
  - Tab lọc Tất cả / Vi phạm / Không vi phạm, lọc ngay trên trình duyệt.
  - Giữ nguyên ô chọn và phần xuất văn bản.
- Tìm không thấy: trang giữ nguyên, hiện thông báo kèm các biển gần giống (cùng 3 ký tự đầu).

## Việc

- [x] `storage`: `overview()`, `recent_plates()`, `suggest()`, kèm test.
- [x] `web.py`:
  - Giao diện mới và route `/api/goi-y`.
  - `/api/dem` trả thêm `goi_y`.
  - Nhãn "dữ liệu mẫu".
  - Test.
- [x] Bỏ `polars` khỏi `BienSo.spec`. Phiên bản v1.1.1. Cập nhật hướng dẫn.
- [x] Kiểm chứng:
  - 106+ test.
  - Playwright trên desktop 1366px và mobile 390px, không lỗi console.
  - In ra PDF mỗi văn bản đúng 1 trang.
- [x] Review bằng `ecc:code-reviewer`.
- [x] Build, chạy thử `.exe` (`--web --demo`, `--serial` với cổng sai), commit, push, phát hành v1.1.1, xoá v1.1.0.

## Kết quả (2026-12-06)

- 109/109 test đạt.
- Playwright:
  - Desktop 1366px và mobile 390px: không tràn ngang, không có vùng bấm nhỏ hơn 36px.
  - Tab lọc chạy đúng trên mobile; "Chọn tất cả" chỉ chọn các dòng đang hiện.
  - Tìm không thấy thì trang giữ nguyên và gợi ý biển gần giống.
  - In ra PDF: 7 vi phạm đúng 7 trang.
- `ecc:code-reviewer` không báo lỗi CRITICAL hay HIGH. Đã sửa đủ 3 lỗi MEDIUM và 3 lỗi LOW:
  - `[hidden]` trên mobile.
  - "Chọn tất cả" theo tab đang xem.
  - Xuất tối đa 500 lượt mới nhất, có cảnh báo khi chạm giới hạn.
  - Bỏ con số trên các nút xuất từng xe.
  - Bộ mẫu đủ 11 biển.
  - Báo lỗi khi dùng `--demo` mà không có `--web`.
- Build v1.1.1:
  - `BienSo.exe` 274 MB (v1.1.0: 327 MB), zip 279 MB (v1.1.0: 332 MB).
  - Chạy thử `.exe` thật với video 3 ảnh mẫu: lưu được 29A-871.80 và 30E-502.07.
  - `--web --demo`: mọi trang trả 200.
