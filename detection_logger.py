"""
detection_logger.py — CSV-based detection logging
"""

import pandas as pd
from pathlib import Path
from datetime import datetime

LOG_FILE = Path("logs/detections.csv")
LOG_FILE.parent.mkdir(exist_ok=True)

COLUMNS = ["timestamp", "type", "name", "confidence", "flat", "phone", "value", "sightings", "objects", "time"]


class DetectionLogger:
    def __init__(self):
        if not LOG_FILE.exists():
            pd.DataFrame(columns=COLUMNS).to_csv(LOG_FILE, index=False)

    def log(self, event_type: str, data: dict):
        row = {"timestamp": datetime.now().isoformat(), "type": event_type}
        row.update(data)
        df = pd.DataFrame([row])
        df.to_csv(LOG_FILE, mode="a", header=False, index=False)

    def get_all(self) -> pd.DataFrame:
        try:
            df = pd.read_csv(LOG_FILE)
            return df.sort_values("timestamp", ascending=False).head(500)
        except Exception:
            return pd.DataFrame(columns=COLUMNS)

    def get_by_type(self, event_type: str) -> pd.DataFrame:
        df = self.get_all()
        if df.empty:
            return df
        return df[df["type"] == event_type]

    def get_recent(self, n: int = 10) -> pd.DataFrame:
        df = self.get_all()
        return df.head(n)[["timestamp", "type", "name", "value", "sightings"]].dropna(how="all", subset=["name", "value"])

    def count_today(self, event_type: str) -> int:
        df = self.get_all()
        if df.empty:
            return 0
        today = datetime.now().strftime("%Y-%m-%d")
        mask = df["timestamp"].astype(str).str.startswith(today) & (df["type"] == event_type)
        return int(mask.sum())

    def clear(self):
        pd.DataFrame(columns=COLUMNS).to_csv(LOG_FILE, index=False)
