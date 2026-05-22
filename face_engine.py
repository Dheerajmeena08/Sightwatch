"""
Face Engine — InsightFace (ArcFace backend)
Handles face detection, embedding, recognition, and DB management.

M1 Mac fixes:
- Forces onnxruntime-silicon (CoreML / CPU providers) for Apple Silicon
- Falls back gracefully to OpenCV Haar cascade if InsightFace fails
- Uses buffalo_sc (lightweight) with explicit provider ordering
"""

import numpy as np
import cv2
import json
import os
import platform
from datetime import datetime
from pathlib import Path

DB_PATH = Path("face_db")
DB_PATH.mkdir(exist_ok=True)
EMBEDDINGS_FILE = DB_PATH / "embeddings.json"
SNAPSHOTS_DIR = DB_PATH / "snapshots"
SNAPSHOTS_DIR.mkdir(exist_ok=True)

SIMILARITY_THRESHOLD = 0.45

# ── Detect Apple Silicon ─────────────────────────────────────────────
IS_APPLE_SILICON = (
    platform.system() == "Darwin" and platform.machine() == "arm64"
)

# ── InsightFace import ───────────────────────────────────────────────
INSIGHTFACE_AVAILABLE = False
try:
    import insightface
    from insightface.app import FaceAnalysis
    INSIGHTFACE_AVAILABLE = True
except ImportError:
    print("[FaceEngine] InsightFace not installed.")
    print("  M1 Mac install: pip install insightface onnxruntime-silicon")
    print("  Intel Mac/Linux: pip install insightface onnxruntime")


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    a = a / (np.linalg.norm(a) + 1e-8)
    b = b / (np.linalg.norm(b) + 1e-8)
    return float(np.dot(a, b))


