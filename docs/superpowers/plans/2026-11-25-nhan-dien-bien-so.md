# Nhận diện biển số xe (YOLO26 + camera điện thoại): plan triển khai

> **Cho agent thực hiện:** Làm hết các task trong một lượt trên working tree hiện tại, tick `- [ ]` khi xong. Không commit, không build.

**Mục tiêu:** Cầm điện thoại (làm webcam qua cáp USB-C) hướng vào xe. Laptop hiện video, khoanh khung quanh biển số, ghi chữ biển số lên khung, và lưu ảnh cùng chữ vào máy.

**Kiến trúc:** Một app Python chạy vòng lặp OpenCV, các bước như sau:
1. Đọc khung hình.
2. YOLO26 (Ultralytics) phát hiện và theo dõi (track) biển số.
3. Cắt vùng biển số.
4. EasyOCR đọc chữ, tách làm 2 dòng với biển xe máy.
5. Chuẩn hóa theo định dạng biển VN.
6. Bỏ phiếu qua nhiều khung hình để kết quả ổn định.
7. Vẽ lên màn hình, lưu CSV và ảnh.

OCR chỉ chạy cho track chưa chốt chứ không chạy mỗi khung hình, để CPU chạy kịp.

**Công nghệ:** Python 3.12.10 (đã có), `ultralytics` (YOLO26), `opencv-python`, `easyocr`, `unittest` (thư viện chuẩn, không thêm pytest).

**Spec:** Nằm trong mục "Yêu cầu & thiết kế" bên dưới (dự án mới, người dùng yêu cầu thẳng plan).

---

## Yêu cầu & thiết kế

**Yêu cầu nguyên văn:** "tôi đang cần tìm phần mềm, nhận diện biển số xe, Nếu có hiện box hiển thị đc lên biển số xe thì ngon, kiểu nhận diện khoanh vuông biển số xe lại, Xong lưu trữ vào máy tính, kết nối camera type C, Hiển thị trên máy tính, sử dụng Yolo 2026, viết bằng python -> kết quả mong muốn tôi cầm cái camera điện thoại tôi chiếu vào cái xe mà nó đọc được trên laptop cho t cái biển số xe là oke"

**Môi trường đã đo (2026-11-25):**
- `C:\SourceCode\Yolo` trống, chưa phải git repo.
- Có Python 3.12.10; chưa cài ultralytics, opencv, torch, easyocr.
- Không có GPU NVIDIA (`nvidia-smi` không trả gì): nhận diện chạy bằng CPU, còn huấn luyện phải làm trên Google Colab.
- RAM 15.5 GB.

**Quyết định (tự chọn, sửa lại được):**

| Vấn đề | Chọn | Lý do |
|---|---|---|
| "YOLO 2026" | Ultralytics **YOLO26n** (`yolo26n.pt`) | Dòng YOLO mới nhất của Ultralytics; bản `n` tối ưu cho CPU |
| Model biển số | Huấn luyện thêm (fine-tune) YOLO26n trên dataset biển số VN của Roboflow Universe, 1 class `plate`, chạy trên GPU miễn phí của Colab | Model COCO gốc không có class biển số |
| Đọc chữ | EasyOCR (`['en']`, chỉ cho phép ký tự `0-9A-Z.-`) | Dùng lại torch mà ultralytics đã cài; cài bằng 1 lệnh trên Windows. PaddleOCR nặng và hay lỗi trên Windows |
| Biển 2 dòng (xe máy) | Ảnh biển có tỉ lệ rộng/cao < 2.0 thì cắt đôi theo chiều ngang, OCR từng nửa rồi nối lại | OCR cả biển 2 dòng một lần thường đọc lộn dòng |
| Ổn định kết quả | Theo dõi bằng `model.track(persist=True)`; mỗi track bỏ phiếu, chốt khi một chuỗi hợp lệ được ≥ 3 phiếu | Đọc từ một khung đơn lẻ hay sai 1 ký tự |
| Camera điện thoại qua USB-C | **DroidCam** (Android/iOS, chế độ USB): Windows nhận như webcam và `cv2.VideoCapture(index)` đọc được | App không cần biết đó là điện thoại; webcam USB-C thật cũng chạy y vậy. Phone Link của Windows chỉ chạy qua Wi‑Fi |
| Hiển thị | Cửa sổ `cv2.imshow` | Đủ cho "hiện trên laptop"; cần thì làm giao diện riêng sau |
| Lưu trữ | `output/plates.csv`, `output/crops/<thời gian>_<biển>.jpg` và ảnh toàn cảnh; cùng một biển trong 30 giây chỉ lưu 1 lần | CSV mở bằng Excel được, không cần DB |

