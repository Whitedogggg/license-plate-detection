# Thiết kế: lưu mọi lượt xe, Excel dễ nhìn, khung biển số có tốc độ, web tra cứu vi phạm

Ngày: 2026-12-06. Người dùng đã duyệt: phương án A ("lưu cả hai loại"), có ảnh lúc vi phạm, W1 + V1 + openpyxl
("theo ní cách nào ok thì làm").

## Yêu cầu (nguyên văn)

> - cập nhật giao diện file exel lại ở phần output/plates cho dễ nhìn nhé ní.
> - trên app phần khung "BIỂN SỐ MỚI NHẤT" hiện biển số xe cùng với vận tốc ở bên phải màn hình. biển nào vi phạm
>   thì ở góc phải màn hình thể hiện bằng viền màu đỏ. không vi phạm thì thể hiện bằng viền màu xanh.
> - tôi muốn 1 trang web có thể tra cứu vi phạm bằng cách nhập biển số xe sẽ hiện ra thông tin biển số xe đó bao
>   gồm ngày giờ, vận tốc vi phạm, xuất ra văn bản vi phạm nếu xe đó vi phạm … database … gọn nhẹ … giao diện thân
>   thiện dễ sử dụng.
> - phần trang web tra cứu thêm phần hình ảnh chụp lúc xe vi phạm vượt tốc độ luôn nhé, xong rồi làm theo A nhé.

## Hiện trạng

- Code hiện tại: commit `8507c8e`, kèm phần bạn người dùng sửa (bản Bienxe2) chưa commit.
  - Phần sửa này nối thẳng với STM32 qua USART2 ở baud 115200.
  - `send_plate(text, kmh)` gửi `"<biển>,XeViPham,v:<km/h> km/h"`.
  - Thanh dưới màn hình có ô tốc độ.
- Lỗi có sẵn:
  - `app.py:158` gọi `send_plate("Khong doc duoc")` thiếu `kmh` nên ném `TypeError`.
  - 3 test hỏng vì `send_plate` đổi số tham số.
- Lưu trữ: `PlateStore.save` ghi `output/plates.csv` cùng ảnh `crops/` và `frames/`. Đường dẫn ảnh là đường dẫn tuyệt đối.
- Chế độ `--serial`: chỉ lưu xe vi phạm. Khung bên phải chỉ vẽ biển đã lưu (`ui.py:74`, `ui.py:148`).

## Mục tiêu

1. **CSDL SQLite** `output/bienso.db`, bảng `luot_xe`, lưu **mọi** lượt xe đọc được biển.
   - Có tốc độ, ngưỡng và trạng thái vi phạm (1 hoặc 0); bằng NULL khi không đo tốc độ.
   - Đường dẫn ảnh lưu **tương đối** so với `OUTPUT_DIR`, để chép cả thư mục sang máy khác vẫn mở được.
2. **Excel** `output/plates.xlsx` được tạo lại sau mỗi lần lưu:
   - Tiêu đề in đậm trên nền xanh đậm, cố định dòng tiêu đề, có bộ lọc, cột vừa chữ.
   - Dòng vi phạm tô đỏ nhạt.
   - Có link mở ảnh.
   - Excel đang mở file thì báo một dòng và bỏ qua lần đó; CSDL và CSV vẫn được ghi.
3. **Khung "BIỂN SỐ MỚI NHẤT"**:
   - Hiện tốc độ dưới biển số, ví dụ `25 km/h`.
   - Vi phạm: viền **đỏ** đậm và nhãn `VI PHẠM`. Không vi phạm: viền **xanh**.
   - Không đo tốc độ: giữ kiểu cũ.
   - Các thẻ lịch sử cũng có viền theo màu đó.
4. **Chế độ `--serial`, lưu theo phương án A**:
   - Xe vi phạm: lưu ngay khi `ViolationMatcher` chọn xe, gắn `vi_pham=1`, gửi biển xuống LCD như bản bạn người dùng.
   - Xe không vi phạm: khi track biến mất khỏi hình (sau `TRACK_TIMEOUT_SECONDS`) hoặc khi thoát app, lưu với
     `vi_pham=0`. Tốc độ lấy là **tốc độ lớn nhất đo được trong lúc xe còn trên hình**, có thể trống nếu không có
     số đo nào.
   - Một track đã lưu thì không lưu lại lần nữa.
