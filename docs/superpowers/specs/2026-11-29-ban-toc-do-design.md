# Thiết kế: nối app biển số với thiết bị đo tốc độ (STM32 + TFmini + Arduino LCD)

Ngày: 2026-11-29 · Phương án đã chọn: **A — app nói chuyện với Arduino qua cáp USB**

## Yêu cầu (nguyên văn, lời bạn của người dùng)

> "tôi dùng vi xử lý chính là stm32 + laser cảm biến tf mini plus để đo vận tốc của vật, xong tôi xuất lên lcd vận tốc
> … tôi đang muốn là mình truyền đc biển số xe từ phần mềm qua lcd của phần cứng bên tôi … khi tôi bắt đc vận tốc
> của 1 vật nào đó ví dụ quá 20km/h thì lcd của tôi sẽ xuất ra vận tốc của vật đó xong rồi camera sẽ chụp biển số xe
> xong xuất lên lcd luôn, còn ví dụ vận tốc không vi phạm thì lcd chỉ xuất vận tốc thôi phần mềm camera sẽ không lưu
> cái biển số xe đó nữa"

## Mục đích

Mô phỏng "bắn tốc độ" cho đồ án: phần cứng của bạn đo tốc độ, app trên laptop đọc biển. Chỉ xe vi phạm mới bị lưu
và hiện biển trên LCD.

## Hiện trạng (đọc từ repo leduycuong12345/LiDAR-TFmini-Plus, nhánh main = 3aa6b53, 27/11/2026)

```
TFmini ──USART1 (PA10)──► STM32F103C8 ──USART3 (PB10)──► Arduino D10 (SoftwareSerial 115200) ──I2C──► LCD 16x2 (0x27)
                               └──USART2 (PA2/PA3)──► USB-TTL ──► laptop (chỉ xem log)
```

- `Detect_LaiGan_Raxa_week4/Core/Src/main.c`: khoảng 0,84 s đo một lần. Kết quả gửi qua USART3 dạng
  `"-650 cm/s \n"`, trong đó `-` là vật lại gần, `+` là ra xa; khi không thấy vật hoặc vật đứng yên thì gửi `"0 cm/s \n"`.
- `DisplayBy_LCD_I2C1/Arduino/sketch_nov27c/sketch_nov27c.ino`:
  - Đọc từng dòng nhận được. Dòng có `|` thì phần trước hiện ở hàng 1, phần sau ở hàng 2.
  - Chỉ hiện khi nội dung khác lần trước.
  - In lại mỗi dòng ra USB dạng `RX: <dòng>` (Serial 9600).
  - Sau 5 s không nhận được gì thì hiện "Mat ket noi".
- App biển số (repo này):
  - `run_stream` trong `app.py` gom phiếu ở `Voter`; khi đã chốt được biển thì gọi `save_plate`, tức `PlateStore.save`
    (CSV + ảnh, chống trùng 30 s).
  - Hiện tại app lưu **mọi** biển đọc được.

## Mục tiêu

1. App đọc tốc độ từ cổng COM của Arduino.
2. Tốc độ lớn hơn ngưỡng (mặc định 20 km/h, chỉnh được): app lấy biển đang thấy trên camera, lưu kèm tốc độ rồi gửi
   biển về Arduino. LCD hiện `tốc độ | biển số`.
3. Tốc độ không vượt ngưỡng: LCD chỉ hiện tốc độ như hiện nay, app không lưu biển nào.
4. Chạy app không kèm `--serial` thì hành vi **giữ nguyên như v1.0.3**.

## Không làm

- Không sửa code STM32.
- Không đổi cách đo tốc độ của bạn. Nhịp 0,84 s chỉ được ghi vào mục rủi ro.
- Không tự dò cổng COM.
- Không làm giao diện chọn cổng COM.
- Không gửi dữ liệu lên mạng.

## Phản mục tiêu

- Xe **không** vi phạm mà vẫn bị lưu.
- App treo hoặc tắt khi rút cáp Arduino giữa chừng.
- Lưu nhầm biển của một xe khác không liên quan.

