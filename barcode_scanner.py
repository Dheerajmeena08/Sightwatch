"""
barcode_scanner.py — 1D barcode detection using pyzbar
"""

import numpy as np
import cv2

try:
    from pyzbar import pyzbar
    PYZBAR_AVAILABLE = True
except ImportError:
    PYZBAR_AVAILABLE = False
    print("[BarcodeScanner] pyzbar not installed. Run: pip install pyzbar")


class BarcodeScanner:
    def __init__(self):
        if not PYZBAR_AVAILABLE:
            print("[BarcodeScanner] Running in demo mode.")

    def scan(self, frame_rgb: np.ndarray) -> list[str]:
        """Detect and decode all 1D barcodes in frame. Returns list of decoded strings."""
        if not PYZBAR_AVAILABLE:
            return []

        gray = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2GRAY)
        barcodes = pyzbar.decode(gray)
        results = []
        for bc in barcodes:
            # Filter to 1D types only (exclude QR codes)
            if bc.type in ("EAN13", "EAN8", "CODE128", "CODE39", "ITF", "UPCA", "UPCE"):
                data = bc.data.decode("utf-8", errors="ignore")
                results.append(data)

                # Draw on frame
                pts = np.array([[p.x, p.y] for p in bc.polygon], dtype=np.int32)
                cv2.polylines(frame_rgb, [pts], True, (239, 159, 39), 2)
                cv2.putText(frame_rgb, f"{bc.type}: {data}",
                            (bc.rect.left, bc.rect.top - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (239, 159, 39), 1)
        return results
