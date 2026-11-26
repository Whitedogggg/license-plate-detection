"""Nhận diện biển số từ camera (điện thoại qua DroidCam USB), video hoặc thư mục ảnh.

Chạy:  python app.py --source 1         (camera số 1)
       python app.py --source samples/  (thư mục ảnh, phím bất kỳ để sang ảnh kế)
Phím:  q / Esc thoát, s lưu tay ảnh toàn khung.
"""
import argparse
import os
import time
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

import config
from ocr import PlateReader, clamp_box
from plate_text import Voter, format_plate, is_valid
from storage import PlateStore, imread, imwrite
from ui import Screen, setup_window

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
WINDOW = "Bien so xe"  # tiêu đề cửa sổ OpenCV không hiện được dấu tiếng Việt


def open_source(src: str) -> cv2.VideoCapture:
    if src.isdigit():
        cap = cv2.VideoCapture(int(src), cv2.CAP_MSMF)  # driver DroidCam mới không mở được bằng CAP_DSHOW
        if not cap.isOpened():
            raise SystemExit(f"Không mở được camera {src}. Kiểm tra DroidCam đã bấm Start chưa, hoặc thử --source 1")
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_SIZE[0])
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_SIZE[1])
        return cap
    cap = cv2.VideoCapture(src) if os.path.isfile(src) else None
    if cap is None or not cap.isOpened():
        raise SystemExit(f"Không mở được video {src}")
    return cap


class LocalDetector:
    """YOLO26 chạy trên máy với models/plate.pt."""

    def __init__(self, path: str):
        if not os.path.isfile(path):
            raise SystemExit(f"Chưa có model biển số {path}. Xem README.md, mục 'Huấn luyện model', hoặc dùng --detector roboflow.")
        from ultralytics import YOLO

        self.model = YOLO(path)

    def detect(self, frame):
        b = self.model.predict(frame, conf=config.CONF, imgsz=config.IMGSZ, verbose=False)[0].boxes
        return list(zip(b.xyxy.tolist(), b.conf.tolist()))

    def track(self, frame):
        b = self.model.track(frame, persist=True, conf=config.CONF, imgsz=config.IMGSZ, verbose=False)[0].boxes
        if b.id is None:
            return []
        return list(zip(b.xyxy.tolist(), b.id.int().tolist(), b.conf.tolist()))