## Các phương án đã cân nhắc

| | Cách | Được | Mất |
|---|---|---|---|
| **A (đã chọn)** | Laptop ↔ Arduino qua cáp USB của Arduino | Không phải sửa STM32. Arduino đã in sẵn tốc độ ra USB. Chỉ thêm khoảng 20 dòng vào sketch | Laptop phải cắm cáp USB của Arduino |
| B | Laptop ↔ STM32 qua USB-TTL (USART2) | Đúng vai "STM32 là bộ não" | Phải thêm ngắt nhận USART2 và bộ đệm dòng trong `main.c`. Không biên dịch thử được ở máy này |

## Thiết kế

### Giao thức (ASCII, mỗi gói một dòng kết thúc bằng `\n`)

| Chiều | Gói | Ý nghĩa |
|---|---|---|
| Arduino → laptop | `RX: -650 cm/s` | Có sẵn, không đổi. App lấy số nguyên có dấu, đơn vị cm/s |
| Laptop → Arduino | `PLATE:51A-123.45` | Hiện ở hàng 2 của LCD trong 5 s. Nội dung tối đa 16 ký tự, không dấu |

- Dòng không khớp mẫu thì app bỏ qua, ví dụ `Arduino san sang…` hay `Mat ket noi`.
- Đổi đơn vị: km/h = cm/s × 0,036. 20 km/h ≈ 556 cm/s.
- **Quyết định của mình:** xét cả hai chiều, tức lấy trị tuyệt đối. Lý do: xe máy chỉ có biển sau, nên xe chạy ra xa
  camera vẫn chụp được biển.

### Phía laptop

- **`speedlink.py` (mới):**
  - `parse_speed(line) -> int | None`: lấy số cm/s từ dòng nhận được.
  - `SpeedLink(port, baud)`:
    - Mở cổng bằng `pyserial`. Có một luồng nền đọc từng dòng; dòng nào vượt ngưỡng thì ghi lại thành sự kiện vi phạm
      `(km/h, thời điểm)`.
    - `send_plate(text)` gửi gói `PLATE:` xuống Arduino.
    - Cổng bị rút giữa chừng: in một cảnh báo, ngừng đọc, camera vẫn chạy tiếp.
  - `ViolationMatcher` (logic thuần, nhận thời gian từ ngoài vào để test được):
    - Có sự kiện vi phạm thì mở một "phiên chờ" dài 5 s.
    - Trong phiên, khung nào có xe đã chốt được biển và vẫn đang thấy trên camera thì chọn **xe có khung biển to
      nhất**, tức xe gần nhất, cũng là xe tia laser đang chiếu vào. Chọn xong thì đóng phiên.
    - Hết 5 s mà chưa có biển nào: in "vi phạm X km/h nhưng không đọc được biển" và gửi `PLATE:Khong doc duoc`.
    - Đang trong phiên mà có vi phạm mới: chỉ cập nhật tốc độ lớn nhất, không mở phiên thứ hai.
- **`app.py`:**
  - Thêm tham số `--serial COM5`, `--baud 9600` và `--limit 20` (đơn vị km/h).
  - Chạy với `--serial`:
    - `run_stream` **không gọi `save_plate` khi vừa chốt biển** nữa mà để `ViolationMatcher` quyết định.
    - Chọn được biển thì lưu kèm tốc độ và gửi xuống LCD.
  - Dòng thông tin trên màn hình hiện thêm tốc độ mới nhất, ví dụ `Tốc độ: 23 km/h (ngưỡng 20)`.
  - Phím **`v`** giả một lần vi phạm (ngưỡng + 5 km/h) để thử khi chưa cắm phần cứng. Phím này chỉ có tác dụng khi
    chạy với `--serial`.
- **`storage.py`:**
  - CSV thêm cột `toc_do_kmh` ở cuối; chạy không có `--serial` thì cột này để trống.
  - `plates.csv` của bản cũ sẽ được đổi tên thành `plates_cu_<giờ>.csv` theo cơ chế đã có. Không mất dữ liệu.
