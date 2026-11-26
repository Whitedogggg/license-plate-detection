# Đáp án 14 ảnh test

Cách test: mở ảnh trên laptop bằng app **Photos**, phóng to toàn màn hình. Hướng camera điện thoại vào màn hình, cách khoảng 20–40 cm, giữ yên 2–3 giây. Giảm độ sáng màn hình nếu bị lóa.

Cột **"Đo trên ảnh gốc"** là kết quả mình chạy thử `models/plate.pt` + EasyOCR trực tiếp trên file ảnh (ngày 2026-11-26), chưa qua camera. Ảnh chụp lại màn hình bằng camera sẽ mờ hơn, nên kết quả có thể khác.

| Ảnh | Loại biển | Biển đúng | Đo trên ảnh gốc |
|---|---|---|---|
| 01_wiki | Ô tô, biển vuông 2 dòng | `51A-572.76` | ✅ `51A-572.76` |
| 02_wiki | Ô tô, seri 2 chữ | `50LD-057.01` | ✅ `50LD-057.01` |
| 03_wiki | Xe máy 2 dòng | `55Y5-9805` | ⛔ đọc `55759805` (Y thành 7): bị loại, không lưu |
| 04_wiki | Xe máy 2 dòng | `65P2-3212` | ✅ `65P2-3212` |
| 05_wiki | Ô tô, biển vuông | `51G-656.55` | ✅ `51G-656.55` |
| 06_wiki | Biển xanh (cơ quan nhà nước) | `65A-004.50` | ✅ `65A-004.50` (sau khi sửa cắt ký tự thừa) |
| 07_wiki | Biển đỏ quân đội | `KP-49-99` | ⚪ App **không hỗ trợ** biển quân đội: không khoanh, không lưu |
| 08_wiki | Rơ-moóc (seri R) | `61R-023.09` | ❌ đọc `61R-123.09` (0 thành 1) |
| 09_wiki | Xe khách, chụp xa | `30N-9357` | ✅ `30N-9357` |
| 10_wiki | Ô tô, biển cũ 4 số | `57M-1995` | ⛔ đọc lẫn: bị loại, không lưu |
| 11_duong | Ô tô ngoài đường | `29A-871.80` | ✅ `29A-871.80` |
| 12_duong | Ô tô, biển vuông | `30E-502.07` | ✅ `30E-502.07` |
| 13_duong | Ô tô, **biển chụp nghiêng** | `30E-412.31` | ⛔ đọc sai (biển nghiêng): bị loại, không lưu |
| 14_duong | Ô tô, **chụp tối** | `30G-199.09` | ✅ `30G-199.09` |

**Từ bản v1.0.3** (đọc chữ bằng `models/chars.pt` thay EasyOCR): đọc đúng **12/13**, không ảnh nào lưu sai; chỉ còn 08 (chữ R) bị loại vì model chưa học chữ R.

**Bản v1.0.2 (EasyOCR), bảng trên:** khoanh được biển ở 13/13 ảnh có biển dân sự. Đọc đúng chữ **9/13**, 3 ảnh bị loại (không lưu), 1 ảnh lưu sai (08: `61R-123.09`).

✅ = đúng · ❌ = sai mà vẫn lưu · ⛔ = đọc sai nhưng app tự loại, không lưu

- Phần **khoanh biển** (model YOLO26 ní huấn luyện) đã tốt.
- Phần **đọc chữ** (EasyOCR) là chỗ yếu: hay nhầm chữ và số giống hình nhau (Y/7, 0/1), đọc thừa ký tự, và kém khi biển bị nghiêng.

Nguồn và giấy phép của từng ảnh: xem `NGUON_ANH.txt`.