**Không làm (YAGNI):** giao diện Qt hoặc web, database, nhiều camera cùng lúc, đếm xe, gửi lên server, tra cứu chủ xe.

**Tiêu chí đạt:**
1. `python -m unittest discover -s tests -v` đạt hết.
2. `python app.py --source samples/` chạy trên ảnh mẫu: mỗi ảnh có khung và chữ biển số, `plates.csv` có dòng tương ứng.
3. Thử thật: điện thoại nối qua DroidCam USB, hướng vào biển số cách khoảng 1–3 m. Trong tối đa 2 giây laptop hiện khung xanh và đúng chữ biển số; `output/plates.csv` có 1 dòng, không bị lặp khi tiếp tục giữ camera.
4. FPS hiển thị ≥ 10 trên CPU laptop (in ở góc màn hình).

**Chưa xác minh:**
- Dataset Roboflow cụ thể và chất lượng của nó: chọn lúc làm Task 2 (cần tài khoản Roboflow miễn phí).
- Độ chính xác của EasyOCR với biển VN thật; dưới khoảng 80% thì dùng phương án B ở Task 4.
- FPS thật trên laptop này.
- Điện thoại là Android hay iPhone (DroidCam hỗ trợ cả hai; iPhone nối USB cần iTunes hoặc Apple Devices).

## Ràng buộc chung

- Python 3.12; chỉ thêm 3 package `ultralytics`, `opencv-python`, `easyocr` (ghi trong `requirements.txt`, cài sau khi được duyệt).
- Test dùng `unittest` của thư viện chuẩn.
- Không viết cứng đường dẫn tuyệt đối; mọi hằng số nằm trong `config.py`.
- Sau khi đã tải model thì chạy được không cần mạng (EasyOCR tải khoảng 100 MB model ở lần chạy đầu).
- Định dạng biển VN chấp nhận (sau chuẩn hóa, bỏ `.`, `-`, khoảng trắng): `^\d{2}[A-Z]{1,2}\d?\d{4,5}$`, ví dụ `51F12345`, `30A99999`, `59X112345`, `29LD12345`.

## Điểm cần soát kỹ

1. **Không mở được camera** (DroidCam chưa chạy, sai số thứ tự camera): app in lỗi rõ "Không mở được camera <số>, thử --source 1" rồi thoát, không treo. Test ở Task 6.
2. **Vùng cắt rỗng hoặc khung tràn mép ảnh:** vùng cắt phải nằm gọn trong khung hình; vùng cắt kích thước 0 thì bỏ qua, không crash. Test `clamp_box` ở Task 4.
3. **OCR ra chữ rác** (`""`, `"|||"`, nhầm O/0, I/1): bước chuẩn hóa sửa O→0, I/L→1, B→8 ở vị trí phải là số; chuỗi không hợp lệ thì không lưu. Test ở Task 3.
4. **Một xe bị lưu hàng trăm lần** khi giữ camera: chống trùng trong 30 giây. Test ở Task 5.
5. **Ký tự đặc biệt lọt vào tên file** (`51F-123.45`): tên file chỉ chứa `[0-9A-Z_]`. Test ở Task 5.

---

## Cấu trúc file

```
C:\SourceCode\Yolo\
  requirements.txt
  config.py          # hằng số: đường dẫn model, ngưỡng, thư mục output
  plate_text.py      # chuẩn hóa, kiểm tra định dạng, bỏ phiếu (thuần logic, không I/O)
  ocr.py             # cắt vùng biển, tách 2 dòng, gọi EasyOCR
  storage.py         # lưu ảnh, CSV, chống trùng
  app.py             # vòng lặp camera, YOLO track, vẽ khung, phím tắt
  README.md          # cài đặt, nối điện thoại, cách chạy
  train/train_plate.py
  models/plate.pt    # weights sau khi huấn luyện ở Colab, tải về đặt vào đây
  samples/           # vài ảnh xe để thử khi không có camera
  tests/test_plate_text.py, tests/test_ocr.py, tests/test_storage.py, tests/test_app.py
  output/            # sinh ra khi chạy
```

