"""Nhận diện biển số từ camera (laptop, điện thoại qua DroidCam, webcam USB rời), video hoặc thư mục ảnh.

Chạy:  python app.py                    (hiện danh sách camera để chọn)
       python app.py --source usb       (chọn camera theo một phần tên: usb, droid, integrated...)
       python app.py --source samples/  (thư mục ảnh, phím bất kỳ để sang ảnh kế)
       python app.py --serial COM5 --limit 20  (bắn tốc độ: lưu mọi xe kèm tốc độ, gửi biển xe vi phạm lên LCD)
       python app.py --web              (trang web tra cứu vi phạm: http://localhost:8000)
Phím:  q / Esc thoát, s lưu tay ảnh toàn khung, v giả một lần vi phạm (khi --serial).
"""
import argparse
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

import config
from ocr import CharReader, clamp_box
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
        # webcam USB 2.0 ở 720p không nén chỉ ~10 hình/giây; MJPG cho 30. Đo 2026-11-26: camera laptop + DroidCam không ảnh hưởng
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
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


def read_plate(frame, xyxy, reader: CharReader):
    """Cắt vùng biển (nới OCR_PAD cho đủ ký tự sát mép) và đọc chữ. Trả (crop, chữ, top_len, hợp_lệ)."""
    h, w = frame.shape[:2]
    cb = clamp_box(xyxy, w, h, pad=config.OCR_PAD)
    crop = frame[cb[1]:cb[3], cb[0]:cb[2]]
    text, top_len = reader.read(crop)
    return crop, text, top_len, is_valid(text, top_len)


def save_plate(store: PlateStore, screen: Screen, plate: str, top_len, crop, frame, conf: float, kmh=None,
               limit=None, violation=None) -> bool:
    """Lưu (CSV + CSDL + Excel + ảnh) và hiện lên cột "Biển số mới nhất"; False nếu trùng hoặc không ghi được.
    violation: True/False khi có đo tốc độ (--serial), None khi không."""
    if not store.save(plate, crop, frame, conf, top_len=top_len, speed_kmh=kmh, limit_kmh=limit, violation=violation):
        return False
    screen.add_saved(crop, format_plate(plate, top_len), conf, kmh=kmh, violation=violation)
    return True


def run_images(folder: str, model, reader: CharReader, store: PlateStore, screen: Screen) -> None:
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


