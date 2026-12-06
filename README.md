# Nhận diện biển số xe Việt Nam (YOLO26)

Cầm điện thoại hướng vào xe. Laptop hiện hình từ camera, **khoanh khung quanh biển số**, ghi chữ biển số lên khung và **lưu vào máy** (file Excel + ảnh + CSDL SQLite).

Nối thêm bộ đo tốc độ **STM32 + laser TFmini Plus** thì app biết xe nào **chạy quá tốc độ** (viền đỏ, gửi biển số lên LCD), và có **trang web tra cứu vi phạm** theo biển số: xem ngày giờ, tốc độ, ảnh chụp, xuất thông báo vi phạm (in / lưu PDF).

## Dùng ngay, không cần cài Python

1. Vào trang **[Releases](https://github.com/Whitedogggg/license-plate-detection/releases/latest)** và tải file `BienSo-...-windows.zip` ở mục **Assets** (~280 MB).
2. **Giải nén** (chuột phải → *Extract All*). Không chạy thẳng trong file zip.
3. Mở **`DOC_TRUOC.txt`** trong thư mục vừa giải nén, làm theo các bước, rồi bấm đúp vào **`BienSo.exe`**.
   - Bắn tốc độ: bấm đúp **`BAN_TOC_DO.bat`** (sửa cổng COM trong file trước).
   - Tra cứu vi phạm: bấm đúp **`TRA_CUU_VI_PHAM.bat`**; thử ngay với 11 biển mẫu: **`TRA_CUU_THU_DU_LIEU_MAU.bat`**.
     Để nguyên cửa sổ đen trong lúc dùng web (đóng nó là trang tắt).

| Cần | Ghi chú |
|---|---|
| Windows 10/11 64-bit, trống ~2 GB | Không cần Python, không cần mạng |
| Camera laptop **hoặc** webcam rời cắm USB | Dùng được ngay; mở app là chọn camera theo tên |
| *hoặc* điện thoại + cáp USB-C | Cài thêm [DroidCam](https://www.dev47apps.com) trên điện thoại và máy tính |

Bản `.exe` là **một file duy nhất**, đã mang sẵn model biển số, model đọc chữ và thư viện Visual C++ cần thiết. Mỗi lần mở, app tự giải nén thư viện ra thư mục tạm nên mất khoảng 10–60 giây (tuỳ máy) mới hiện cửa sổ. Lần đầu mở, Windows SmartScreen có thể cảnh báo: bấm **More info → Run anyway**.

---

## Chạy từ mã nguồn

> 📘 Hướng dẫn chi tiết từng bước, kèm cách kiểm tra và xử lý lỗi: **[HUONG_DAN.md](HUONG_DAN.md)**. Phần dưới đây là bản tóm tắt.

Có 2 cách để app biết đâu là biển số:

| | Cách B: Model trên máy (mặc định) | Cách A: Model trên cloud (Roboflow) |
|---|---|---|
| Chuẩn bị | Không cần gì: `models/plate.pt` (tìm biển) và `models/chars.pt` (đọc chữ) có sẵn trong repo | Cần API key Roboflow |
| Cần mạng | Không | Có |
| Độ mượt | ~20 hình/giây, nhận diện ~7 lần/giây | ~20 hình/giây, nhận diện 1–3 lần/giây |
| Chi phí | Miễn phí | Tốn credit Roboflow mỗi lần nhận diện |

👉 Dùng **Cách B** (mặc định). Cách A chỉ cần khi muốn thử model cloud của Roboflow.

---

## Bước 1. Cài đặt

Cần Windows và [Python 3.12](https://www.python.org/downloads/), cùng [Git](https://git-scm.com/download/win) để tải code. Mở PowerShell:

```powershell
git clone https://github.com/Whitedogggg/license-plate-detection.git
cd license-plate-detection
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
```

> ⚠️ Không cài gói `roboflow` trên máy này. Nó lại kéo OpenCV bản headless về. Gói này chỉ cần trên Colab.

---

## Bước 2. Nối điện thoại làm webcam (qua cáp USB-C)

1. Cài app **DroidCam** trên điện thoại (CH Play / App Store).
2. Cài **DroidCam Client** trên laptop: https://www.dev47apps.com
3. Bật **Gỡ lỗi USB** trên điện thoại:
   - **Android:** Cài đặt → Thông tin điện thoại → bấm 7 lần vào **Số hiệu bản tạo**. Quay ra, vào **Tùy chọn nhà phát triển** → bật **Gỡ lỗi USB**.
   - **iPhone:** không cần bước này, nhưng laptop phải cài **iTunes** hoặc **Apple Devices**.
4. Cắm cáp, mở DroidCam trên điện thoại. Trên laptop, mở DroidCam Client, chọn biểu tượng **USB** rồi bấm **Start**. Laptop hiện hình từ điện thoại là được.
5. Chạy `.venv\Scripts\python app.py`: app hiện **tên** từng camera (điện thoại, camera laptop, webcam rời) để chọn. Số thứ tự đổi giữa các lần cắm, nên dùng tên: `--source droid`, `--source integrated`, `--source usb`.

---

## Bước 3A. Dùng model trên cloud (Roboflow)

Đặt API key (chỉ làm **1 lần**):

```powershell
setx ROBOFLOW_API_KEY "<key Roboflow của bạn>"
```

Sau đó **đóng PowerShell và mở cửa sổ mới** để key có hiệu lực.

> 🔒 Không ghi key vào file nào trong dự án. Lấy key ở Roboflow → Settings → API Keys.

Xong, sang **Bước 4** và chạy với `--detector roboflow`. Cách này chỉ có khi chạy từ mã nguồn, bản `.exe` không có.

---

## Bước 3B. *(Không bắt buộc)* Huấn luyện lại model chạy trên máy (Google Colab)

> Repo đã có sẵn `models/plate.pt` (mAP50 = 0.974), nên **bỏ qua được bước này**. Chỉ làm khi muốn huấn luyện lại, ví dụ để thêm ảnh biển xanh hoặc biển đỏ.

1. Vào https://colab.research.google.com → **New notebook**.
2. Chọn **Runtime → Change runtime type → T4 GPU** → **Save**.
3. Cất API key: bấm biểu tượng 🔑 **Secrets** ở cột trái → **Add new secret**:
   - Name: `ROBOFLOW_API_KEY`
   - Value: key của bạn
   - Bật **Notebook access**
4. Dán từng đoạn dưới đây vào **một ô riêng** rồi bấm ▶ chạy, xong ô này mới chạy ô tiếp theo:

   **Ô 1: cài thư viện**
   ```python
   !pip install -q ultralytics roboflow
   ```

   **Ô 2: tải bộ ảnh biển số**
   ```python
   from google.colab import userdata
   from roboflow import Roboflow
   rf = Roboflow(api_key=userdata.get("ROBOFLOW_API_KEY"))
   dataset = rf.workspace("vietnam-license").project("vietnam-license-plate-hjswj").version(2).download("yolov8")
   ```

   **Ô 3: huấn luyện (30–60 phút, đừng đóng tab)**
   ```python
   from ultralytics import YOLO
   model = YOLO("yolo26n.pt")
   model.train(data=f"{dataset.location}/data.yaml", epochs=60, imgsz=640, batch=32, patience=15)
   print("mAP50 =", model.val().box.map50)
   ```
   Dòng cuối in `mAP50 = ...`, từ **0.90** trở lên là tốt.

   **Ô 4: tải model về máy**
   ```python
   from google.colab import files
   files.download("runs/detect/train/weights/best.pt")
   ```
5. Đổi tên file vừa tải từ `best.pt` thành **`plate.pt`**, chép vào `C:\SourceCode\Yolo\models\` (chưa có thư mục `models` thì tạo mới).

Xong, sang **Bước 4** và chạy **không cần** `--detector`.

---

## Bước 4. Chạy app

Mở PowerShell:

```powershell
cd C:\SourceCode\Yolo
```

Rồi chạy **một** trong các lệnh sau (thay `1` bằng số camera ở Bước 2):

| Muốn làm gì | Cách A (cloud) | Cách B (trên máy) |
|---|---|---|
| Camera điện thoại | `.venv\Scripts\python app.py --detector roboflow --source 1` | `.venv\Scripts\python app.py --source 1` |
| Thử 1 ảnh | `.venv\Scripts\python app.py --detector roboflow --source xe.jpg` | `.venv\Scripts\python app.py --source xe.jpg` |
| Thử cả thư mục ảnh | `.venv\Scripts\python app.py --detector roboflow --source anh_xe` | `.venv\Scripts\python app.py --source anh_xe` |
| Thử file video | `.venv\Scripts\python app.py --detector roboflow --source xe.mp4` | `.venv\Scripts\python app.py --source xe.mp4` |

**Khi đang chạy:**
- Hướng camera vào biển số, cách khoảng **1–3 m**, **giữ yên 2–3 giây**.
- Khung **vàng** `Đang đọc...` là đang đọc chữ. Khung **xanh** kèm biển số (vd. `51F-123.45`) là đã đọc xong và **đã lưu**; cột bên phải hiện 5 biển mới lưu gần nhất.
- App chỉ chốt khi đọc ra **cùng một chữ 3 lần**, để tránh lưu nhầm.
- Phím `q` hoặc `Esc` để thoát. Phím `s` để chụp lưu khung hình đang thấy.
- Với ảnh: bấm phím bất kỳ để sang ảnh tiếp.

**Kết quả lưu ở:**

| Ở đâu | Có gì |
|---|---|
| `output\plates.csv` | Danh sách biển số: ngày (`ngay`), giờ (`gio`), biển số, độ tin cậy. Mở bằng Excel được |
| `output\crops\` | Ảnh cắt riêng biển số |
| `output\frames\` | Ảnh toàn cảnh lúc đọc được |

Cùng một biển số trong 30 giây chỉ được lưu 1 lần.

**Bắn tốc độ** (nối bộ đo STM32 + TFmini Plus qua USB-TTL): `.venv\Scripts\python app.py --serial COM5 --limit 20`. App lưu mọi xe kèm tốc độ, xe vi phạm viền đỏ, xe đúng tốc độ viền xanh, và gửi biển xe vi phạm lên LCD.

**Tra cứu vi phạm** trên web: `.venv\Scripts\python app.py --web` rồi mở http://localhost:8000 (thêm `--demo` để thử với 11 biển số mẫu). Xuất văn bản vi phạm theo lượt, theo chọn, theo từng xe hoặc tất cả. Kết quả dễ đọc nhất ở `output\plates.xlsx`. Xem HUONG_DAN.md, Phần 6B và 6C.

---

## Gặp lỗi?

| Thông báo / hiện tượng | Cách xử lý |
|---|---|
| `Không mở được camera 1` | Kiểm tra DroidCam Client đã bấm **Start** chưa. Thử `--source 0` hoặc `--source 2`. Chạy lại lệnh tìm số camera ở Bước 2 |
| `Chưa đặt biến môi trường ROBOFLOW_API_KEY` | Làm Bước 3A, nhớ **mở PowerShell mới** sau `setx` |
| `Chưa có model biển số models/plate.pt` | Chưa làm Bước 3B. Dùng tạm `--detector roboflow` |
| `The function is not implemented. Rebuild the library with Windows...` | OpenCV bị đổi sang bản headless (thường do cài thêm gói `roboflow`). Sửa: `.venv\Scripts\pip uninstall -y opencv-python-headless opencv-python` rồi `.venv\Scripts\pip install --no-deps opencv-python==4.12.0.88` |
| Khung vàng mãi, không ra chữ | Đưa camera lại gần hơn, đủ sáng, giữ yên, biển số không bị nghiêng nhiều |
| Đọc sai chữ | Đưa camera gần hơn, giữ thẳng, đủ sáng; giữ lâu hơn để app bỏ phiếu nhiều lần. Biển rơ-moóc có chữ R chưa đọc được |
| Hình giật | Cách A chậm do phải gửi lên cloud, chuyển sang Cách B. Cách B vẫn giật thì mở `config.py`, đổi `IMGSZ = 640` thành `IMGSZ = 480` |
| Trình duyệt báo `This site can't be reached` ở `localhost:8000` | Trang tra cứu chưa chạy hoặc cửa sổ của nó đã bị đóng: chạy lại `app.py --web`, để nguyên cửa sổ đó |
| `Không mở được cổng COM5` | Sai cổng (app in ra danh sách cổng) hoặc PuTTY / Serial Monitor đang mở cổng đó |
| Thêm lỗi khác | Xem [HUONG_DAN.md, Phần 9](HUONG_DAN.md) |

---

## Dành cho người sửa code

**Đóng gói thành `.exe` để chia sẻ:**
```powershell
.venv\Scripts\pip install pyinstaller
.venv\Scripts\pyinstaller BienSo.spec --noconfirm
```
Kết quả là thư mục `dist\BienSo\`, gồm **một file** `BienSo.exe` (kiểu onefile, ~274 MB), `DOC_TRUOC.txt`, 3 file `.bat` (bắn tốc độ, tra cứu vi phạm, tra cứu dữ liệu mẫu, lấy từ `phat_hanh\`) và ảnh mẫu. Nén cả thư mục này thành `.zip` rồi gửi đi; người nhận giải nén ra rồi chạy `BienSo.exe`, không cần cài Python. Kiểu onefile gọn nhưng mỗi lần mở chậm hơn kiểu thư mục khoảng 30–60 giây (phải giải nén PyTorch).
- Model tìm biển (`models\plate.pt`) và model đọc chữ (`models\chars.pt`) được đóng gói sẵn, nên chạy được khi không có mạng.
- Bản `.exe` **không có chế độ cloud** (`--detector roboflow`), vì người nhận không có API key Roboflow.
- Kết quả ghi vào `output\` ngay cạnh `BienSo.exe`.

**Chạy test:**
```powershell
.venv\Scripts\python -m unittest discover -s tests -v
```

**Cấu hình** nằm trong `config.py`: ngưỡng tin cậy `CONF`, kích thước ảnh `IMGSZ`, số lần bỏ phiếu `VOTES_TO_CONFIRM`, thời gian chống trùng `DEDUPE_SECONDS`, model id Roboflow `ROBOFLOW_MODEL`, ngưỡng tốc độ `SPEED_LIMIT_KMH`, baud cổng COM `SERIAL_BAUD`, địa điểm in trên văn bản `LOCATION`, cổng web `WEB_PORT`.

**Các file:**

| File | Làm gì |
|---|---|
| `app.py` | Chương trình chính: đọc camera/ảnh/video, phát hiện, vẽ khung, phím tắt |
| `roboflow_detector.py` | Gọi model trên Roboflow (Cách A) |
| `ui.py` | Vẽ giao diện: thanh trạng thái, khung + nhãn biển số, cột "Biển số vừa đọc" |
| `ocr.py` | Cắt biển số, đọc từng ký tự bằng `chars.pt`, tự xoay biển nghiêng, đảo màu biển xanh |
| `plate_text.py` | Sửa lỗi đọc nhầm (số 0 đọc thành chữ O, chữ A đọc thành số 4...), kiểm tra đúng định dạng biển VN, bỏ phiếu |
| `storage.py` | Lưu ảnh, ghi `plates.csv`, CSDL SQLite `bienso.db` và `plates.xlsx`; các hàm đọc cho web |
| `speedlink.py` | Nối bộ đo tốc độ STM32 qua cổng COM (`--serial`): đọc tốc độ, chọn xe vi phạm, gửi biển lên LCD |
| `web.py` | Trang web tra cứu vi phạm (`--web`): tìm kiếm, gợi ý, lọc, xuất thông báo vi phạm A4, tải Excel |
| `demo_data.py` | Dữ liệu mẫu 11 biển cho trang tra cứu (`--web --demo`, thư mục `output_demo/`) |
| `phat_hanh/*.bat` | File bấm đúp đi kèm bản `.exe` (bắn tốc độ, tra cứu, tra cứu dữ liệu mẫu) |
| `train/train_plate.py` | Huấn luyện model ngoài Colab (giống Ô 3 ở Bước 3B) |
| `datasets/` | Bộ ảnh biển số đã tải sẵn (225 MB) |

---

## Ghi nhận khi thử thật

| Ngày | Điện thoại | Cách A/B | Hình/giây | Đọc đúng / số lần thử |
|---|---|---|---|---|
| | | | | |

---

## Nguồn dữ liệu và giấy phép

- **Model biển số** `models/plate.pt`: YOLO26n ([Ultralytics](https://github.com/ultralytics/ultralytics), AGPL-3.0), huấn luyện trên dataset [vietnam-license-plate-hjswj v2](https://universe.roboflow.com/vietnam-license/vietnam-license-plate-hjswj/dataset/2) (CC BY 4.0).
- **Ảnh mẫu** `samples/`: ảnh từ Wikimedia Commons (CC BY-SA) và từ dataset trên (CC BY 4.0). Nguồn và giấy phép từng ảnh ghi trong `samples/test_camera/NGUON_ANH.txt`.
- **Model đọc chữ** `models/chars.pt`: YOLO26n huấn luyện trên dataset [character-license-plate v1](https://universe.roboflow.com/fat-y39us/character-license-plate/dataset/1) (CC BY 4.0, 9.168 ảnh cận biển số; không có chữ R).
