# Hướng dẫn chạy app nhận diện biển số, từng bước

Làm xong hướng dẫn này, ní sẽ cầm điện thoại hướng vào xe và laptop **khoanh khung quanh biển số, ghi chữ biển số lên màn hình và tự lưu vào file Excel**. Nối thêm bộ đo tốc độ STM32 + laser TFmini Plus thì app biết **xe nào chạy quá tốc độ** (Phần 6B), và có **trang web tra cứu vi phạm** theo biển số, xuất được thông báo vi phạm (Phần 6C).

> 💡 **Chỉ muốn dùng app, không cần sửa code?** Tải bản `.exe` ở trang [Releases](https://github.com/Whitedogggg/license-plate-detection/releases/latest), giải nén rồi đọc `DOC_TRUOC.txt` trong đó. Không cần Python, không cần làm theo file này.
>
> File này dành cho người **chạy từ mã nguồn**. Đường dẫn `C:\SourceCode\Yolo` là thư mục dự án trên máy gốc; máy khác thì thay bằng thư mục đã `git clone` về, và cài đặt theo *Bước 1* trong `README.md` trước.

- Thời gian: khoảng **20–30 phút** cho lần đầu.
- Cần có: laptop, điện thoại, **cáp USB-C**. Không cần mạng: model biển số `models\plate.pt` có sẵn trong dự án.
- Mỗi phần có mục **✅ Kiểm tra**: thấy đúng như mô tả thì mới sang phần tiếp theo.

| Phần | Việc | Làm mấy lần |
|---|---|---|
| 1 | Mở PowerShell đúng thư mục | Mỗi lần chạy app |
| 2 | Kiểm tra app đã cài đủ | 1 lần |
| 3 | *(Không bắt buộc)* Đặt API key Roboflow, chỉ khi muốn dùng model cloud | 1 lần |
| 4 | Thử bằng ảnh mẫu | 1 lần |
| 5 | Nối điện thoại làm webcam | 1 lần cài, mỗi lần dùng thì cắm cáp + bấm Start |
| 6 | Chạy app với camera điện thoại | Mỗi lần dùng |
| 6B | *(Không bắt buộc)* Bắn tốc độ: nối bộ đo STM32 + TFmini Plus | Mỗi lần dùng bộ đo |
| 6C | Trang web tra cứu vi phạm (có dữ liệu mẫu để thử, không cần camera) | Khi cần |
| 7 | Xem kết quả đã lưu | Khi cần |
| 8 | *(Không bắt buộc)* Huấn luyện lại model, ví dụ để thêm biển xanh, biển đỏ | Khi cần |

---

## Phần 1. Mở PowerShell đúng thư mục

PowerShell là cửa sổ để gõ lệnh. Mọi lệnh trong hướng dẫn này đều gõ ở đây.

1. Mở **File Explorer** (phím `Windows` + `E`).
2. Đi tới thư mục `C:\SourceCode\Yolo`.
3. Bấm chuột vào **thanh địa chỉ** ở trên cùng (chỗ đang hiện `C:\SourceCode\Yolo`), xóa hết chữ, gõ `powershell` rồi nhấn `Enter`.
4. Một cửa sổ nền xanh hoặc đen hiện ra.

**✅ Kiểm tra:** dòng cuối của cửa sổ có dạng:
```
PS C:\SourceCode\Yolo>
```
Nếu thấy thư mục khác, gõ lệnh sau rồi nhấn `Enter`:
```powershell
cd C:\SourceCode\Yolo
```

> 💡 **Cách gõ lệnh:** copy cả dòng lệnh trong khung xám, bấm chuột phải vào cửa sổ PowerShell để dán, rồi nhấn `Enter`. Chờ lệnh chạy xong (dòng `PS C:\SourceCode\Yolo>` hiện lại) rồi mới gõ lệnh tiếp.

---

## Phần 2. Kiểm tra app đã cài đủ

Trên máy gốc, thư viện đã cài sẵn. Máy khác thì cài theo *Bước 1* trong `README.md` trước. Chạy lệnh sau để chắc chắn mọi thứ chạy được:

```powershell
.venv\Scripts\python -m unittest discover -s tests
```

**✅ Kiểm tra:** sau vài giây, dòng cuối hiện:
```
OK
```

❌ Nếu hiện `FAILED` hoặc `không được nhận dạng` (*is not recognized*): kiểm tra lại Phần 1 xem đã đứng đúng thư mục `C:\SourceCode\Yolo` chưa. Vẫn lỗi thì chụp màn hình gửi người hỗ trợ.

---

## Phần 3. *(Không bắt buộc)* Đặt API key Roboflow

> **Bỏ qua phần này** nếu dùng model trên máy (mặc định, không cần mạng). Chỉ làm khi muốn thử model cloud của Roboflow bằng `--detector roboflow`.

Ở chế độ cloud, app gửi hình lên Roboflow để tìm biển số, nên cần key để đăng nhập.

**3.1. Lấy key**
1. Vào https://app.roboflow.com và đăng nhập.
2. Bấm vào tên workspace ở góc trái → **Settings** → **API Keys**.
3. Copy dòng **Private API Key**.

> 🔒 Key giống như mật khẩu: không gửi cho người khác, không dán vào file code. Nếu đã lỡ gửi đi đâu đó, bấm **Revoke / Regenerate** để đổi key mới.

**3.2. Lưu key vào máy.** Trong PowerShell gõ lệnh dưới, thay `DÁN_KEY_VÀO_ĐÂY` bằng key vừa copy, **giữ nguyên dấu ngoặc kép**:
```powershell
setx ROBOFLOW_API_KEY "DÁN_KEY_VÀO_ĐÂY"
```

**✅ Kiểm tra:** hiện dòng
```
SUCCESS: Specified value was saved.
```
(hoặc `THÀNH CÔNG: ...` nếu Windows tiếng Việt).

**3.3. Đóng PowerShell, mở lại** theo Phần 1. Bắt buộc phải làm, vì cửa sổ cũ chưa nhận key mới.

**3.4.** Trong cửa sổ PowerShell mới, gõ:
```powershell
echo $env:ROBOFLOW_API_KEY
```

**✅ Kiểm tra:** hiện ra đúng key của ní. Nếu hiện dòng trống: làm lại 3.2 và 3.3.

---

## Phần 4. Thử bằng ảnh mẫu

Thử bằng ảnh trước để chắc app chạy được, chưa cần đến điện thoại. Thư mục `samples` đã có sẵn 2 ảnh biển số, và `samples	est_camera` có thêm 14 ảnh đủ loại kèm đáp án `DAP_AN.md`.

**4.1.** Gõ:
```powershell
.venv\Scripts\python app.py --source samples
```
*(Dùng model cloud thì thêm `--detector roboflow`, cần làm Phần 3 trước.)*

**4.2.** Chờ khoảng 10–20 giây. Cửa sổ PowerShell hiện:
```
Đang nạp OCR...
bien_so_1.jpg: 29A-000.03
```
Một **cửa sổ ảnh** hiện ra: biển số được khoanh **khung xanh lá**, phía trên có chữ `29A-000.03`.

> Cửa sổ ảnh có thể bị nằm **phía sau** PowerShell. Không thấy thì nhìn thanh Taskbar và bấm vào biểu tượng Python.

**4.3.** Bấm chuột vào cửa sổ ảnh rồi nhấn **phím bất kỳ** (ví dụ phím cách) để sang ảnh thứ 2.
- Ảnh 2 là biển xe máy 2 dòng: app hiện `29X6-2566`.

**4.4.** Nhấn phím bất kỳ lần nữa, cửa sổ đóng lại. PowerShell hiện:
```
Kết quả lưu ở C:\SourceCode\Yolo\output\plates.csv
```

**✅ Kiểm tra:** gõ lệnh sau để mở file kết quả bằng Excel:
```powershell
start output\plates.csv
```
Excel mở ra, có các dòng `29A00003` và `29X62566`. **Xem xong thì đóng Excel** (xem Phần 7).

❌ Gặp lỗi thì xem **Phần 9. Gặp lỗi**.

---

## Phần 5. Nối điện thoại làm webcam qua cáp USB-C

Dùng app **DroidCam** để laptop coi điện thoại như một webcam.

### 5.1. Cài app trên điện thoại
- Vào **CH Play** (Android) hoặc **App Store** (iPhone), tìm **DroidCam**, cài app của nhà phát triển **Dev47Apps**.
- Mở app lên một lần, bấm **Cho phép** khi app xin quyền dùng camera và micro.

### 5.2. Cài DroidCam trên laptop
1. Vào https://www.dev47apps.com, chọn bản **Windows**.
2. Tải file cài về, chạy và bấm **Next → Install** cho tới khi xong. Nếu Windows hỏi cài driver thì bấm **Install / Cài đặt**.

### 5.3. Bật "Gỡ lỗi USB" (chỉ Android)
Bước này cho phép laptop nhận hình qua cáp.
1. Trên điện thoại vào **Cài đặt** → **Thông tin điện thoại** (có máy ghi là *Giới thiệu điện thoại*).
2. Tìm dòng **Số hiệu bản tạo** (*Build number*). Có máy (Samsung) phải vào thêm **Thông tin phần mềm** mới thấy.
3. **Bấm liên tục 7 lần** vào dòng đó, tới khi hiện *"Bạn đã là nhà phát triển"*. Nếu được hỏi thì nhập mã khóa màn hình.
4. Quay lại **Cài đặt**, tìm **Tùy chọn nhà phát triển** (thường nằm trong *Hệ thống* hoặc ở cuối danh sách).
5. Bật **Gỡ lỗi USB** (*USB debugging*) → bấm **OK**.

**iPhone:** bỏ qua bước này. Thay vào đó, trên laptop cài **Apple Devices** hoặc **iTunes** từ Microsoft Store.

### 5.4. Kết nối
1. Cắm cáp USB-C nối điện thoại với laptop.
2. Android có thể hiện hộp thoại **"Cho phép gỡ lỗi USB?"**: tích **Luôn cho phép từ máy tính này** → bấm **Cho phép**.
   iPhone: bấm **Tin cậy** (*Trust*) khi được hỏi.
3. Mở app **DroidCam** trên điện thoại và để nguyên màn hình đó.
4. Trên laptop, mở **DroidCam Client** (tìm trong menu Start).
5. Chọn biểu tượng **USB** (hình cổng cáp, không chọn WiFi), rồi bấm **Start**.

**✅ Kiểm tra:** cửa sổ DroidCam Client hiện hình từ camera điện thoại.

### 5.5. Chọn camera
Máy có thể có nhiều camera: camera laptop, điện thoại (DroidCam), webcam rời cắm USB. **Số thứ tự của chúng đổi giữa các lần cắm** (đo ngày 26/11/2026: có lúc `0` là camera laptop, có lúc `0` lại là DroidCam), nên app hiện **tên** từng camera để chọn. Gõ:
```powershell
.venv\Scripts\python app.py
```

**✅ Kiểm tra:** app hiện danh sách, ví dụ:
```
Tìm thấy camera:
   0: DroidCam Video  (điện thoại)
   1: Integrated Camera  (camera laptop)
   2: USB2.0 HD UVC WebCam  (camera rời (USB))
Gõ số camera rồi Enter (chỉ Enter = 2):
```
- Gõ số camera muốn dùng rồi Enter. Chỉ nhấn Enter: app tự ưu tiên **camera rời → điện thoại → camera laptop**.
- Không thấy dòng `DroidCam Video`: DroidCam chưa chạy, kiểm tra lại 5.4.

### 5.6. Dùng webcam rời (cắm USB)
1. Cắm webcam vào cổng USB, đợi vài giây cho Windows nhận. Không cần cài driver.
2. Chạy app như 5.5, chọn dòng có **(camera rời (USB))**.
3. Gắn webcam cố định, hướng thẳng vào chỗ xe dừng. Webcam tự lấy nét.
4. Khoảng cách dùng tốt, ước tính cho webcam 720p có góc nhìn khoảng 60°: ô tô biển dài **~3–4,5 m**, biển vuông **~2–3 m**, xe máy **~1–1,6 m**.

App xin hình dạng MJPG 1280x720, để webcam USB 2.0 chạy được 30 hình/giây. Nếu số `FPS` ở góc trên vẫn thấp (dưới 15), báo người hỗ trợ.

---

## Phần 6. Chạy app với camera điện thoại

**6.1.** Gõ `.venv\Scripts\python app.py` rồi chọn camera như 5.5. Muốn chạy thẳng một camera, không hỏi, thì dùng **một phần tên** của nó (không phụ thuộc số thứ tự):
```powershell
.venv\Scripts\python app.py --source droid        # điện thoại (DroidCam)
.venv\Scripts\python app.py --source integrated   # camera laptop
.venv\Scripts\python app.py --source usb          # webcam rời
```
Dòng dưới cùng của cửa sổ app ghi tên camera đang dùng.

**6.2.** Chờ khoảng 10–20 giây. Cửa sổ app hiện ra gồm:
- **Thanh trên cùng:** chấm xanh (app đang chạy), model đang dùng, `FPS` (số hình mỗi giây), số biển **Đã lưu**.
- **Giữa:** hình từ camera điện thoại, biển số được khoanh khung.
- **Cột bên phải "Biển số vừa đọc":** 5 biển mới lưu gần nhất, mỗi biển có ảnh cắt, chữ biển số, giờ đọc và độ tin cậy (%).
- **Dòng dưới cùng:** gợi ý phím tắt.

**6.3.** Hướng điện thoại vào biển số xe:
- Cách xe khoảng **1–3 mét**, biển số nằm **thẳng**, **đủ sáng**.
- **Giữ yên 2–3 giây.**

**6.4.** Ý nghĩa của khung trên màn hình:

| Thấy gì | Nghĩa là |
|---|---|
| Khung **vàng**, nhãn `Đang đọc...` | App đã thấy biển số, đang đọc chữ |
| Khung **xanh lá**, nhãn biển số (ví dụ `51F-123.45`) | Đã đọc xong và **đã lưu**; biển cũng hiện ở cột bên phải |
| Không có khung | Chưa thấy biển số: lại gần hơn, giữ thẳng, đủ sáng |

App chỉ chốt khi đọc ra **cùng một kết quả 3 lần**, để tránh lưu nhầm. Mỗi lần lưu, PowerShell in ra một dòng, ví dụ:
```
14:05:31  51F-123.45  (đã lưu)
```

**6.5. Các phím** (bấm chuột vào cửa sổ camera trước khi nhấn phím):

| Phím | Tác dụng |
|---|---|
| `q` hoặc `Esc` | Thoát app |
| `s` | Chụp lưu khung hình đang thấy |

> ⏱ Với model trên máy (mặc định), hình chạy khoảng **20 hình/giây** (số `FPS` ở góc) và app nhận diện khoảng 7 lần mỗi giây. Dùng model cloud (`--detector roboflow`) thì khung biển số cập nhật chậm hơn, khoảng 1–3 lần mỗi giây tuỳ mạng, và **tốn credit Roboflow**.

---

## Phần 6B. *(Không bắt buộc)* Bắn tốc độ với bộ đo STM32 + TFmini Plus

Phần này dùng khi nối app với thiết bị đo tốc độ (STM32 + laser TFmini Plus + LCD 16x2) theo repo
[LiDAR-TFmini-Plus](https://github.com/leduycuong12345/LiDAR-TFmini-Plus). Firmware hiện tại cho STM32 tự lái LCD
qua I2C2 và nói chuyện thẳng với laptop qua USB-TTL ở cổng USART2.

**Khi nối, app hoạt động như sau:**
- App lưu **mọi xe** đọc được biển, kèm tốc độ, vào CSDL `output\bienso.db` và file Excel `output\plates.xlsx` (baud `115200` trên cả UART1 TFmini và UART2 USB-TTL).
- Xe chạy **quá ngưỡng** (mặc định 20 km/h):
  - App lấy biển của xe gần camera nhất, lưu lại với kết quả **VI PHẠM**.
  - App gửi xuống STM32 chuỗi 32 ký tự để in gọn 2 dòng lên LCD 1602: hàng 1 `51A-123.45 XVP`, hàng 2 `v:26.4 km/h`.
- Xe **không** vượt ngưỡng:
  - Khi xe ra khỏi hình, app lưu lại với kết quả **Không vi phạm**, kèm tốc độ lớn nhất đo được lúc xe còn trên
    hình.
  - Sau khi lưu xong, app gửi trả về STM32 lên LCD 1602: hàng 1 `51A-123.45 KVP`, hàng 2 `v:12.0 km/h` (hoặc `v:-- km/h` nếu chưa đo được).
- Khung **"BIỂN SỐ MỚI NHẤT"** bên phải màn hình hiện biển số và tốc độ:
  - Xe vi phạm: **viền đỏ**, nhãn `VI PHẠM`.
  - Xe không vi phạm: **viền xanh**, nhãn `ĐÚNG TỐC ĐỘ`.

**Nối dây:**

```
TFmini ──► STM32 PA10 (USART1_RX)
STM32 PA2/PA3 (USART2) ──► USB-TTL ──► laptop   (app đọc tốc độ và gửi biển số qua dây này)
STM32 PB10/PB11 (I2C2) ──► LCD 16x2 I2C
```

**Bước 1. Xem USB-TTL ở cổng COM nào:** mở **Device Manager > Ports (COM & LPT)** (ví dụ `COM5`). Hoặc cứ chạy app
với một cổng bất kỳ: nếu sai, app tự in ra danh sách cổng đang có. **Đóng PuTTY hay Serial Monitor** đang mở cổng
đó, vì một cổng COM chỉ một chương trình mở được.

**Bước 2. Chạy app**

```powershell
.venv\Scripts\python app.py --serial COM5 --limit 20
```

Bản `.exe`: bấm đúp **`BAN_TOC_DO.bat`** cạnh `BienSo.exe` (chuột phải > Edit để sửa `COM5` và ngưỡng trước), hoặc mở PowerShell trong thư mục đó rồi chạy `.\BienSo.exe --serial COM5 --limit 20`. Muốn bấm đúp
cho tiện thì tạo shortcut cho `BienSo.exe`: chuột phải vào shortcut > **Properties**, ô **Target** thêm
` --serial COM5 --limit 20` vào sau `BienSo.exe`.

| Tham số | Ý nghĩa |
|---|---|
| `--serial COM5` | Cổng COM của USB-TTL nối STM32. Bỏ tham số này thì app chạy như bình thường: lưu mọi biển, không có tốc độ |
| `--limit 20` | Ngưỡng tốc độ, đơn vị km/h. Thử ở bàn khó đạt 20 km/h (khoảng 556 cm/s), nên lúc demo có thể hạ xuống, ví dụ `--limit 2` |
| `--baud 115200` | Phải trùng baud của USART2 bên STM32. Mặc định 115200, thường không cần đổi |

**Khi đang chạy:**
- Góc phải thanh dưới có ô tốc độ:
  - `-- km/h`: chưa có số đo.
  - Chữ xanh, ví dụ `12 km/h`: dưới ngưỡng.
  - Chữ đỏ, ví dụ `VƯỢT 26 km/h`: quá ngưỡng.
- PowerShell in một dòng cho mỗi xe, ví dụ `51A-123.45  VI PHẠM 26 km/h  (đã lưu)` hoặc
  `30A-999.99  không vi phạm 12 km/h  (đã lưu)`.
- Có vi phạm mà trong 5 giây không đọc được biển của **xe gần nhất**: LCD hiện `Khong doc duoc`. App không lấy biển
  của xe khác ở xa hơn, để tránh phạt nhầm.
- **Phím `v`**: giả một lần vi phạm (ngưỡng + 5 km/h), để thử phần lưu và gửi biển khi chưa có xe chạy thật.
- Tốc độ tính theo cả hai chiều, xe lại gần (`-`) lẫn ra xa (`+`), vì xe máy chỉ có biển sau.
- Ô tốc độ hiện `-- km/h` mãi: app chưa nhận được dòng tốc độ nào. Kiểm tra lại cổng COM, dây TX/RX/GND, và `--baud`.
- Rút cáp giữa chừng: thanh dưới hiện `MẤT KẾT NỐI STM32`, camera vẫn chạy nhưng không đo tốc độ nữa. Thoát rồi
  chạy lại để nối lại.

---

## Phần 6C. Trang web tra cứu vi phạm

Gõ biển số là ra mọi lần xe đó đi qua điểm đo: ngày giờ, tốc độ, ngưỡng, **ảnh chụp lúc đó**. Lượt nào vi phạm thì
có nút **Xem văn bản**, mở ra thông báo vi phạm khổ A4 có ảnh, bấm **In / Lưu PDF** để in hoặc lưu file PDF.

```powershell
.venv\Scripts\python app.py --web
```

Bản `.exe`: bấm đúp **`TRA_CUU_VI_PHAM.bat`** (dữ liệu thật) hoặc **`TRA_CUU_THU_DU_LIEU_MAU.bat`** (11 biển mẫu), hoặc chạy `.\BienSo.exe --web`. Trình duyệt tự mở `http://localhost:8000`; nếu không thấy mở thì tự gõ địa chỉ
này. Muốn tắt trang thì nhấn `Ctrl+C` trong cửa sổ PowerShell.

> ⚠️ **Giữ cửa sổ PowerShell (hoặc cửa sổ đen của file `.bat`) mở suốt lúc dùng web.** Cửa sổ đó chính là "máy chủ" của
> trang: đóng nó là trang tắt, trình duyệt báo **This site can't be reached / ERR_CONNECTION_REFUSED**. Mở lại bằng lệnh
> trên (hoặc bấm đúp lại file `.bat`) rồi tải lại trang.

**Các phần trên trang:**

| Phần | Dùng để |
|---|---|
| Ô tìm kiếm (dải xanh trên cùng) | Gõ biển số; đang gõ là có danh sách gợi ý. Phím `/` đưa con trỏ vào ô |
| Biển gần đây | Các biển vừa đi qua; bấm là tra luôn |
| 4 thẻ số liệu (trang chủ) | Tổng lượt xe, số vi phạm, vi phạm hôm nay, tốc độ cao nhất |
| Kết quả tra cứu | Biển số (vẽ như biển thật), số lượt đi qua, số lần vi phạm, tốc độ cao nhất |
| Tab **Tất cả / Vi phạm / Không vi phạm** | Lọc bảng lịch sử |
| Bảng lịch sử | Mỗi dòng một lượt: ảnh toàn cảnh + ảnh biển (bấm để xem to), giờ, tốc độ, ngưỡng, kết quả. Dòng vi phạm tô đỏ |
| Nút **Tải Excel** (góc trên phải) | Tải bảng mọi lượt xe, định dạng sẵn (dòng vi phạm tô đỏ) |
| Nhãn **DỮ LIỆU MẪU** | Đang xem dữ liệu mẫu (`--demo`), không phải dữ liệu thật |

- Trang web và app camera chạy **cùng lúc** được: mở 2 cửa sổ PowerShell, một cái chạy `--serial`, một cái chạy
  `--web`. Bấm **Tra cứu** lại là thấy lượt mới.
- Gõ biển có hay không có dấu đều được: `51F12345`, `51f-123.45`, hoặc một phần như `51F`.
- Để trống rồi bấm **Tra cứu** thì trang hiện 20 vi phạm gần nhất.
- Đang gõ là có **gợi ý biển số**; hàng **Biển gần đây** bấm vào là tra luôn; phím `/` đưa con trỏ vào ô tìm.
- Trang chủ có 4 thẻ số liệu (tổng lượt xe, số vi phạm, vi phạm hôm nay, tốc độ cao nhất); kết quả tra cứu có tab lọc
  **Tất cả / Vi phạm / Không vi phạm**.
- Biển không có trong dữ liệu: trang **giữ nguyên**, chỉ hiện dòng báo vàng "Không tìm thấy biển số ..." dưới ô tìm, kèm
  các biển gần giống (cùng 3 ký tự đầu) để bấm vào.
- **Xuất văn bản vi phạm** (mỗi văn bản một trang A4, mở ở tab mới rồi bấm **In / Lưu PDF**):

  | Muốn xuất | Bấm |
  |---|---|
  | Một lượt | **Xem văn bản** ở cuối dòng |
  | Các lượt tự chọn | Tích ô đầu dòng (hoặc **Chọn tất cả vi phạm**), rồi **Xuất văn bản đã chọn (n)** |
  | Tất cả vi phạm đang xem | **Xuất tất cả vi phạm** |
  | Mọi vi phạm của một xe | Nút biển số màu đỏ ở dòng **Xuất từng xe** |

**Thử với dữ liệu mẫu** (không cần camera hay STM32):

```powershell
.venv\Scripts\python app.py --web --demo
```

Bản `.exe`: bấm đúp **`TRA_CUU_THU_DU_LIEU_MAU.bat`**. Lần đầu app tạo 11 biển số mẫu (ảnh thật trong
`samples\test_camera`, tốc độ giả lập, ngưỡng 20 km/h) vào thư mục riêng `output_demo\`, **không lẫn** với
`output\` thật. Muốn tạo lại từ đầu thì xoá thư mục `output_demo`.

| Gõ thử | Kết quả |
|---|---|
| `51A-572.76`, `30E-502.07` | 2–3 lượt, có 2 lần vi phạm mỗi xe |
| `50LD-057.01`, `65P2-3212`, `30N-9357` | Có 1 lần vi phạm |
| `29A-871.80`, `51G-656.55`, `30G-199.09`, `65A-004.50`, `57M-1995` | Chỉ có lượt không vi phạm |
| `30E` hoặc `51` | Gõ một phần: ra nhiều xe |
| `99Z-999.99` | Không có: trang giữ nguyên, hiện "Không tìm thấy" |
- Nút **Tải Excel** ở góc trên tải file Excel mới nhất.
- Trang chỉ mở được trên chính máy này (`localhost`), máy khác trong mạng không vào được.
- Văn bản vi phạm ghi rõ **"Văn bản mô phỏng phục vụ đồ án"** và không ghi mức tiền phạt. Địa điểm in trên văn bản
  sửa ở `LOCATION` trong `config.py`.

---

## Phần 7. Xem kết quả đã lưu

Mọi kết quả nằm trong thư mục `C:\SourceCode\Yolo\output`:

| Ở đâu | Có gì | Mở bằng lệnh |
|---|---|---|
| `output\plates.xlsx` | **Bảng Excel dễ đọc**: tiêu đề cố định, có bộ lọc, dòng vi phạm tô đỏ, cột tốc độ, ngưỡng, kết quả, link mở ảnh | `start output\plates.xlsx` |
| `output\bienso.db` | CSDL SQLite, nguồn dữ liệu của trang web tra cứu (Phần 6C) | mở bằng trang web |
| `output\plates.csv` | Danh sách biển số dạng chữ thô, giữ cho tương thích bản cũ | `start output\plates.csv` |
| `output\crops\` | Ảnh cắt riêng từng biển số | `start output\crops` |
| `output\frames\` | Ảnh toàn cảnh lúc đọc được | `start output\frames` |

- Cùng một biển số trong **30 giây** chỉ lưu 1 lần, nên giữ camera lâu cũng không bị lưu trùng. Lượt vi phạm và lượt
  không vi phạm tính riêng: xe vừa đi qua bình thường mà vi phạm ngay sau đó vẫn được lưu.
- `plates.xlsx` được tạo lại sau mỗi lần lưu. Khi Excel đang mở file này, PowerShell báo
  `⚠ Không cập nhật được ... plates.xlsx` một lần; dữ liệu vẫn nằm trong CSDL và CSV, đóng Excel là lần lưu sau tự
  cập nhật.
- Khi Excel đang mở `plates.csv`, PowerShell hiện `⚠ Không ghi được ... plates.csv`: biển đó **vẫn được lưu** vào
  `bienso.db` và `plates.xlsx`, chỉ thiếu một dòng trong file CSV. Nên xem bằng `plates.xlsx` thay cho `plates.csv`.
- Muốn xóa hết kết quả cũ thì xóa thư mục `output`. App tự tạo lại ở lần chạy sau.

---

## Phần 8. *(Không bắt buộc)* Huấn luyện lại model chạy trên máy

> Dự án **đã có sẵn** `models\plate.pt` (mAP50 = 0.974), nên phần này không bắt buộc. Chỉ làm khi muốn model giỏi hơn, ví dụ huấn luyện thêm ảnh biển xanh hoặc biển đỏ (dữ liệu hiện chỉ có 0,2% biển màu).

Mất khoảng 1 giờ, chủ yếu là chờ máy chạy.

Việc huấn luyện chạy trên **Google Colab**, máy chủ có card đồ họa miễn phí của Google, vì laptop này không có card đồ họa rời nên tự chạy sẽ mất cả chục giờ.

### 8.1. Mở Colab
1. Vào https://colab.research.google.com và đăng nhập Gmail.
2. Bấm **New notebook** (*Sổ tay mới*).
3. Trên menu chọn **Runtime** → **Change runtime type**, chọn **T4 GPU** → bấm **Save**.

### 8.2. Cất API key vào Colab
1. Ở cột bên trái, bấm biểu tượng **🔑 chìa khóa** (*Secrets*).
2. Bấm **Add new secret**.
3. Ô **Name** gõ `ROBOFLOW_API_KEY`, ô **Value** dán key Roboflow.
4. Gạt nút **Notebook access** sang bật.

### 8.3. Chạy 4 ô lệnh
Mỗi khung dưới đây là **một ô**:
- Ô đầu tiên đã có sẵn: dán code vào rồi bấm nút **▶** bên trái ô để chạy.
- Muốn có ô mới: bấm **+ Code** ở trên.
- Chờ ô trước chạy xong (dấu ✓ xanh) rồi mới chạy ô sau.

**Ô 1. Cài thư viện** (~1 phút):
```python
!pip install -q ultralytics roboflow
```

**Ô 2. Tải bộ ảnh biển số** (~1–2 phút):
```python
from google.colab import userdata
from roboflow import Roboflow
rf = Roboflow(api_key=userdata.get("ROBOFLOW_API_KEY"))
dataset = rf.workspace("vietnam-license").project("vietnam-license-plate-hjswj").version(2).download("yolov8")
```
Nếu hiện hộp thoại hỏi quyền đọc secret thì bấm **Grant access**.

**Ô 3. Huấn luyện** (~30–60 phút, **không đóng tab**, không để máy ngủ):
```python
from ultralytics import YOLO
model = YOLO("yolo26n.pt")
model.train(data=f"{dataset.location}/data.yaml", epochs=60, imgsz=640, batch=32, patience=15)
print("mAP50 =", model.val().box.map50)
```
**✅ Kiểm tra:** dòng cuối có dạng `mAP50 = 0.93...`. Từ **0.90** trở lên là tốt.

**Ô 4. Tải model về laptop:**
```python
from google.colab import files
files.download("runs/detect/train/weights/best.pt")
```
Trình duyệt sẽ tải về file `best.pt`.

### 8.4. Đặt model vào dự án
1. Vào thư mục `C:\SourceCode\Yolo`, tạo thư mục mới tên **`models`** (nếu chưa có).
2. Chép file `best.pt` vừa tải vào thư mục `models`, rồi **đổi tên thành `plate.pt`**.

**✅ Kiểm tra:** có file `C:\SourceCode\Yolo\models\plate.pt`.

### 8.5. Chạy bằng model vừa huấn luyện
File mới đã thay `models\plate.pt`, nên chạy lệnh như Phần 4 và Phần 6:
```powershell
.venv\Scripts\python app.py --source samples
.venv\Scripts\python app.py --source 1
```

### 8.6. *(Không bắt buộc)* Huấn luyện lại model đọc chữ (`chars.pt`)

Dự án **đã có sẵn** `models\chars.pt`: model YOLO26 nhận diện **từng ký tự** trên biển (đo ngày 26/11/2026: đọc đúng 12/13 ảnh mẫu, mỗi biển ~15–21 ms). Chỉ làm phần này khi muốn model học thêm, ví dụ **chữ R** (biển rơ-moóc) mà bộ ảnh hiện tại không có.

Làm trên Colab giống 8.1–8.3 (nhớ chọn **T4 GPU** và đã có secret `ROBOFLOW_API_KEY`). Mất khoảng **10–15 phút**. Mỗi khung dưới đây là **một ô**:

**Ô 1:**
```python
!pip install -q ultralytics roboflow
```

**Ô 2. Tải bộ ảnh ký tự** (~9.000 ảnh cận biển số VN):
```python
from google.colab import userdata
from roboflow import Roboflow
rf = Roboflow(api_key=userdata.get("ROBOFLOW_API_KEY"))
ds = rf.workspace("fat-y39us").project("character-license-plate").version(1).download("yolov8")
```

**Ô 3. Huấn luyện:**
```python
from ultralytics import YOLO
model = YOLO("yolo26n.pt")
model.train(data=f"{ds.location}/data.yaml", epochs=60, imgsz=320, batch=64, patience=15)
print("mAP50 =", model.val().box.map50)
```

**Ô 4. Tải model về:**
```python
from google.colab import files
files.download("runs/detect/train/weights/best.pt")
```

Đổi tên file `best.pt` thành **`chars.pt`**, chép vào `C:\SourceCode\Yolo\models\`. Chạy app như bình thường là đã dùng model mới. Build lại `.exe` thì model này được đóng gói kèm. Nên giữ lại bản cũ để so sánh: đo lại bằng 14 ảnh trong `samples\test_camera` (đáp án ở `DAP_AN.md`).

> Bộ ảnh này **không có chữ R** (biển rơ-moóc). Biển có chữ R sẽ không đọc đúng khi dùng model ký tự.

---

## Phần 9. Gặp lỗi

| Thông báo / hiện tượng | Cách xử lý |
|---|---|
| `Không mở được camera 1...` | DroidCam Client đã bấm **Start** chưa? Đóng các app khác đang dùng camera (Zoom, Teams, app Camera). Thử số khác: `--source 0` hoặc `--source 2`. Làm lại 5.5 |
| Lệnh tìm camera (5.5) chỉ ra `[0]`, có cảnh báo `raised unknown C++ exception` | Lệnh cũ dùng `CAP_DSHOW` không mở được DroidCam bản mới. Dùng đúng lệnh ở 5.5 (có `CAP_MSMF`) |
| Cửa sổ camera **toàn màu xanh lá** hoặc **đen** | DroidCam chưa truyền hình: mở app DroidCam trên điện thoại (màn hình sáng, không khóa máy), trên DroidCam Client chọn **USB** → **Start**, thấy hình trong DroidCam Client rồi mới chạy app |
| `Chưa đặt biến môi trường ROBOFLOW_API_KEY` | Chỉ gặp khi chạy `--detector roboflow`. Làm lại Phần 3, nhớ **mở PowerShell mới** sau `setx`; hoặc bỏ `--detector roboflow` để dùng model trên máy |
| Lỗi có chữ `401`, `403` hoặc `Unauthorized` | Key sai hoặc đã bị đổi. Lấy key mới (3.1) rồi làm lại 3.2–3.3 |
| Lỗi có chữ `ConnectionError` hoặc `timed out` | Mất mạng khi dùng cloud. Kiểm tra Wi‑Fi, hoặc bỏ `--detector roboflow` để chạy không cần mạng |
| `Chưa có model biển số ...plate.pt` | Thiếu file `models\plate.pt`: tải lại dự án từ GitHub, hoặc làm Phần 8 |
| `The function is not implemented. Rebuild the library with Windows...` | Thư viện hiển thị bị cài nhầm bản (thường do cài thêm gói `roboflow`). Chạy 2 lệnh: `.venv\Scripts\pip uninstall -y opencv-python-headless opencv-python` rồi `.venv\Scripts\pip install --no-deps opencv-python==4.12.0.88` |
| `is not recognized` / `không được nhận dạng` | Đang đứng sai thư mục, làm lại Phần 1 |
| `⚠ Không ghi được ... plates.csv (đang mở bằng Excel?)` | Đóng Excel. Biển đó vẫn đã lưu vào `bienso.db` và `plates.xlsx`; chỉ file CSV thiếu một dòng |
| Khung vàng mãi, không ra chữ | Lại gần hơn, giữ thẳng, đủ sáng, tránh lóa đèn. Biển bẩn hoặc mờ sẽ khó đọc |
| Ra chữ nhưng sai 1–2 ký tự | Phần đọc chữ chưa thật chuẩn với kiểu chữ biển số VN. Giữ camera lâu hơn và thẳng hơn |
| Cửa sổ camera không hiện | Có thể đang nằm sau PowerShell, bấm biểu tượng Python trên Taskbar |
| Đóng PowerShell là app tắt | Bình thường. Mỗi lần dùng làm lại: Phần 1 → cắm cáp, Start DroidCam (5.4) → Phần 6 |
| Trình duyệt báo **This site can't be reached** / `ERR_CONNECTION_REFUSED` ở `localhost:8000` | Trang tra cứu chưa chạy hoặc cửa sổ của nó đã bị đóng. Chạy lại `.venv\Scripts\python app.py --web` (hoặc bấm đúp `TRA_CUU_VI_PHAM.bat`), **để nguyên cửa sổ đó**, rồi tải lại trang |
| `Không mở được cổng 8000` khi mở trang tra cứu | Trang đã đang chạy ở một cửa sổ khác: vào thẳng `http://localhost:8000`. Muốn đổi cổng thì sửa `WEB_PORT` trong `config.py` |
| Trang web báo **Cơ sở dữ liệu đang bận** | App camera đang ghi dữ liệu; tải lại trang sau vài giây |
| Trang web không có gì / "Chưa có vi phạm nào" | Chưa có xe vi phạm nào được ghi. Thử với dữ liệu mẫu: `.venv\Scripts\python app.py --web --demo` |
| `Không mở được cổng COM5` (bắn tốc độ) | Sai cổng (app in ra danh sách cổng đang có) hoặc PuTTY/Serial Monitor đang mở cổng đó. Xem Phần 6B |
| Thanh dưới hiện `MẤT KẾT NỐI STM32` | Dây USB-TTL lỏng hoặc bị rút. Thoát app, cắm lại, chạy lại |
| Thanh dưới hiện `-- km/h` mãi | App chưa nhận được số đo: kiểm tra cổng COM, dây TX/RX/GND, và `--baud` (mặc định 115200) |
| `⚠ Không cập nhật được ... plates.xlsx` | Đang mở `plates.xlsx` bằng Excel. Dữ liệu vẫn được lưu; đóng Excel là lần lưu sau file tự cập nhật |

Vẫn không được thì **chụp màn hình cả cửa sổ PowerShell** gửi người hỗ trợ.

---

## Tóm tắt: những lần sau chỉ cần làm

1. Cắm cáp điện thoại → mở app DroidCam trên điện thoại → mở **DroidCam Client** trên laptop → chọn **USB** → **Start**.
2. Mở thư mục `C:\SourceCode\Yolo` → gõ `powershell` vào thanh địa chỉ → `Enter`.
3. Gõ:
   ```powershell
   .venv\Scripts\python app.py --source 1
   ```
   (hoặc chỉ `.venv\Scripts\python app.py` để app hỏi chọn camera).
4. Hướng vào biển số, giữ yên 2–3 giây. Nhấn `q` để thoát. Kết quả xem bằng lệnh `start output\plates.xlsx`.
5. *(Bắn tốc độ)* Cắm USB-TTL của bộ đo STM32, thay bước 3 bằng:
   ```powershell
   .venv\Scripts\python app.py --serial COM5 --limit 20
   ```
6. *(Tra cứu vi phạm)* Mở thêm một cửa sổ PowerShell (Phần 1) và chạy `.venv\Scripts\python app.py --web`, trình duyệt tự
   mở `http://localhost:8000`. Để nguyên cửa sổ đó trong lúc dùng web. Muốn thử với dữ liệu mẫu thì thêm `--demo`.
