"""Phát hiện biển số bằng model trên Roboflow Serverless (không cần models/plate.pt).

API key đọc từ biến môi trường ROBOFLOW_API_KEY, gửi qua header Authorization: Bearer.
"""
import os

ROBOFLOW_API_URL = "https://serverless.roboflow.com"

Box = tuple[tuple[float, float, float, float], float]  # ((x1, y1, x2, y2), conf)


def predictions_to_boxes(result: dict, min_conf: float) -> list[Box]:
    """JSON Roboflow (x, y là tâm) -> [((x1, y1, x2, y2), conf)], bỏ box dưới min_conf."""
    boxes = []
    for p in result.get("predictions", []):
        if p["confidence"] < min_conf:
            continue
        hw, hh = p["width"] / 2, p["height"] / 2
        boxes.append(((p["x"] - hw, p["y"] - hh, p["x"] + hw, p["y"] + hh), p["confidence"]))
    return boxes


class RoboflowDetector:
    def __init__(self, model_id: str, conf: float):
        api_key = os.environ.get("ROBOFLOW_API_KEY")
        if not api_key:
            raise SystemExit(
                "Chưa đặt biến môi trường ROBOFLOW_API_KEY. "
                "PowerShell: $env:ROBOFLOW_API_KEY = \"<key>\"  (hoặc setx ROBOFLOW_API_KEY \"<key>\" rồi mở terminal mới)"
            )
        from inference_sdk import InferenceConfiguration, InferenceHTTPClient

        self.model_id = model_id
        self.conf = conf
        self.client = InferenceHTTPClient(api_url=ROBOFLOW_API_URL, api_key=api_key).configure(
            InferenceConfiguration(api_key_transport="header", confidence_threshold=conf)
        )

    def detect(self, frame) -> list[Box]:
        """frame là ảnh BGR của OpenCV."""
        return predictions_to_boxes(self.client.infer(frame, model_id=self.model_id), self.conf)