class CloudDetector:
    """Model trên Roboflow; theo dõi xe bằng ByteTrack của supervision (cài kèm inference-sdk)."""

    def __init__(self, model_id: str):
        import supervision as sv
        from roboflow_detector import RoboflowDetector

        self.rf = RoboflowDetector(model_id, config.CONF)
        self.tracker = sv.ByteTrack()
        self.sv = sv

    def detect(self, frame):
        # gửi ảnh nhỏ cho nhanh (1280x720: ~555 ms, 640x360: ~319 ms, đo 2026-11-26); đọc chữ vẫn cắt từ ảnh gốc
        s = min(1.0, config.CLOUD_MAX_WIDTH / frame.shape[1])
        small = frame if s == 1.0 else cv2.resize(frame, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        return [((x1 / s, y1 / s, x2 / s, y2 / s), conf) for (x1, y1, x2, y2), conf in self.rf.detect(small)]

    def track(self, frame):
        boxes = self.detect(frame)
        dets = self.sv.Detections(
            xyxy=np.array([b for b, _ in boxes], dtype=float).reshape(-1, 4),
            confidence=np.array([c for _, c in boxes], dtype=float),
            class_id=np.zeros(len(boxes), dtype=int),
        )
        dets = self.tracker.update_with_detections(dets)
        return list(zip(dets.xyxy.tolist(), dets.tracker_id.tolist(), dets.confidence.tolist()))


def read_plate(frame, xyxy, reader: PlateReader):
    """Cắt vùng biển (nới OCR_PAD cho đủ ký tự sát mép) và đọc chữ. Trả (crop, chữ, top_len, hợp_lệ)."""
    h, w = frame.shape[:2]
    cb = clamp_box(xyxy, w, h, pad=config.OCR_PAD)
    crop = frame[cb[1]:cb[3], cb[0]:cb[2]]
    text, top_len = reader.read(crop)
    return crop, text, top_len, is_valid(text, top_len)


def save_plate(store: PlateStore, screen: Screen, plate: str, top_len, crop, frame, conf: float) -> bool:
    """Lưu vào CSV + ảnh và hiện lên cột "Biển số vừa đọc"; False nếu trùng hoặc không ghi được."""
    if not store.save(plate, crop, frame, conf, top_len=top_len):
        return False
    screen.add_saved(crop, format_plate(plate, top_len), conf)
    return True


def run_images(folder: str, model, reader: PlateReader, store: PlateStore, screen: Screen) -> None:
    files = (
        [os.path.basename(folder)] if os.path.isfile(folder)
        else sorted(f for f in os.listdir(folder) if f.lower().endswith(IMAGE_EXTS))
    )
    folder = os.path.dirname(folder) if os.path.isfile(folder) else folder
    if not files:
        raise SystemExit(f"Thư mục {folder} không có ảnh")
    window_ready = False
    for name in files:
        frame = imread(os.path.join(folder, name))
        if frame is None:
            print(f"Bỏ qua {name}: không đọc được ảnh")
            continue
        h, w = frame.shape[:2]
        drawn = []
        for xyxy, conf in model.detect(frame):
            box = clamp_box(xyxy, w, h)
            if box is None:
                continue
            crop, plate, top_len, ok = read_plate(frame, xyxy, reader)
            if ok:
                save_plate(store, screen, plate, top_len, crop, frame, conf)
            print(f"{name}: {format_plate(plate, top_len) if ok else '(không đọc được: ' + plate + ')'}")
            drawn.append((box, format_plate(plate, top_len) if ok else "?", ok))
        canvas = screen.render(frame, drawn, fps=None, state="image", info=name)
        if not window_ready:  # chỉ đặt cỡ 1 lần, để cỡ người dùng tự kéo được giữ khi sang ảnh khác
            setup_window(WINDOW, canvas.shape[1], canvas.shape[0])
            window_ready = True
        cv2.imshow(WINDOW, canvas)
        if cv2.waitKey(0) & 0xFF in (ord("q"), 27):
            break


def run_stream(cap: cv2.VideoCapture, model, reader: PlateReader, store: PlateStore, screen: Screen,
               read_every: int = 2, sync: bool = False) -> None:
    voter = Voter()
    last_seen: dict[int, float] = {}
    top_lens: dict[int, int | None] = {}  # độ dài dòng trên của lần đọc gần nhất mỗi track, để hiển thị biển 2 dòng
    processed = 0

    def process(frame):
        """Phát hiện + đọc chữ một khung (chạy ở luồng nền). Trả [(box, nhãn, màu)] để vẽ."""
        nonlocal processed
        processed += 1
        now = time.time()
        h, w = frame.shape[:2]
        drawn = []
        for xyxy, tid, conf in model.track(frame):
            last_seen[tid] = now
            box = clamp_box(xyxy, w, h)
            if box is None:
                continue
            plate = voter.confirmed(tid)
            if plate is None and processed % read_every == 0:  # chưa chốt: đọc cách khung cho CPU kịp
                crop, text, top_len, ok = read_plate(frame, xyxy, reader)
                if ok:
                    top_lens[tid] = top_len
                    if voter.add(tid, text):
                        plate = text
                        if save_plate(store, screen, plate, top_len, crop, frame, conf):
                            print(f"{time.strftime('%H:%M:%S')}  {format_plate(plate, top_len)}  (đã lưu)")
            label = format_plate(plate, top_lens.get(tid)) if plate else "Đang đọc..."
            drawn.append((box, label, plate is not None))
        for tid in [t for t, seen in last_seen.items() if now - seen > config.TRACK_TIMEOUT_SECONDS]:
            voter.forget(tid)
            del last_seen[tid]
            top_lens.pop(tid, None)
        return drawn

    # Camera: nhận diện ở luồng nền để hình không đứng chờ cloud (~0.3–0.6 s/khung); khung vẽ là kết quả mới nhất.
    # Video file: chờ từng khung, nếu không file đọc rất nhanh sẽ chạy hết mà gần như không khung nào được xử lý.
    pool = ThreadPoolExecutor(max_workers=1)
    job, drawn = None, []
    fps, t_prev = 0.0, time.time()
    window_ready, last_error, error_until = False, "", 0.0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Hết video hoặc mất tín hiệu camera")
                break
            now = time.time()
            if job is None or job.done():
                if job is not None:
                    try:
                        drawn = job.result()
                    except Exception as e:  # mất mạng chốc lát khi dùng cloud: báo rồi thử lại ở khung sau, không tắt app
                        error_until = now + 3  # thanh trên báo "LỖI NHẬN DIỆN" thêm 3 s, không ghi "TRỰC TIẾP" khi đang hỏng
                        if str(e) != last_error:
                            print(f"⚠ Lỗi nhận diện, đang thử lại: {e}")
                            last_error = str(e)
                job = pool.submit(process, frame.copy())
                if sync:
                    drawn, job = job.result(), None
            fps = 0.9 * fps + 0.1 / max(now - t_prev, 1e-6)
            t_prev = now
            canvas = screen.render(frame, drawn, fps, state="error" if now < error_until else "live",
                                   info=f"Lưu tại: {config.OUTPUT_DIR}")
            if not window_ready:
                setup_window(WINDOW, canvas.shape[1], canvas.shape[0])
                window_ready = True
            cv2.imshow(WINDOW, canvas)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27) or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                break
            if key == ord("s"):
                path = os.path.join(config.OUTPUT_DIR, "frames", time.strftime("%Y%m%d_%H%M%S_manual.jpg"))
                imwrite(path, frame)
                print(f"Đã lưu {path}")
    finally:
        pool.shutdown(wait=True)  # chờ khung đang xử lý xong để không bỏ dở việc ghi CSV


