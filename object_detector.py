"""
object_detector.py — YOLOv8 general object detection

M1 Mac fixes:
- Lowered confidence threshold for better person detection
- Person boxes now drawn (previously skipped, causing missed human detections)
- Added MPS (Metal) device support for Apple Silicon GPU acceleration
"""

import numpy as np
import cv2
import platform

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False
    print("[ObjectDetector] ultralytics not installed. Run: pip install ultralytics")

YOLO_MODEL = "yolov8n.pt"
CONFIDENCE = 0.35         # Lowered from 0.45 — better recall for person detection

IS_APPLE_SILICON = (
    platform.system() == "Darwin" and platform.machine() == "arm64"
)

# Color palette: person gets a distinct color, objects get another
PERSON_COLOR = (255, 165, 0)     # orange for humans
OBJECT_COLOR = (127, 119, 221)   # purple for objects


class ObjectDetector:
    def __init__(self):
        self.model = None
        if YOLO_AVAILABLE:
            try:
                self.model = YOLO(YOLO_MODEL)
                # Use MPS (Metal) on Apple Silicon for faster inference
                if IS_APPLE_SILICON:
                    self.device = "mps"
                    print("[ObjectDetector] YOLOv8 loaded — using MPS (Apple Silicon GPU).")
                else:
                    self.device = "cpu"
                    print(f"[ObjectDetector] YOLOv8 loaded ({YOLO_MODEL}).")
            except Exception as e:
                print(f"[ObjectDetector] YOLO load failed: {e}")

    def detect(self, frame_rgb: np.ndarray) -> tuple[np.ndarray, list]:
        """Run YOLO detection. Returns annotated frame and list of (label, confidence, bbox)."""
        if self.model is None:
            return frame_rgb, []

        try:
            results = self.model(frame_rgb, conf=CONFIDENCE, verbose=False, device=self.device)
        except Exception:
            # Fallback to CPU if MPS fails (can happen on some macOS versions)
            try:
                results = self.model(frame_rgb, conf=CONFIDENCE, verbose=False, device="cpu")
            except Exception as e:
                print(f"[ObjectDetector] Detection failed: {e}")
                return frame_rgb, []

        detections = []
        for r in results:
            for box in r.boxes:
                cls_id = int(box.cls[0])
                label = self.model.names[cls_id]
                conf = float(box.conf[0])
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                detections.append((label, conf, (x1, y1, x2, y2)))

                # Draw ALL detections including person
                # (face_engine will overlay a face box on top of the person box if face is found)
                if label == "person":
                    color = PERSON_COLOR
                    tag = f"person {conf:.0%}"
                    cv2.rectangle(frame_rgb, (x1, y1), (x2, y2), color, 2)
                    cv2.rectangle(frame_rgb, (x1, max(y1 - 22, 0)), (x1 + len(tag) * 9, y1), color, -1)
                    cv2.putText(frame_rgb, tag, (x1 + 4, y1 - 5),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
                else:
                    color = OBJECT_COLOR
                    tag = f"{label} {conf:.0%}"
                    cv2.rectangle(frame_rgb, (x1, y1), (x2, y2), color, 2)
                    cv2.rectangle(frame_rgb, (x1, max(y1 - 22, 0)), (x1 + len(tag) * 9, y1), color, -1)
                    cv2.putText(frame_rgb, tag, (x1 + 4, y1 - 5),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (38, 33, 92), 1, cv2.LINE_AA)

        return frame_rgb, detections
