"""Huấn luyện YOLO26n phát hiện biển số. Chạy trên Google Colab (GPU T4), xem README.md.

python train_plate.py --data /content/dataset/data.yaml
"""
import argparse

from ultralytics import YOLO

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True, help="data.yaml của dataset (định dạng YOLO, 1 class plate)")
ap.add_argument("--epochs", type=int, default=60)
args = ap.parse_args()

model = YOLO("yolo26n.pt")
model.train(data=args.data, epochs=args.epochs, imgsz=640, batch=32, patience=15)
metrics = model.val()
print(f"mAP50 = {metrics.box.map50:.3f}  (cần >= 0.90; thấp hơn thì tăng epochs hoặc thêm ảnh)")
print("Tải file runs/detect/train/weights/best.pt về, đặt thành models/plate.pt")