def pick_camera() -> str:
    """Mở .exe không kèm --source: dò camera rồi hỏi chọn; Enter lấy camera cuối (thường là DroidCam)."""
    found = []
    for i in range(5):
        cap = cv2.VideoCapture(i, cv2.CAP_MSMF)
        if cap.isOpened():
            found.append(str(i))
        cap.release()
    if not found:
        raise SystemExit("Không tìm thấy camera nào. Cắm điện thoại, bấm Start trong DroidCam Client rồi mở lại app.")
    if len(found) == 1:
        return found[0]
    print(f"Tìm thấy camera: {', '.join(found)}   (thường 0 = webcam laptop, 1 = điện thoại qua DroidCam)")
    choice = input(f"Chọn số camera rồi Enter [{found[-1]}]: ").strip()
    return choice if choice in found else found[-1]


def main() -> None:
    ap = argparse.ArgumentParser(description="Nhận diện biển số xe bằng YOLO26")
    ap.add_argument("--source", default=None, help="số camera (0, 1...), file video, file ảnh hoặc thư mục ảnh; bỏ trống: hỏi chọn camera")
    ap.add_argument("--detector", choices=["local", "roboflow"], default="local",
                    help="local: models/plate.pt trên máy; roboflow: model trên cloud (cần ROBOFLOW_API_KEY)")
    ap.add_argument("--conf", type=float, default=config.CONF)
    ap.add_argument("--model", default=None, help="đường dẫn .pt (local) hoặc model id (roboflow)")
    args = ap.parse_args()
    config.CONF = args.conf
    if args.source is None:
        args.source = pick_camera()

    if args.detector == "roboflow":
        model = CloudDetector(args.model or config.ROBOFLOW_MODEL)
    else:
        model = LocalDetector(args.model or config.PLATE_MODEL)
    store = PlateStore(config.OUTPUT_DIR, config.DEDUPE_SECONDS)
    screen = Screen("Model: cloud (Roboflow)" if args.detector == "roboflow" else "Model: trên máy (YOLO26)")
    print("Đang nạp OCR...")
    reader = PlateReader()
    try:
        if os.path.isdir(args.source) or args.source.lower().endswith(IMAGE_EXTS):
            run_images(args.source, model, reader, store, screen)
        else:
            cap = open_source(args.source)
            try:
                # cloud: mỗi khung đã chờ mạng nên đọc chữ mọi khung luôn
                run_stream(cap, model, reader, store, screen, read_every=1 if args.detector == "roboflow" else 2,
                           sync=not args.source.isdigit())  # video file: xử lý mọi khung
            finally:
                cap.release()
    finally:
        cv2.destroyAllWindows()
    print(f"Kết quả lưu ở {os.path.abspath(store.csv_path)}")


if __name__ == "__main__":
    if not config.FROZEN:
        main()
    else:  # bản .exe: thoát bình thường thì tắt hẳn ngay (không để tiến trình ~1 GB RAM nằm chờ);
        # chỉ khi có lỗi mới giữ cửa sổ đen lại cho người dùng kịp đọc
        try:
            main()
        except SystemExit as e:
            if e.code not in (None, 0):
                print(e.code)
                input("\nNhấn Enter để đóng...")
        except Exception:
            import traceback

            traceback.print_exc()
            input("\nNhấn Enter để đóng...")