5. **Web tra cứu** `web.py`:
   - Chỉ dùng thư viện có sẵn của Python (`http.server`, `sqlite3`), chỉ nghe ở `127.0.0.1:8000`.
   - Chạy bằng `python web.py`, hoặc `BienSo.exe --web` / `python app.py --web`. Tự mở trình duyệt.
   - `/`: ô nhập biển số, chấp nhận gõ có hoặc không có dấu `-` và `.`, tìm theo một phần biển.
     - Bỏ trống ô tìm thì hiện 20 vi phạm gần nhất.
     - Có kết quả thì hiện thẻ tổng hợp (số lượt, số lần vi phạm, tốc độ cao nhất) và bảng các lượt: ảnh nhỏ, ngày
       giờ, tốc độ, ngưỡng, nhãn Vi phạm/Không vi phạm, nút "Xem văn bản" cho lượt vi phạm.
   - `/vi-pham/<id>`: thông báo vi phạm khổ A4.
     - Gồm số văn bản, thời gian, địa điểm (`config.LOCATION`), biển số, tốc độ đo, ngưỡng, mức vượt, ảnh toàn cảnh
       và ảnh biển số.
     - Ghi rõ "Văn bản mô phỏng phục vụ đồ án", không ghi mức tiền phạt.
     - Nút In / Lưu PDF dùng `window.print`; CSS `@media print` ẩn nút.
     - Lượt không vi phạm hoặc id không tồn tại trả 404.
   - `/anh/<id>/crop` và `/anh/<id>/frame`: trả ảnh, tra theo id trong CSDL. Đường dẫn phải nằm trong `OUTPUT_DIR`,
     nếu không trả 404.
   - `/excel`: tải file `plates.xlsx` mới tạo.
6. **Sửa lỗi** `send_plate("Khong doc duoc", kmh)` và cập nhật 3 test cho khớp `send_plate` mới.

## Không làm

- Không đăng nhập, không mở web ra mạng ngoài (chỉ localhost).
- Không ghi mức tiền phạt.
- Không chuyển dữ liệu `plates.csv` cũ vào CSDL.
- Không sửa firmware STM32.
- Không xóa `simulate_speed` của bạn người dùng: chỉ báo là hàm này đang hỏng, thiếu `import random`.
- CSV giữ nguyên các cột như cũ.

## Các phương án đã cân nhắc

| | Chọn | Bỏ |
|---|---|---|
| Lưu xe không vi phạm | **A: lưu mọi lượt** | B: chỉ lưu xe vi phạm (web không tra được xe không vi phạm) |
| CSDL | **SQLite** (có sẵn, 1 file) | MySQL hay PostgreSQL (phải cài server); chỉ dùng CSV (khó tìm kiếm, khó gắn trạng thái) |
| Web | **W1: thư viện có sẵn của Python** | W2: Flask (thêm package) |
| Văn bản | **V1: trang A4, in hoặc lưu PDF bằng trình duyệt** | V2: thư viện tạo docx/pdf (thêm package) |
| Excel | **openpyxl tạo `.xlsx`** | Giữ CSV (không định dạng được) |

## Giao diện web

Theo bộ thiết kế "Accessible & Ethical" của ui-ux-pro-max:
- Màu: primary `#1E40AF`, nền `#EFF6FF`, thẻ `#FFFFFF`, chữ `#1E3A8A`, chữ phụ `#475569`, viền `#BFDBFE`, đỏ `#DC2626`,
  xanh `#16A34A`.
- Font: `Segoe UI`, system-ui. Không dùng Atkinson vì font này không đủ dấu tiếng Việt và máy demo có thể không có mạng.
- Chữ 16px trở lên, viền focus rõ, chiều cao nút từ 44px, dùng được trên điện thoại (bảng cuộn ngang trong khung riêng).
- Không dùng emoji làm icon; icon là SVG viết thẳng trong trang.

## Kiểm chứng

- Unit test:
  - Ghi và đọc CSDL, đường dẫn tương đối, tìm theo biển có dấu.
  - Excel: tiêu đề, màu dòng vi phạm, xử lý khi file bị khóa.
  - Lưu theo phương án A: không vi phạm lưu khi track biến mất, vi phạm chỉ lưu 1 lần, nhánh "Khong doc duoc".
  - Màu viền khung bên phải.
  - Web chạy trên cổng ngẫu nhiên: tìm kiếm, chống chèn mã HTML, 404, chặn đường dẫn ảnh ra ngoài thư mục, tải Excel.
- Chụp ảnh trang web desktop và mobile bằng Playwright.
- **CHƯA THỬ THẬT:** phần cứng STM32.