class FaceEngine:
    def __init__(self):
        self.db: dict = {}
        self.app = None
        self.use_fallback = False
        self._haar = None
        self._load_db()
        self._init_model()

    def _init_model(self):
        if not INSIGHTFACE_AVAILABLE:
            print("[FaceEngine] InsightFace unavailable — using OpenCV fallback.")
            self._init_haar_fallback()
            return
        try:
            if IS_APPLE_SILICON:
                providers = ["CoreMLExecutionProvider", "CPUExecutionProvider"]
                print("[FaceEngine] Apple Silicon detected — using CoreML provider.")
            else:
                providers = ["CPUExecutionProvider"]

            self.app = FaceAnalysis(
                name="buffalo_sc",
                providers=providers,
                allowed_modules=["detection", "recognition"]
            )
            det_size = (320, 320) if IS_APPLE_SILICON else (640, 640)
            self.app.prepare(ctx_id=0, det_size=det_size)
            print(f"[FaceEngine] InsightFace loaded (buffalo_sc / ArcFace). det_size={det_size}")
        except Exception as e:
            print(f"[FaceEngine] InsightFace init failed: {e}")
            print("[FaceEngine] Falling back to OpenCV Haar cascade.")
            self.app = None
            self._init_haar_fallback()

    def _init_haar_fallback(self):
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        if os.path.exists(cascade_path):
            self._haar = cv2.CascadeClassifier(cascade_path)
            self.use_fallback = True
            print("[FaceEngine] OpenCV Haar cascade loaded (fallback — detection only, no recognition).")
        else:
            print("[FaceEngine] Haar cascade not found. Face detection disabled.")

    def _load_db(self):
        if EMBEDDINGS_FILE.exists():
            with open(EMBEDDINGS_FILE, "r") as f:
                raw = json.load(f)
            self.db = {
                name: {
                    "embedding": np.array(v["embedding"], dtype=np.float32),
                    "metadata": v.get("metadata", {})
                }
                for name, v in raw.items()
            }
            print(f"[FaceEngine] Loaded {len(self.db)} faces from DB.")

    def _save_db(self):
        raw = {
            name: {
                "embedding": v["embedding"].tolist(),
                "metadata": v["metadata"]
            }
            for name, v in self.db.items()
        }
        with open(EMBEDDINGS_FILE, "w") as f:
            json.dump(raw, f, indent=2)

    def add_face(self, name: str, frame_rgb: np.ndarray, metadata: dict = None) -> tuple[bool, str]:
        if self.app is None:
            if self.use_fallback:
                self.db[name] = {
                    "embedding": np.zeros(512, dtype=np.float32),
                    "metadata": {**(metadata or {}), "added": datetime.now().strftime("%Y-%m-%d"), "fallback": True}
                }
                self._save_db()
                return True, f"{name} added (⚠️ fallback mode — recognition limited, InsightFace not available)"
            return False, "Face engine not initialized. Check InsightFace / onnxruntime installation."

        faces = self.app.get(frame_rgb)
        if not faces:
            return False, "No face detected. Please use a clear, front-facing photo."
        if len(faces) > 1:
            return False, f"{len(faces)} faces detected. Please upload a photo with only one person."

        face = faces[0]
        embedding = face.normed_embedding

        snap_path = SNAPSHOTS_DIR / f"{name.replace(' ', '_')}.jpg"
        bbox = face.bbox.astype(int)
        x1, y1, x2, y2 = max(0, bbox[0]), max(0, bbox[1]), bbox[2], bbox[3]
        face_crop = frame_rgb[y1:y2, x1:x2]
        if face_crop.size > 0:
            cv2.imwrite(str(snap_path), cv2.cvtColor(face_crop, cv2.COLOR_RGB2BGR))

        self.db[name] = {
            "embedding": embedding,
            "metadata": {
                **(metadata or {}),
                "added": datetime.now().strftime("%Y-%m-%d"),
                "snapshot": str(snap_path)
            }
        }
        self._save_db()
        return True, f"{name} enrolled successfully."

    def recognize(self, frame_rgb: np.ndarray) -> tuple[np.ndarray, list]:
        results = []

        if self.app is not None:
            try:
                faces = self.app.get(frame_rgb)
            except Exception as e:
                print(f"[FaceEngine] recognize error: {e}")
                faces = []

            for face in faces:
                embedding = face.normed_embedding
                bbox = face.bbox.astype(int)
                x1, y1, x2, y2 = max(0, bbox[0]), max(0, bbox[1]), bbox[2], bbox[3]
                name, confidence = self._match(embedding)
                color = (93, 206, 160) if name != "Unknown" else (224, 85, 85)
                cv2.rectangle(frame_rgb, (x1, y1), (x2, y2), color, 2)
                label = f"{name} {confidence:.0%}" if name != "Unknown" else "Unknown"
                label_bg_y = max(y1 - 25, 0)
                cv2.rectangle(frame_rgb, (x1, label_bg_y), (x1 + len(label) * 9, y1), color, -1)
                cv2.putText(frame_rgb, label, (x1 + 4, y1 - 6),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (10, 20, 15), 1, cv2.LINE_AA)
                results.append((name, confidence, (x1, y1, x2, y2), embedding))
            return frame_rgb, results

        # Haar cascade fallback
        if self.use_fallback and self._haar is not None:
            gray = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2GRAY)
            faces_rect = self._haar.detectMultiScale(
                gray, scaleFactor=1.1, minNeighbors=6,
                minSize=(60, 60), flags=cv2.CASCADE_SCALE_IMAGE
            )
            for (x, y, w, h) in faces_rect:
                x1, y1, x2, y2 = x, y, x + w, y + h
                color = (224, 85, 85)
                cv2.rectangle(frame_rgb, (x1, y1), (x2, y2), color, 2)
                label = "Face (no recognition)"
                cv2.rectangle(frame_rgb, (x1, max(y1 - 25, 0)), (x1 + len(label) * 9, y1), color, -1)
                cv2.putText(frame_rgb, label, (x1 + 4, y1 - 6),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (10, 20, 15), 1, cv2.LINE_AA)
                results.append(("Unknown", 0.0, (x1, y1, x2, y2), None))

        return frame_rgb, results

    def _match(self, embedding: np.ndarray) -> tuple[str, float]:
        if embedding is None:
            return "Unknown", 0.0
        best_name = "Unknown"
        best_score = -1.0
        for name, entry in self.db.items():
            db_emb = entry["embedding"]
            if np.all(db_emb == 0):
                continue
            score = cosine_similarity(embedding, db_emb)
            if score > best_score:
                best_score = score
                best_name = name
        if best_score >= SIMILARITY_THRESHOLD:
            return best_name, best_score
        return "Unknown", best_score

    def list_faces(self) -> list[dict]:
        return [
            {"name": name, **entry["metadata"]}
            for name, entry in self.db.items()
        ]

    def remove_face(self, name: str):
        if name in self.db:
            snap = self.db[name]["metadata"].get("snapshot")
            if snap and os.path.exists(snap):
                os.remove(snap)
            del self.db[name]
            self._save_db()

    @property
    def engine_status(self) -> str:
        if self.app is not None:
            suffix = " — CoreML (Apple Silicon)" if IS_APPLE_SILICON else ""
            return f"✅ InsightFace (ArcFace){suffix}"
        elif self.use_fallback:
            return "⚠️ OpenCV Haar cascade (fallback — detection only, no recognition)"
        else:
            return "❌ No face engine available"