---

### Task 1: Môi trường

**File:** tạo `requirements.txt`, `config.py`

- [x] **Bước 1:** `requirements.txt` gồm `ultralytics>=8.4`, `opencv-python`, `easyocr`.
- [x] **Bước 2:** `py -3.12 -m venv .venv` rồi `.venv\Scripts\pip install -r requirements.txt` (torch bản CPU tự cài theo, khoảng 1.5 GB).
- [x] **Bước 3:** `config.py` gồm `PLATE_MODEL = "models/plate.pt"`, `CONF = 0.4`, `IMGSZ = 640`, `TWO_ROW_RATIO = 2.0`, `VOTES_TO_CONFIRM = 3`, `DEDUPE_SECONDS = 30`, `OUTPUT_DIR = "output"`, `PLATE_REGEX = r"^\d{2}[A-Z]{1,2}\d?\d{4,5}$"`.
- [x] **Bước 4:** Kiểm tra: `.venv\Scripts\python -c "from ultralytics import YOLO; YOLO('yolo26n.pt'); import easyocr, cv2; print('ok')"` in ra `ok`.

### Task 2: Model phát hiện biển số (Colab)

**File:** tạo `train/train_plate.py`; kết quả là `models/plate.pt`

**Giao tiếp:** tạo ra `models/plate.pt`, model YOLO phát hiện 1 class `plate` (index 0).

- [x] **Bước 1:** Chọn dataset biển số VN trên Roboflow Universe (tìm "vietnam license plate"), ưu tiên dataset từ 2.000 ảnh, có cả biển 1 dòng và 2 dòng. Export ở định dạng YOLO (YOLO26/YOLOv8) và gộp mọi class thành `plate`. *(Dùng `vietnam-license/vietnam-license-plate-hjswj` v2, cũng chạy cloud qua `--detector roboflow`.)*
- [x] **Bước 2:** `train/train_plate.py` gọi `YOLO("yolo26n.pt").train(data=<data.yaml>, epochs=60, imgsz=640, batch=32, patience=15)`. Ghi vào README các bước chạy trên Colab (Runtime → T4 GPU) và tải `runs/detect/train/weights/best.pt` về đặt thành `models/plate.pt`.
- [x] **Bước 3:** Kiểm tra trên Colab: `metrics.box.map50 >= 0.90` trên tập kiểm định. Thấp hơn thì tăng epochs hoặc thêm dữ liệu trước khi làm tiếp. *(2026-11-26: mAP50 = 0.974 trên 169 ảnh test, precision 0.990, recall 0.971, 31 ms/ảnh CPU.)*
- [x] **Bước 4:** Kiểm tra trên máy: `.venv\Scripts\yolo predict model=models/plate.pt source=samples/`; ảnh trong `runs/detect/predict` có khung quanh biển số.

### Task 3: Chuẩn hóa chữ biển số và bỏ phiếu

**File:** tạo `plate_text.py`, `tests/test_plate_text.py`

**Giao tiếp, các task sau dùng:**
- `normalize(raw: str) -> str`: viết hoa, bỏ ký tự ngoài `[0-9A-Z]`, sửa nhầm lẫn theo vị trí. Hai ký tự đầu và phần số ở cuối: `O→0, I→1, L→1, Z→2, S→5, B→8, G→6`. Ký tự thứ 3 phải là chữ: `0→D, 8→B, 5→S, 2→Z, 6→G`.
- `is_valid(plate: str) -> bool`: khớp `config.PLATE_REGEX`.
- `format_plate(plate: str) -> str`: dạng hiển thị, `51F12345 → 51F-123.45`, `30A9999 → 30A-9999`, `59X112345 → 59X1-123.45`.
- `class Voter`: `add(track_id: int, plate: str) -> str | None` trả về chuỗi khi chuỗi đó đạt `VOTES_TO_CONFIRM` phiếu trong track, và chỉ trả một lần; `forget(track_id)` xóa track.

