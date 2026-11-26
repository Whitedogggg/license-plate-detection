# Đóng gói app thành thư mục dist/BienSo (chứa BienSo.exe). Chạy: .venv\Scripts\pyinstaller BienSo.spec --noconfirm
# Kiểu thư mục (onedir) thay vì 1 file .exe: PyTorch nặng ~1 GB, kiểu 1 file phải giải nén mỗi lần mở (30–60 s).
import os

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

easyocr_models = os.path.expanduser("~/.EasyOCR/model")  # 2 file model EasyOCR đã tải sẵn trên máy dev
datas = [
    ("models/plate.pt", "models"),
    (os.path.join(easyocr_models, "craft_mlt_25k.pth"), "easyocr_models"),
    (os.path.join(easyocr_models, "english_g2.pth"), "easyocr_models"),
]
datas += collect_data_files("ultralytics")  # file cấu hình .yaml, trong đó có bytetrack.yaml dùng cho model.track
datas += collect_data_files("easyocr")

import glob

import torchvision

# torchvision mới đặt tên phần mở rộng C là _C_stable.pyd / image_stable.pyd; hook của PyInstaller chưa biết tên này
# nên bỏ sót, khiến .exe lỗi "operator torchvision::nms does not exist" lúc import easyocr (gặp 2026-11-26).
tv_binaries = [(p, "torchvision") for p in glob.glob(os.path.join(os.path.dirname(torchvision.__file__), "*.pyd"))]

a = Analysis(
    ["app.py"],
    # torch_cpu.dll cần VCRUNTIME140_THREADS.dll (Visual C++ Runtime bản mới); PyInstaller không chép DLL trong
    # System32, máy chưa cài VC++ Redist mới sẽ báo thiếu DLL. Microsoft cho phép phân phối kèm file runtime này.
    binaries=tv_binaries + [(os.path.join(os.environ["SystemRoot"], "System32", "vcruntime140_threads.dll"), ".")],
    datas=datas,
    hiddenimports=collect_submodules("ultralytics") + ["lap"],
    # chế độ cloud cần API key riêng nên bản chia sẻ bỏ ra cho nhẹ (code chỉ import khi chạy --detector roboflow)
    excludes=["inference_sdk", "supervision", "roboflow", "tensorboard", "IPython", "jupyter", "notebook"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="BienSo", console=True)
coll = COLLECT(exe, a.binaries, a.datas, name="BienSo")

# hướng dẫn + ảnh mẫu để cạnh BienSo.exe (không vào _internal) cho người nhận dễ thấy
import shutil

out = os.path.join(DISTPATH, "BienSo")
shutil.copy("DOC_TRUOC.txt", out)
shutil.copytree("samples", os.path.join(out, "samples"), dirs_exist_ok=True)
