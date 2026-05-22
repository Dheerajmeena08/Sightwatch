# 👁️ SightWatch — AI Society Security System

![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python) ![Streamlit](https://img.shields.io/badge/Streamlit-1.35+-red?logo=streamlit) ![YOLOv8](https://img.shields.io/badge/YOLOv8-Ultralytics-purple) ![License](https://img.shields.io/badge/License-MIT-green)

An AI-powered real-time security system for residential societies — featuring face recognition, object detection, barcode scanning, delivery tracking, and WhatsApp alerts.

---

## ✨ Features

| Feature | Technology |
|---|---|
| 👤 Face Recognition | InsightFace (ArcFace) + cosine similarity |
| 🚶 Object Detection | YOLOv8n (people, bags, vehicles) |
| 📦 Barcode Scanning | pyzbar (EAN13 / CODE128) |
| 🚚 Delivery Tracking | SQLite-backed delivery management page |
| 📲 WhatsApp Alerts | Twilio with cooldown + escalation logic |
| 🖥️ UI | 5-page Streamlit dashboard |
| 📊 Logging | Structured CSV logs (timestamp, class, confidence) |

---

## 🛠️ Tech Stack

```
Python · YOLOv8n · InsightFace (ArcFace) · OpenCV · PyTorch
pyzbar · Twilio · Streamlit · SQLite · onnxruntime
```

---

## 📁 Project Structure

```
sightwatch/
├── app.py                  # Main Streamlit UI (5 pages)
├── face_engine.py          # InsightFace recognition + face DB
├── object_detector.py      # YOLOv8 detection (MPS on Apple Silicon)
├── camera_utils.py         # Robust camera open (AVFoundation backend)
├── barcode_scanner.py      # pyzbar 1D barcode scanning
├── alert_manager.py        # Twilio WhatsApp alerts with cooldown
├── detection_logger.py     # CSV logging
├── delivery_db.py          # Delivery tracking database
├── _delivery_page.py       # Delivery management UI page
├── requirements.txt
├── .env.example            # ← copy to .env and fill credentials
├── face_db/                # Auto-created — face embeddings
└── logs/                   # Auto-created — detection CSV logs
```

---

## ⚙️ Installation

### 1. Clone the repo

```bash
git clone https://github.com/Dheerajmeena08/sightwatch.git
cd sightwatch
```

### 2. Set up environment variables

```bash
cp .env.example .env
# Edit .env and add your Twilio credentials
```

### 3. Install dependencies

**Apple Silicon (M1/M2/M3):**
```bash
pip install -r requirements.txt
pip install insightface onnxruntime-silicon
```

**Intel Mac / Linux / Windows:**
```bash
pip install -r requirements.txt
pip install insightface onnxruntime
```

> **Linux only** — install libzbar for barcode scanning:
> ```bash
> sudo apt-get install libzbar0
> ```

### 4. Camera permission (macOS)

Go to **System Settings → Privacy & Security → Camera** and enable access for Terminal, then restart Terminal.

### 5. Run

```bash
streamlit run app.py
```

---

## 🔐 Twilio WhatsApp Setup

1. Sign up at [twilio.com](https://twilio.com) (free trial available)
2. Go to **Messaging → Try it out → Send a WhatsApp message**
3. Follow the sandbox join instructions on your phone
4. Copy your **Account SID**, **Auth Token**, and sandbox **From** number into `.env`

---

## 🚨 Alert Logic

| Event | Alert |
|---|---|
| Unknown person — 1st sighting | ⚠️ WhatsApp alert |
| Unknown person — 2nd sighting | ⚠️ WhatsApp alert with count |
| Unknown person — 3rd+ sighting | 🚨 Escalated alert |
| Known resident detected | Silent log only |
| Barcode / delivery scanned | 📦 Logged to CSV |

Cooldown between identical alerts is configurable via `ALERT_COOLDOWN_SECONDS` in `.env`.

---

## 🔧 Configuration

| Setting | File | Default |
|---|---|---|
| Face similarity threshold | `face_engine.py` → `SIMILARITY_THRESHOLD` | `0.45` |
| YOLO confidence | `object_detector.py` → `CONFIDENCE` | `0.35` |
| Camera index | `app.py` → `open_camera(index=0)` | `0` |
| Alert cooldown | `.env` → `ALERT_COOLDOWN_SECONDS` | `60s` |

---

## 🧑‍💻 Author

**Dheeraj Meena**  
MCA Student · Full-Stack Developer · AI/ML Enthusiast

[LinkedIn](https://linkedin.com/in/dheerajmeena08) · [GitHub](https://github.com/Dheerajmeena08) · dheerajmeena501@gmail.com