- [x] **Bước 1: Viết test**
```python
assert normalize("51F-123.45") == "51F12345"
assert normalize("5lF-l23.45") == "51F12345"   # chữ l lẫn với số 1
assert normalize("3OA-999.99") == "30A99999"
assert normalize("") == ""
assert is_valid("51F12345") and is_valid("59X112345") and is_valid("29LD12345")
assert not is_valid("ABC") and not is_valid("")
assert format_plate("51F12345") == "51F-123.45"
assert format_plate("30A9999") == "30A-9999"
v = Voter()
assert v.add(1, "51F12345") is None
v.add(1, "51F12845")
assert v.add(1, "51F12345") is None
assert v.add(1, "51F12345") == "51F12345"
assert v.add(1, "51F12345") is None            # đã chốt, không trả lại
```
- [x] **Bước 2:** `python -m unittest tests.test_plate_text -v` báo FAIL (chưa có module).
- [x] **Bước 3:** Viết `plate_text.py`.
- [x] **Bước 4:** Chạy lại thì test PASS.

### Task 4: OCR vùng biển số

**File:** tạo `ocr.py`, `tests/test_ocr.py`

**Giao tiếp:**
- Dùng: `normalize` (Task 3).
- Tạo ra:
  - `clamp_box(box: tuple[int,int,int,int], w: int, h: int) -> tuple | None`
  - `split_rows(crop: np.ndarray) -> list[np.ndarray]`: trả 1 phần nếu rộng/cao ≥ `TWO_ROW_RATIO`, nếu không thì trả 2 nửa trên và dưới.
  - `class PlateReader` có `read(crop: np.ndarray) -> str`: chữ đã qua `normalize`, chuỗi rỗng nếu không đọc được.

- [x] **Bước 1: Viết test** (không cần EasyOCR)
```python
assert clamp_box((-5, -5, 50, 20), 100, 100) == (0, 0, 50, 20)
assert clamp_box((90, 90, 150, 150), 100, 100) == (90, 90, 100, 100)
assert clamp_box((50, 50, 50, 60), 100, 100) is None          # rộng bằng 0
assert len(split_rows(np.zeros((40, 160, 3), np.uint8))) == 1  # tỉ lệ 4:1, 1 dòng
assert len(split_rows(np.zeros((100, 140, 3), np.uint8))) == 2 # tỉ lệ 1.4:1, 2 dòng
```
- [x] **Bước 2:** Chạy test, báo FAIL.
- [x] **Bước 3:** Viết `ocr.py`. `PlateReader.__init__` tạo `easyocr.Reader(['en'], gpu=False)` một lần. `read` phóng to mỗi dòng lên khoảng 64 px chiều cao, chuyển ảnh xám, gọi `readtext(..., allowlist="0123456789ABCDEFGHKLMNPSTUVXYZ.-", detail=0)`, nối các dòng rồi `normalize`.
- [x] **Bước 4:** Chạy test, PASS. Kiểm tra tay: `python -c "from ocr import PlateReader; import cv2; print(PlateReader().read(cv2.imread('samples/crop1.jpg')))"` ra đúng biển số. *(Đã kiểm bằng ảnh biển giả: 3/3 đúng, gồm biển 2 dòng. Chưa có ảnh thật `samples/crop1.jpg`.)*
- **Phương án B** (chỉ dùng khi đo thật thấy kém chính xác): thay EasyOCR bằng một model YOLO26 thứ hai nhận diện ký tự (36 class), giữ nguyên giao tiếp `PlateReader.read`.

### Task 5: Lưu trữ

**File:** tạo `storage.py`, `tests/test_storage.py`

**Giao tiếp, các task sau dùng:** `class PlateStore(out_dir: str, dedupe_seconds: int)` có `save(plate: str, crop, frame, conf: float, now: float | None = None) -> bool`, trả False nếu trùng trong khoảng chống trùng. `plates.csv` có các cột `ngay,gio,plate,display,conf,crop_path,frame_path` (2026-11-26: tách cột `time` thành ngày + giờ), mã hóa UTF-8 có BOM để Excel đọc đúng.