- **`config.py`:** thêm `SPEED_LIMIT_KMH = 20`, `SERIAL_BAUD = 9600`, `VIOLATION_WAIT_SECONDS = 5`.
- **`requirements.txt`:** thêm `pyserial`. Đây là package mới, đã được người dùng đồng ý khi duyệt spec này.
- **`BienSo.spec`:** kiểm tra PyInstaller có đóng gói được `serial` không, thiếu thì thêm vào `hiddenimports`.
  Bản `.exe` chạy bằng `BienSo.exe --serial COM5`; hướng dẫn chỉ cách tạo shortcut.

### Phía Arduino

- File mới `hardware/arduino_lcd_bien_so/arduino_lcd_bien_so.ino` trong repo này: chép từ `sketch_nov27c.ino` rồi
  thêm phần nhận biển. Repo của bạn ní giữ nguyên; bạn ní tự chép sang.
- Phần thêm:
  - Đọc từng dòng từ `Serial` (USB). Dòng bắt đầu bằng `PLATE:` thì hiện ở hàng 2 và giữ 5 s (`plateUntil`).
  - Trong lúc đang giữ, gói tốc độ từ STM32 chỉ cập nhật hàng 1.
  - Hết 5 s thì quay về hiển thị như cũ.

### Hiển thị LCD

```
Không vi phạm            Vi phạm (giữ 5 s)
┌────────────────┐       ┌────────────────┐
│-320 cm/s       │       │-650 cm/s       │
│                │       │51A-123.45      │
└────────────────┘       └────────────────┘
```

## Kiểm chứng

- **Unit test (`tests/test_speedlink.py`):**
  - Phân tích dòng: có dấu, không có `RX:`, dòng rác.
  - Đổi đơn vị và so ngưỡng.
  - `ViolationMatcher`: có biển ngay, chờ rồi mới có biển, hết giờ, chọn khung to nhất, gộp hai vi phạm liền nhau.
- `SpeedLink` chạy với cổng ảo `loop://` của pyserial: gửi `PLATE:` và đọc lại được.
- Chạy không `--serial` trên `samples/`: kết quả giống v1.0.3.
- Toàn bộ 54 test cũ vẫn đạt.
- **CHƯA THỬ THẬT:** Arduino, LCD và STM32 thật. Máy này không có `arduino-cli` hay phần cứng nên sketch chưa biên
  dịch thử được; cần bạn ní nạp và chạy thử.

## Rủi ro và điều còn để ngỏ

- Nhịp đo 0,84 s: xe 20 km/h đi được khoảng 4,6 m giữa 2 lần đo, mà TFmini đo xa tối đa khoảng 12 m, nên chỉ được
  khoảng 2 lần đo mỗi xe. Đây là phía bạn ní.
- ~~Arduino chỉ in `RX:` khi giá trị đổi~~ → đã sửa sau review: sketch mới gửi `RX:` cho **mọi** gói hợp lệ, chỉ
  bỏ gói trùng ở phần vẽ LCD.
- Sau review: `ViolationMatcher` xét **mọi xe đang thấy**. Nếu xe to nhất chưa đọc xong biển thì chờ tiếp, không lấy
  xe nhỏ hơn đã đọc xong, để không phạt nhầm. Rút cáp thì màn hình hiện `MẤT KẾT NỐI ARDUINO`.
- Một xe có 2 lần đo vượt ngưỡng cách nhau 0,84 s mà phiên đầu đã đóng ngay: phiên thứ hai chọn lại đúng xe đó. Chống
  trùng 30 s nên không lưu thêm, nhưng LCD được gửi lại biển.
- Arduino đang dùng `SoftwareSerial` ở 115200 với STM32; tốc độ này dễ lỗi trên Uno. Đây là thiết lập sẵn có của
  bạn ní, không đổi.
- Cùng một biển vi phạm 2 lần trong 30 s: lần sau không lưu thêm (chống trùng sẵn có), nhưng vẫn gửi biển lên LCD.
- Mở cổng COM khi Arduino IDE hoặc Serial Monitor đang mở cổng đó sẽ lỗi "Access denied". App báo lỗi rõ rồi thoát.
