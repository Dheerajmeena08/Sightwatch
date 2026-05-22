"""
camera_utils.py — Robust camera open helper for macOS M1 / M2

Problem: cv2.VideoCapture(0) on macOS uses QtKit by default on some builds,
which fails intermittently. AVFoundation is the correct backend on Apple Silicon.

Usage:
    from camera_utils import open_camera, release_camera
    cap = open_camera()
    ret, frame = cap.read()
    release_camera(cap)
"""

import cv2
import platform
import time

IS_MACOS = platform.system() == "Darwin"


def open_camera(index: int = 0, retries: int = 3, delay: float = 0.5):
    """
    Open camera with the correct backend for the current platform.
    Retries a few times to handle the intermittent 'camera not opening' issue on macOS.
    
    Returns a cv2.VideoCapture object, or None if all attempts fail.
    """
    backend = cv2.CAP_AVFOUNDATION if IS_MACOS else cv2.CAP_ANY

    for attempt in range(1, retries + 1):
        cap = cv2.VideoCapture(index, backend)
        
        # Give macOS a moment to initialise the camera session
        if IS_MACOS:
            time.sleep(0.3)

        if cap.isOpened():
            # Verify we can actually read a frame
            ret, frame = cap.read()
            if ret and frame is not None and frame.size > 0:
                # Set reasonable buffer size to reduce latency
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                print(f"[Camera] Opened on attempt {attempt} (backend={'AVFoundation' if IS_MACOS else 'default'}).")
                return cap
            else:
                cap.release()
                print(f"[Camera] Attempt {attempt}: opened but read failed — retrying...")
        else:
            print(f"[Camera] Attempt {attempt}: could not open — retrying...")

        time.sleep(delay)

    print("[Camera] All attempts failed. Check camera permissions in System Settings → Privacy → Camera.")
    return None


def release_camera(cap):
    """Safely release camera."""
    if cap is not None:
        try:
            cap.release()
        except Exception:
            pass