def run_stream(cap: cv2.VideoCapture, model, reader: CharReader, store: PlateStore, screen: Screen,
               read_every: int = 2, sync: bool = False, camera: str = "", link=None) -> None:
    """link (SpeedLink, khi --serial): lưu mọi xe đọc được biển kèm tốc độ rồi gửi trả về STM32 lên LCD 1602.
    Xe vi phạm lưu và gửi XVP ngay khi được chọn; xe không vi phạm lưu và gửi KVP khi rời khỏi hình (hoặc thoát)."""
    voter = Voter()
    last_seen: dict[int, float] = {}
    top_lens: dict[int, int | None] = {}  # độ dài dòng trên của lần đọc gần nhất mỗi track, để hiển thị biển 2 dòng
    shots: dict[int, tuple] = {}  # --serial: ảnh lúc chốt biển của mỗi track, chờ biết vi phạm hay không mới lưu
    pass_kmh: dict[int, float] = {}  # --serial: tốc độ lớn nhất KHÔNG vượt ngưỡng đo được khi xe còn trên hình
    done: set[int] = set()  # --serial: track đã lưu (vi phạm), không lưu thêm lượt "không vi phạm"
    failed_viol: dict[int, float] = {}  # --serial: lưu vi phạm bị lỗi -> khi xe rời hình thử lại, không hạ cấp
    processed = 0

    def save_logged(shot_info: tuple, kmh, violation: bool) -> bool:
        plate, top_len, crop, shot, conf = shot_info
        shown = format_plate(plate, top_len)
        dup = store.recently_saved(plate, violation)
        saved = save_plate(store, screen, plate, top_len, crop, shot, conf, kmh, link.limit, violation)
        note = "đã lưu" if saved else "biển này đã lưu trong 30 s trước" if dup else "CHƯA LƯU ĐƯỢC, xem ⚠ ở trên"
        speed = "-- km/h" if kmh is None else f"{kmh:.0f} km/h"
        print(f"{time.strftime('%H:%M:%S')}  {shown}  {'VI PHẠM' if violation else 'không vi phạm'} {speed}  ({note})")
        return saved

    def handle_violation(picked) -> None:
        best, kmh = picked
        if best is None:
            print(f"{time.strftime('%H:%M:%S')}  VI PHẠM {kmh:.0f} km/h nhưng không đọc được biển")
            link.send_plate("Khong doc", kmh, violation=True)
            return
        tid = best[2]
        if tid in done:  # cùng xe, lần đo vượt ngưỡng tiếp theo (cách ~0,84 s): đã lưu và LCD đang hiện biển
            return
        plate, top_len = shots[tid][:2]
        link.send_plate(format_plate(plate, top_len), kmh, violation=True)  # gửi LCD trước: lưu có lỗi LCD vẫn hiện
        try:
            save_logged(shots[tid], kmh, True)
            done.add(tid)  # chỉ khi lưu được: lỗi thì lần đo vượt ngưỡng sau (~0,84 s) của cùng xe thử lưu lại
        except Exception as e:
            failed_viol[tid] = max(kmh, failed_viol.get(tid, 0.0))
            print(f"⚠ LỖI LƯU vi phạm {format_plate(plate, top_len)} {kmh:.0f} km/h: {e} (sẽ thử lại khi xe rời hình)")

    def save_leaving(shot_info: tuple, kmh, viol_kmh) -> None:
        """Xe rời hình (hoặc thoát app) mà chưa lưu: vi phạm từng lưu lỗi thì lưu lại là VI PHẠM, không thì lượt thường."""
        if viol_kmh is None:
            return save_pass(shot_info, kmh)
        try:
            save_logged(shot_info, viol_kmh, True)
        except Exception as e:
            print(f"⚠ LỖI LƯU vi phạm {format_plate(shot_info[0], shot_info[1])} {viol_kmh:.0f} km/h lần 2: {e}. "
                  "Lượt vi phạm này CHƯA được lưu.")

    def save_pass(shot_info: tuple, kmh) -> None:
        """Xe rời hình mà chưa bị bắt vi phạm: lưu lượt "không vi phạm" rồi gửi về STM32 lên LCD."""
        if store.recently_saved(shot_info[0], True):  # tracker đổi ID của xe vừa bị lưu vi phạm: không lưu thêm
            return
        shown = format_plate(shot_info[0], shot_info[1])
        try:  # laser chưa đo được xe này lần nào: ghi "Không đo", không khẳng định là "Không vi phạm"
            save_logged(shot_info, kmh, None if kmh is None else False)
            link.send_plate(shown, kmh, violation=False)
        except Exception as e:  # lỗi ghi đĩa/CSDL: báo, không làm hỏng khung đang xử lý hay việc thoát app
            print(f"⚠ Không lưu được lượt xe {shown}: {e}")

    def process(frame):
        """Phát hiện + đọc chữ một khung (chạy ở luồng nền). Trả [(box, nhãn, màu)] để vẽ."""
        nonlocal processed
        processed += 1
        now = time.time()
        h, w = frame.shape[:2]
        drawn, candidates = [], []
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
                        if link is not None:
                            shots[tid] = (plate, top_len, crop, frame, conf)
                        elif save_plate(store, screen, plate, top_len, crop, frame, conf):
                            print(f"{time.strftime('%H:%M:%S')}  {format_plate(plate, top_len)}  (đã lưu)")
            # mọi xe đang thấy: khung to nhất là xe gần nhất (xe tia laser đang chiếu); chưa đọc xong biển thì chờ
            candidates.append(((box[2] - box[0]) * (box[3] - box[1]), tid in shots, tid))
            label = format_plate(plate, top_lens.get(tid)) if plate else "Đang đọc..."
            drawn.append((box, label, plate is not None))
        if link is not None:
            # laser chỉ đo xe gần nhất (khung to nhất); số đo vượt ngưỡng thuộc về lượt vi phạm (matcher chọn)
            kmh = link.kmh  # đọc 1 lần: luồng đọc cổng COM có thể đổi giá trị giữa chừng
            # 0 cm/s = STM32 không thấy vật hoặc vật đứng yên: không phải tốc độ của xe
            if candidates and kmh is not None and 0 < kmh <= link.limit:
                nearest = max(candidates)[2]
                pass_kmh[nearest] = max(pass_kmh.get(nearest, 0.0), kmh)
            if picked := link.pick(candidates, now):
                handle_violation(picked)
        for tid in [t for t, seen in last_seen.items() if now - seen > config.TRACK_TIMEOUT_SECONDS]:
            # dọn track trước rồi mới lưu: lưu lỗi (đầy đĩa...) không làm kẹt track và lưu lặp ở mọi khung sau
            shot, kmh, saved = shots.pop(tid, None), pass_kmh.pop(tid, None), tid in done
            viol_kmh = failed_viol.pop(tid, None)
            voter.forget(tid)
            del last_seen[tid]
            top_lens.pop(tid, None)
            done.discard(tid)
            if link is not None and shot is not None and not saved:
                save_leaving(shot, kmh, viol_kmh)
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
                        last_error = ""  # hết lỗi: lần sau lỗi giống hệt vẫn được báo lại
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
            speed = None
            if link is not None:
                if not link.connected:
                    speed = ("MẤT KẾT NỐI STM32", "error")
                elif link.kmh is None:
                    speed = (f"-- km/h  (ngưỡng {link.limit:g})", "idle")
                elif link.kmh > link.limit:
                    speed = (f"VƯỢT {link.kmh:.0f} km/h  (ngưỡng {link.limit:g})", "bad")
                else:
                    speed = (f"{link.kmh:.0f} km/h  (ngưỡng {link.limit:g})", "ok")
            canvas = screen.render(frame, drawn, fps, state="error" if now < error_until else "live",
                                   info=(f"Camera: {camera}   ·   " if camera else "") + f"Lưu tại: {config.OUTPUT_DIR}",
                                   speed=speed)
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
            if key == ord("v") and link is not None:  # giả một lần vi phạm để thử khi chưa cắm phần cứng
                link.report(link.limit + 5, time.time())
    finally:
        pool.shutdown(wait=True)  # chờ khung đang xử lý xong để không bỏ dở việc ghi CSV
        if link is not None:  # thoát app khi xe còn trên hình: vẫn lưu lượt "không vi phạm" của các xe đó
            for tid, shot in shots.items():
                if tid not in done:
                    save_leaving(shot, pass_kmh.get(tid), failed_viol.get(tid))