- [x] **Bước 1: Viết test** (dùng `tempfile.TemporaryDirectory`)
```python
s = PlateStore(tmp, 30); img = np.zeros((10, 10, 3), np.uint8)
assert s.save("51F12345", img, img, 0.9, now=1000)
assert not s.save("51F12345", img, img, 0.9, now=1010)   # trùng trong 30 giây
assert s.save("51F12345", img, img, 0.9, now=1031)
assert s.save("30A99999", img, img, 0.9, now=1031)
rows = list(csv.DictReader(open(f"{tmp}/plates.csv", encoding="utf-8-sig")))
assert len(rows) == 3 and rows[0]["display"] == "51F-123.45"
assert all(re.fullmatch(r"[0-9A-Z_]+\.jpg", os.path.basename(r["crop_path"])) for r in rows)
```
- [x] **Bước 2:** Chạy test, báo FAIL.
- [x] **Bước 3:** Viết `storage.py`: tạo thư mục `crops/` và `frames/`, tên file dạng `YYYYmmdd_HHMMSS_<biển số>.jpg`.
- [x] **Bước 4:** Chạy test, PASS.

### Task 6: App chính (camera và hiển thị)

**File:** tạo `app.py`, `tests/test_app.py`

**Giao tiếp:**
- Dùng: Task 3, 4, 5.
- Tạo ra: lệnh `python app.py [--source 0|<số>|<file video>|<thư mục ảnh>] [--conf 0.4]`; hàm `open_source(src: str) -> cv2.VideoCapture` ném `SystemExit` kèm thông báo tiếng Việt khi không mở được nguồn.

- [x] **Bước 1: Viết test:** `open_source("99")` ném `SystemExit` có chứa `"Không mở được camera 99"`.
- [x] **Bước 2:** Chạy test, báo FAIL.
- [x] **Bước 3:** Viết `app.py`. Vòng lặp:
  1. `results = model.track(frame, persist=True, conf=CONF, imgsz=IMGSZ, verbose=False)`.
  2. Với mỗi khung có `track_id`: track đã chốt thì dùng chữ đã chốt. Track chưa chốt thì cứ 2 khung hình đọc một lần: `clamp_box`, cắt vùng, `reader.read`; chuỗi `is_valid` thì `voter.add`. Khi chốt thì `store.save` và in ra console.
  3. Vẽ `cv2.rectangle` (xanh lá khi đã chốt, vàng khi đang đọc) và `cv2.putText(format_plate(...))` phía trên khung, có nền đen cho dễ đọc; FPS ở góc trái.
  4. Phím tắt: `q` hoặc `Esc` để thoát, `s` để lưu tay ảnh toàn khung. Với thư mục ảnh: hiện từng ảnh, nhấn phím bất kỳ để sang ảnh tiếp.
  5. Track biến mất quá 2 giây thì `voter.forget`.
- [x] **Bước 4:** Chạy test, PASS.
- [ ] **Bước 5:** `python app.py --source samples/`: mỗi ảnh có khung và chữ, `output/plates.csv` có dòng (tiêu chí 2).

### Task 7: Thử thật với điện thoại

**File:** tạo `README.md` ở gốc (cài đặt, huấn luyện trên Colab, nối điện thoại, cách chạy).

- [x] **Bước 1:** Cài **DroidCam** trên điện thoại và DroidCam Client trên Windows. Với Android: bật *USB debugging*, cắm cáp USB-C, chọn kết nối **USB** trong client rồi bấm Start.
- [x] **Bước 2:** Tìm số thứ tự camera: `python -c "import cv2; print([i for i in range(5) if cv2.VideoCapture(i, cv2.CAP_MSMF).isOpened()])"`. Webcam laptop thường là 0, DroidCam là 1.
- [x] **Bước 3:** `python app.py --source 1`, hướng vào biển số thật, kiểm tra tiêu chí 3 và 4. Ghi FPS và tỉ lệ đọc đúng (số biển đúng / tổng số lần thử) vào README. *(2026-11-26: người dùng xác nhận đọc được biển thật qua DroidCam USB + Roboflow; cần `CAP_MSMF` và 1280x720.)*
- [ ] **Bước 4:** FPS dưới 10 thì hạ `IMGSZ = 480`, hoặc export ONNX (`yolo export model=models/plate.pt format=onnx`) rồi đổi `PLATE_MODEL`.
