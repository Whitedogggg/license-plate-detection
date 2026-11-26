# Chọn camera theo tên: laptop, điện thoại, webcam rời — plan triển khai

> **Cho agent thực hiện:** Làm hết các task trong một lượt trên working tree hiện tại, tick `- [ ]` khi xong. Không commit, không build.

**Mục tiêu:** Dùng được cả 3 loại camera (laptop, điện thoại qua DroidCam, webcam USB rời) và tự chọn dùng cái nào; app hiện **tên** từng camera thay vì chỉ số 0/1/2.

**Kiến trúc:** Lấy danh sách tên camera từ Windows (cùng thứ tự với chỉ số OpenCV MSMF). `pick_camera()` hiện tên + loại camera; `--source` nhận thêm một phần tên (vd. `--source usb`). Khi mở camera xin định dạng MJPG để webcam USB 2.0 đạt 30 hình/giây ở 720p.

**Công nghệ:** Python 3.12, OpenCV MSMF (đang dùng), PowerShell + Windows.Devices.Enumeration (có sẵn trên Windows 10/11). Không thêm package.

---

## Yêu cầu & phân tích ảnh hưởng

**1. Yêu cầu nguyên văn:**
- "bây giờ tôi có thông tin của camera rời như sau, ní làm giúp tôi thêm nhận diện biển số khi sử dụng camera rời nhé." (webcam USB 2.0, HD 1280x720, chế độ 640x480/1280x720/1920x1080, tự lấy nét 8 cm–vô cực)
- "ý tôi là vừa có thể sử dụng camera latop, vừa camera điện thoại, và camera rời luôn nhé, tùy mình chọn thôi."
- "hiện tại tôi không có camera rời, ní cứ viết chức năng cho nó đi nhé" (tính là đã duyệt plan)

**2. Code liên quan:**
- `app.py` `open_source()`: mở camera bằng `cv2.CAP_MSMF`, xin 1280x720.
- `app.py` `pick_camera()`: dò chỉ số 0–4, chỉ in số, Enter chọn số cuối.
- `app.py` `main()`: `--source` bỏ trống → `pick_camera()`; là số → camera; còn lại → file/thư mục.
- `tests/test_app.py` `TestPickCamera`.
- `DOC_TRUOC.txt`, `HUONG_DAN.md` Phần 5–6: ghi "0 thường là webcam laptop, 1 là điện thoại".

**3. Dữ liệu đo thật (2026-11-26):**
- Windows liệt kê lần 1 `0 Integrated Camera, 1 DroidCam Video`; lần 2 **`0 DroidCam Video, 1 Integrated Camera`** → thứ tự đổi giữa các lần, câu "0 là laptop" trong hướng dẫn đang sai.
- Thứ tự Windows khớp chỉ số MSMF cả 2 lần (MSMF 0 = hình đen của DroidCam chưa truyền, MSMF 1 = hình camera laptop).
- Xin MJPG trên camera laptop và DroidCam: vẫn 1280x720, 30,3 hình/giây.
- Webcam rời chưa có: chưa đo tên và tốc độ thật.

**4. Quyền:** không áp dụng.
**5. Hợp đồng:** `--source <số>` giữ nguyên; thêm `--source <một phần tên>`. `open_source`, `pick_camera` chỉ dùng trong `app.py` và test.
**6. Kiểm chứng:** Task 5.
**7. Chưa xác minh:** tên thật của webcam rời; webcam rời có nhận MJPG qua MSMF không; góc nhìn webcam (giả định ~60°).

## Quyết định

| Vấn đề | Chọn | Lý do |
|---|---|---|
| Lấy tên camera | PowerShell `Windows.Devices.Enumeration`, hết giờ 10 s | Không thêm package; đã đo khớp thứ tự MSMF |
| Lấy tên lỗi | Hiện số như cũ | Không làm hỏng cách dùng hiện tại |
| Loại camera | `DroidCam` → điện thoại; `Integrated`/`Built-in` → camera laptop; còn lại → camera rời (USB) | Không cần nhớ tên thiết bị |
| Enter không gõ số | Ưu tiên camera rời → điện thoại → laptop | Cắm thêm camera thường là muốn dùng nó |
| `--source` theo tên | Một phần tên, không phân biệt hoa thường | Shortcut cố định, không phụ thuộc thứ tự |
| Định dạng hình | Xin MJPG trước khi xin 1280x720 | Webcam USB 2.0 ở 720p không nén thường ~10 hình/giây |
| Hiển thị | Dòng dưới ghi tên camera đang dùng | Biết đang chạy camera nào |

**Không làm:** đổi camera khi đang chạy, nhiều camera cùng lúc, chỉnh lấy nét/độ sáng.

---

### Task 1: Lấy tên và loại camera
- [x] Test `camera_kind`, `camera_names` khi PowerShell lỗi → FAIL → viết `camera_names() -> list[str]`, `camera_kind(name) -> str` → PASS.

### Task 2: Chọn camera theo tên
- [x] Test Enter ưu tiên rời → điện thoại → laptop; không lấy được tên vẫn chạy; `resolve_camera("usb"/"DROID"/"2"/"abc", names)` → FAIL → sửa `pick_camera`, thêm `resolve_camera`, nối `main` → PASS.

### Task 3: MJPG + tên camera trên giao diện
- [x] `open_source` xin MJPG trước 1280x720; `info` dòng dưới có tên camera; đo lại 2 camera hiện có vẫn 30 hình/giây.

### Task 4: Hướng dẫn
- [x] `DOC_TRUOC.txt`, `HUONG_DAN.md`, `README.md`: webcam rời, chọn theo tên, bỏ câu "0 là laptop".

### Task 5: Kiểm chứng
- [ ] Tất cả test đạt; chạy thật danh sách camera trên máy; **CHƯA THỬ THẬT** webcam rời.

## Kết quả (2026-11-26)

- 56/56 test đạt. Chạy thật: `list_cameras()` 0,3 s -> `DroidCam Video` (điện thoại), `Integrated Camera` (camera laptop, vị trí Front); camera laptop qua `open_source` có MJPG vẫn 1280x720, 30,3 hình/giây.
- Review `ecc:code-reviewer`: 0 CRITICAL/HIGH. Đã sửa: nhận camera laptop theo vị trí lắp (EnclosureLocation) thay vì chỉ theo tên; tách `resolve_source()` có test; test PowerShell hết giờ/lỗi; gọi PowerShell bằng đường dẫn đầy đủ.
- CHƯA THỬ THẬT với webcam rời (chưa có thiết bị).