# Camera theo đúng thứ tự chỉ số OpenCV MSMF (đo 2026-11-26: thứ tự này đổi giữa các lần cắm, lúc 0 là camera
# laptop, lúc 0 là DroidCam — nên phải hiện tên chứ không đoán theo số). Mỗi dòng: "tên|vị trí lắp" (Front/Back
# với camera gắn sẵn trên máy, trống với webcam cắm ngoài và camera ảo như DroidCam).
_LIST_CAMERAS_PS = (
    "Add-Type -AssemblyName System.Runtime.WindowsRuntime;"
    "$null = [Windows.Devices.Enumeration.DeviceInformation, Windows.Devices.Enumeration, ContentType=WindowsRuntime];"
    "$m = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and "
    "$_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0];"
    "$op = [Windows.Devices.Enumeration.DeviceInformation]::FindAllAsync("
    "[Windows.Devices.Enumeration.DeviceClass]::VideoCapture);"
    "$t = $m.MakeGenericMethod([Windows.Devices.Enumeration.DeviceInformationCollection]).Invoke($null, @($op));"
    "$t.Wait(); [Console]::OutputEncoding = [Text.Encoding]::UTF8;"
    "$t.Result | ForEach-Object { $_.Name + '|' + $(if ($_.EnclosureLocation) { $_.EnclosureLocation.Panel } else { '' }) }"
)
# đường dẫn đầy đủ: không chạy nhầm một powershell.exe nào đó đặt cạnh BienSo.exe
_POWERSHELL = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")


