# Nhận diện biển số xe (YOLO26)

> 📘 **Người mới dùng: đọc [HUONG_DAN.md](HUONG_DAN.md)**, hướng dẫn chi tiết từng bước kèm cách kiểm tra và xử lý lỗi. README này là bản tóm tắt.

Cầm điện thoại hướng vào xe. Laptop hiện hình từ camera, **khoanh khung quanh biển số**, ghi chữ biển số lên khung và **lưu vào máy** (file Excel + ảnh).

Có 2 cách để app biết đâu là biển số:

| | Cách A: Model trên cloud (Roboflow) | Cách B: Model trên máy |
|---|---|---|
| Chuẩn bị | Chỉ cần API key | Huấn luyện 1 lần trên Google Colab (~1 giờ) |
| Cần mạng | Có | Không |
| Độ mượt | Hình ~10 hình/giây, khung biển số cập nhật 2–3 lần/giây | ~10–20 hình/giây |
| Chi phí | Tốn credit Roboflow mỗi khung hình | Miễn phí |

👉 **Mới bắt đầu: dùng Cách A** để chạy được ngay, rảnh thì làm Cách B.

---

## Bước 1. Cài đặt

> **Máy này đã cài xong**, bỏ qua bước này. Chỉ làm khi cài sang máy khác.

Cần Windows và Python 3.12. Mở PowerShell trong thư mục dự án:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
# easyocr kéo theo OpenCV bản "headless" làm cửa sổ không hiện được, nên đổi lại bản thường:
.venv\Scripts\pip uninstall -y opencv-python-headless opencv-python
.venv\Scripts\pip install --no-deps opencv-python==4.12.0.88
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
5. Tìm **số thứ tự của camera**:
   ```powershell
   cd C:\SourceCode\Yolo
   .venv\Scripts\python -c "import cv2; print([i for i in range(5) if cv2.VideoCapture(i, cv2.CAP_MSMF).isOpened()])"
   ```
   Ví dụ in ra `[0, 1]`: `0` là webcam laptop, **`1` là điện thoại**. Ghi nhớ số này.

---

## Bước 3A. Dùng model trên cloud (Roboflow)

Đặt API key (chỉ làm **1 lần**):

```powershell
setx ROBOFLOW_API_KEY "<key Roboflow của bạn>"
```

Sau đó **đóng PowerShell và mở cửa sổ mới** để key có hiệu lực.

> 🔒 Không ghi key vào file nào trong dự án. Lấy key ở Roboflow → Settings → API Keys.

Xong, sang **Bước 4** và chạy với `--detector roboflow`.

---

## Bước 3B. Huấn luyện model chạy trên máy (Google Colab, làm 1 lần)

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

---

## Gặp lỗi?

| Thông báo / hiện tượng | Cách xử lý |
|---|---|
| `Không mở được camera 1` | Kiểm tra DroidCam Client đã bấm **Start** chưa. Thử `--source 0` hoặc `--source 2`. Chạy lại lệnh tìm số camera ở Bước 2 |
| `Chưa đặt biến môi trường ROBOFLOW_API_KEY` | Làm Bước 3A, nhớ **mở PowerShell mới** sau `setx` |
| `Chưa có model biển số models/plate.pt` | Chưa làm Bước 3B. Dùng tạm `--detector roboflow` |
| `The function is not implemented. Rebuild the library with Windows...` | OpenCV bị đổi sang bản headless. Chạy 2 dòng sửa OpenCV ở cuối Bước 1 |
| Khung vàng mãi, không ra chữ | Đưa camera lại gần hơn, đủ sáng, giữ yên, biển số không bị nghiêng nhiều |
| Đọc sai chữ | Phần đọc chữ (EasyOCR) chưa chuẩn với font biển số VN, đây là điểm yếu đã biết. Giữ camera lâu hơn để app bỏ phiếu nhiều lần |
| Hình giật | Cách A chậm do phải gửi lên cloud, chuyển sang Cách B. Cách B vẫn giật thì mở `config.py`, đổi `IMGSZ = 640` thành `IMGSZ = 480` |

---

## Dành cho người sửa code

**Đóng gói thành `.exe` để chia sẻ:**
```powershell
.venv\Scripts\pip install pyinstaller
.venv\Scripts\pyinstaller BienSo.spec --noconfirm
```
Kết quả là thư mục `dist\BienSo\`, gồm `BienSo.exe`, `DOC_TRUOC.txt`, ảnh mẫu và thư mục `_internal`. Nén cả thư mục này thành `.zip` rồi gửi đi; người nhận giải nén ra rồi chạy `BienSo.exe`, không cần cài Python.
- Model biển số (`models\plate.pt`) và model EasyOCR (lấy từ `~\.EasyOCR\model`) được đóng gói sẵn, nên chạy được khi không có mạng.
- Bản `.exe` **không có chế độ cloud** (`--detector roboflow`), vì người nhận không có API key Roboflow.
- Kết quả ghi vào `output\` ngay cạnh `BienSo.exe`.

**Chạy test:**
```powershell
.venv\Scripts\python -m unittest discover -s tests -v
```

**Cấu hình** nằm trong `config.py`: ngưỡng tin cậy `CONF`, kích thước ảnh `IMGSZ`, số lần bỏ phiếu `VOTES_TO_CONFIRM`, thời gian chống trùng `DEDUPE_SECONDS`, model id Roboflow `ROBOFLOW_MODEL`.

**Các file:**

| File | Làm gì |
|---|---|
| `app.py` | Chương trình chính: đọc camera/ảnh/video, phát hiện, vẽ khung, phím tắt |
| `roboflow_detector.py` | Gọi model trên Roboflow (Cách A) |
| `ui.py` | Vẽ giao diện: thanh trạng thái, khung + nhãn biển số, cột "Biển số vừa đọc" |
| `ocr.py` | Cắt biển số, tách biển 2 dòng, đọc chữ bằng EasyOCR |
| `plate_text.py` | Sửa lỗi đọc nhầm (số 0 đọc thành chữ O, chữ A đọc thành số 4...), kiểm tra đúng định dạng biển VN, bỏ phiếu |
| `storage.py` | Lưu ảnh và ghi `plates.csv` |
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
- **Đọc chữ:** [EasyOCR](https://github.com/JaidedAI/EasyOCR) (Apache-2.0).
