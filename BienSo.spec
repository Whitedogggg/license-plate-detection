# Đóng gói app thành MỘT file dist/BienSo/BienSo.exe (kèm hướng dẫn, ảnh mẫu, 2 file .bat bấm đúp).
# Chạy: .venv\Scripts\pyinstaller BienSo.spec --noconfirm
# Kiểu 1 file (onefile) cho gọn khi chia sẻ; đổi lại mỗi lần mở phải giải nén PyTorch (~1 GB) ra thư mục tạm nên
# khởi động chậm hơn kiểu thư mục (onedir) khoảng 30–60 s. Muốn mở nhanh hơn thì quay lại onedir (xem git log file này).
import glob
import os
import shutil

import torchvision
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [("models/plate.pt", "models"), ("models/chars.pt", "models")]  # tìm biển + đọc ký tự
datas += collect_data_files("ultralytics")  # file cấu hình .yaml, trong đó có bytetrack.yaml dùng cho model.track

# torchvision mới đặt tên phần mở rộng C là _C_stable.pyd / image_stable.pyd; hook của PyInstaller chưa biết tên này
# nên bỏ sót, khiến .exe lỗi "operator torchvision::nms does not exist" (gặp 2026-11-26; ultralytics vẫn cần torchvision).
tv_binaries = [(p, "torchvision") for p in glob.glob(os.path.join(os.path.dirname(torchvision.__file__), "*.pyd"))]

a = Analysis(
    ["app.py"],
    # torch_cpu.dll cần VCRUNTIME140_THREADS.dll (Visual C++ Runtime bản mới); PyInstaller không chép DLL trong
    # System32, máy chưa cài VC++ Redist mới sẽ báo thiếu DLL. Microsoft cho phép phân phối kèm file runtime này.
    binaries=tv_binaries + [(os.path.join(os.environ["SystemRoot"], "System32", "vcruntime140_threads.dll"), ".")],
    datas=datas,
    # web.py và speedlink.py chỉ được import trong main() khi có --web / --serial: khai báo rõ cho chắc
    hiddenimports=collect_submodules("ultralytics") + ["lap", "web", "speedlink", "demo_data", "serial", "openpyxl"],
    # chế độ cloud cần API key riêng nên bản chia sẻ bỏ ra cho nhẹ (code chỉ import khi chạy --detector roboflow)
    # polars (~49 MB) ultralytics chỉ dùng khi huấn luyện / vẽ biểu đồ / benchmark (import nằm trong hàm); đo 2026-12-06:
    # chặn polars rồi chạy nhận diện + ByteTrack trên 5 ảnh mẫu vẫn đọc đúng 5/5
    excludes=["inference_sdk", "supervision", "roboflow", "tensorboard", "IPython", "jupyter", "notebook", "polars"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="BienSo", console=True, upx=False)

# hướng dẫn + ảnh mẫu + file .bat để cạnh BienSo.exe cho người nhận dễ thấy
out = os.path.join(DISTPATH, "BienSo")
os.makedirs(out, exist_ok=True)
shutil.move(os.path.join(DISTPATH, "BienSo.exe"), os.path.join(out, "BienSo.exe"))
shutil.copy("DOC_TRUOC.txt", out)
for bat in glob.glob(os.path.join("phat_hanh", "*.bat")):
    shutil.copy(bat, out)
shutil.copytree("samples", os.path.join(out, "samples"), dirs_exist_ok=True)