def list_cameras() -> list[tuple[str, bool]]:
    """[(tên, gắn sẵn trên máy?)] cùng thứ tự chỉ số MSMF; [] nếu không lấy được (máy chặn PowerShell...)."""
    try:
        r = subprocess.run([_POWERSHELL, "-NoProfile", "-Command", _LIST_CAMERAS_PS], capture_output=True, text=True,
                           encoding="utf-8-sig", timeout=10, stdin=subprocess.DEVNULL,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return []
    if r.returncode != 0:
        return []
    cams = []
    for line in r.stdout.splitlines():
        name, _, panel = line.strip().partition("|")
        if name:
            cams.append((name, bool(panel)))
    return cams


def camera_kind(name: str, built_in: bool) -> str:
    if "droidcam" in name.lower():
        return "điện thoại"
    # vị trí lắp do Windows báo là chắc nhất: laptop HP/Lenovo hay đặt tên camera gắn sẵn giống webcam rời
    if built_in or any(k in name.lower() for k in ("integrated", "built-in")):
        return "camera laptop"
    return "camera rời (USB)"


def resolve_camera(text: str, cams: list[tuple[str, bool]]) -> str | None:
    """Số -> giữ nguyên; chữ -> chỉ số camera đầu tiên có tên chứa chữ đó (không phân biệt hoa thường)."""
    if text.isdigit():
        return text
    return next((str(i) for i, (n, _) in enumerate(cams) if text.lower() in n.lower()), None)


def pick_camera(cams: list[tuple[str, bool]]) -> str:
    """Mở app không kèm --source: dò camera, hiện tên + loại rồi hỏi chọn.
    Enter: ưu tiên camera rời -> điện thoại -> laptop (cắm thêm camera thường là muốn dùng nó)."""
    found = []
    for i in range(5):
        cap = cv2.VideoCapture(i, cv2.CAP_MSMF)
        if cap.isOpened():
            found.append(str(i))
        cap.release()
    if not found:
        raise SystemExit("Không tìm thấy camera nào. Cắm webcam, hoặc bấm Start trong DroidCam Client, rồi mở lại app.")
    if len(found) == 1:
        return found[0]
    kind = {i: camera_kind(*cams[int(i)]) for i in found if int(i) < len(cams)}
    rank = ["camera rời (USB)", "điện thoại", "camera laptop"]
    default = min(found, key=lambda i: rank.index(kind[i]) if i in kind else len(rank))
    print("Tìm thấy camera:")
    for i in found:
        print(f"   {i}: {cams[int(i)][0] + '  (' + kind[i] + ')' if i in kind else 'camera số ' + i}")
    choice = input(f"Gõ số camera rồi Enter (chỉ Enter = {default}): ").strip()
    return choice if choice in found else default


def resolve_source(source: str | None, cams: list[tuple[str, bool]]) -> tuple[str, str]:
    """--source -> (giá trị cho open_source/run_images, tên camera để hiện; "" nếu không phải camera).

    Chữ chỉ được hiểu là tên camera khi không có ".", "/", "\" — gõ sai tên file video vẫn báo "không mở được video".
    """
    if source is None:
        source = pick_camera(cams)
    elif not source.isdigit():
        if any(c in source for c in "./\\"):
            return source, ""
        idx = resolve_camera(source, cams)
        if idx is None:
            have = ", ".join(n for n, _ in cams) or "(không lấy được tên)"
            raise SystemExit(f"Không thấy camera có tên chứa '{source}'. Camera đang có: {have}")
        source = idx
    return source, (cams[int(source)][0] if int(source) < len(cams) else "")


def main() -> None:
    ap = argparse.ArgumentParser(description="Nhận diện biển số xe bằng YOLO26")
    ap.add_argument("--source", default=None,
                    help="số camera (0, 1...), một phần tên camera (usb, droid, integrated), file video, file ảnh "
                         "hoặc thư mục ảnh; bỏ trống: hiện danh sách camera để chọn")
    ap.add_argument("--detector", choices=["local", "roboflow"], default="local",
                    help="local: models/plate.pt trên máy; roboflow: model trên cloud (cần ROBOFLOW_API_KEY)")
    ap.add_argument("--conf", type=float, default=config.CONF)
    ap.add_argument("--model", default=None, help="đường dẫn .pt (local) hoặc model id (roboflow)")
    ap.add_argument("--serial", default=None,
                    help="cổng COM nối STM32 bộ đo tốc độ (vd. COM5): lưu mọi xe kèm tốc độ, xe chạy quá --limit là vi phạm")
    ap.add_argument("--baud", type=int, default=config.SERIAL_BAUD)
    ap.add_argument("--limit", type=float, default=config.SPEED_LIMIT_KMH, help="ngưỡng tốc độ, km/h")
    ap.add_argument("--web", action="store_true", help="mở trang web tra cứu vi phạm (http://localhost:8000)")
    ap.add_argument("--demo", action="store_true",
                    help="cùng --web: dùng dữ liệu mẫu trong output_demo/ (11 biển, có vi phạm) để thử trang tra cứu")
    args = ap.parse_args()
    if args.demo and not args.web:
        ap.error("--demo chỉ dùng cùng --web (vd. python app.py --web --demo)")
    if args.web:
        from web import serve

        out_dir = config.OUTPUT_DIR
        if args.demo:
            from demo_data import DEMO_DIR, seed_demo

            out_dir = DEMO_DIR
            if n := seed_demo():
                print(f"Đã tạo {n} lượt xe mẫu trong {DEMO_DIR}")
        serve(out_dir, config.WEB_PORT, demo=args.demo)
        return
    config.CONF = args.conf
    is_path = args.source is not None and os.path.exists(args.source)
    args.source, camera = resolve_source(args.source, [] if is_path else list_cameras())

    if args.detector == "roboflow":
        model = CloudDetector(args.model or config.ROBOFLOW_MODEL)
    else:
        model = LocalDetector(args.model or config.PLATE_MODEL)
    store = PlateStore(config.OUTPUT_DIR, config.DEDUPE_SECONDS)
    screen = Screen("Model: cloud (Roboflow)" if args.detector == "roboflow" else "Model: trên máy (YOLO26)")
    if not os.path.isfile(config.CHAR_MODEL):
        raise SystemExit(f"Chưa có model đọc chữ {config.CHAR_MODEL}. Xem HUONG_DAN.md mục 8.6, hoặc tải lại dự án.")
    reader = CharReader(config.CHAR_MODEL)
    is_images = os.path.isdir(args.source) or args.source.lower().endswith(IMAGE_EXTS)
    if args.serial and is_images:
        raise SystemExit("--serial cần camera hoặc video, không dùng với ảnh")
    link = None
    if args.serial:
        print("Bắt đầu thử kết nối  STM32 ..........")
        try:  # chỉ cần pyserial khi bắn tốc độ: máy cài theo requirements cũ vẫn chạy được chế độ thường
            from speedlink import SpeedLink
        except ImportError:
            raise SystemExit("Thiếu thư viện pyserial. Chạy: .venv\\Scripts\\python -m pip install pyserial")
        link = SpeedLink(args.serial, args.baud, args.limit, config.VIOLATION_WAIT_SECONDS)
        print(f"Đã nối STM32 ở {args.serial}: xe chạy quá {args.limit:g} km/h là vi phạm (phím v: giả vi phạm)")
    try:
        if is_images:
            run_images(args.source, model, reader, store, screen)
        else:
            cap = open_source(args.source)
            try:
                # cloud: mỗi khung đã chờ mạng nên đọc chữ mọi khung luôn
                run_stream(cap, model, reader, store, screen, read_every=1 if args.detector == "roboflow" else 2,
                           sync=not args.source.isdigit(), camera=camera, link=link)  # video file: xử lý mọi khung
            finally:
                cap.release()
    finally:
        cv2.destroyAllWindows()
        if link:
            link.close()
    print(f"Kết quả lưu ở {os.path.abspath(store.csv_path)}")


if __name__ == "__main__":
    # đầu ra bị chuyển vào file/ống (vd. BienSo.exe --web > log.txt) dùng bảng mã cp1252: chữ có dấu không in được
    # thì thay bằng "?" chứ không làm sập app (đo 2026-12-06: --web sập ngay ở dòng print đầu tiên)
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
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
