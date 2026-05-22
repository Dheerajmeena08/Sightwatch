import streamlit as st
import cv2
import numpy as np
import pandas as pd
from datetime import datetime
import os
import time
from PIL import Image
import io

from face_engine import FaceEngine
from barcode_scanner import BarcodeScanner
from alert_manager import AlertManager
from detection_logger import DetectionLogger
from object_detector import ObjectDetector
from camera_utils import open_camera, release_camera
import delivery_db as ddb

st.set_page_config(
    page_title="SightWatch",
    page_icon="👁️",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Syne:wght@400;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Syne', sans-serif;
}
.stApp { background: #0a0c10; }

.main-header {
    font-family: 'Syne', sans-serif;
    font-size: 28px;
    font-weight: 700;
    color: #e8f4f0;
    letter-spacing: -0.5px;
}
.sub-header {
    font-family: 'DM Mono', monospace;
    font-size: 11px;
    color: #4a7c6f;
    letter-spacing: 0.1em;
    text-transform: uppercase;
}
.metric-card {
    background: #111418;
    border: 1px solid #1e2a24;
    border-radius: 12px;
    padding: 16px 20px;
    text-align: center;
}
.metric-num {
    font-family: 'DM Mono', monospace;
    font-size: 32px;
    font-weight: 500;
    color: #5dcea0;
}
.metric-lbl {
    font-size: 11px;
    color: #4a6b5f;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    margin-top: 4px;
}
.alert-box {
    background: #1a0f0f;
    border-left: 3px solid #e05555;
    border-radius: 0 8px 8px 0;
    padding: 10px 14px;
    margin: 6px 0;
    font-size: 13px;
    color: #f0c0c0;
}
.alert-box.escalated {
    border-left-color: #ff3333;
    background: #220a0a;
}
.alert-box.info {
    border-left-color: #5dcea0;
    background: #0a1a14;
    color: #9de8c8;
}
.log-entry {
    font-family: 'DM Mono', monospace;
    font-size: 11px;
    color: #4a7c6f;
    padding: 4px 0;
    border-bottom: 1px solid #1a2420;
}
.face-chip {
    display: inline-block;
    background: #111e18;
    border: 1px solid #1e3028;
    border-radius: 20px;
    padding: 4px 12px;
    font-size: 12px;
    color: #5dcea0;
    margin: 3px;
}
.status-live {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #5dcea0;
    animation: pulse 1.5s infinite;
    margin-right: 6px;
}
@keyframes pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.3; }
}
.section-title {
    font-family: 'DM Mono', monospace;
    font-size: 10px;
    letter-spacing: 0.15em;
    text-transform: uppercase;
    color: #3a5a4e;
    margin-bottom: 8px;
    border-bottom: 1px solid #1a2820;
    padding-bottom: 6px;
}
div[data-testid="stSidebarContent"] {
    background: #080b0e;
}
</style>
""", unsafe_allow_html=True)


# ── Session state init ──────────────────────────────────────────────
def init_state():
    defaults = {
        "face_engine": None,
        "barcode_scanner": None,
        "alert_manager": None,
        "logger": None,
        "detector": None,
        "running": False,
        "alert_log": [],
        "detection_log": [],
        "unknown_tracker": {},   # face_id -> sighting count
        "whatsapp_number": "",
        "twilio_sid": "",
        "twilio_token": "",
        "twilio_from": "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()


# ── Sidebar ─────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown('<div class="main-header">👁 SightWatch</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Society Security System</div>', unsafe_allow_html=True)
    st.markdown("---")

    page = st.radio(
        "Navigation",
        ["Live Monitor", "Face Database", "Barcode Scanner", "Delivery Gate", "Detection Logs", "Alert Settings"],
        label_visibility="collapsed"
    )

    st.markdown("---")
    st.markdown('<div class="section-title">Alert Config</div>', unsafe_allow_html=True)
    whatsapp_num = st.text_input("WhatsApp number", placeholder="+919876543210",
                                  value=st.session_state.whatsapp_number)
    twilio_sid = st.text_input("Twilio SID", value=st.session_state.twilio_sid, type="password")
    twilio_token = st.text_input("Twilio Token", value=st.session_state.twilio_token, type="password")
    twilio_from = st.text_input("Twilio WhatsApp From", placeholder="whatsapp:+14155238886",
                                 value=st.session_state.twilio_from)

    if st.button("Save Config"):
        st.session_state.whatsapp_number = whatsapp_num
        st.session_state.twilio_sid = twilio_sid
        st.session_state.twilio_token = twilio_token
        st.session_state.twilio_from = twilio_from
        st.session_state.alert_manager = AlertManager(
            twilio_sid, twilio_token, twilio_from, whatsapp_num
        )
        st.session_state.logger = DetectionLogger()
        st.session_state.face_engine = FaceEngine()
        st.session_state.barcode_scanner = BarcodeScanner()
        st.session_state.detector = ObjectDetector()
        st.success("Config saved!")


# ── Helper: lazy init ───────────────────────────────────────────────
def ensure_initialized():
    if st.session_state.face_engine is None:
        st.session_state.face_engine = FaceEngine()
    if st.session_state.barcode_scanner is None:
        st.session_state.barcode_scanner = BarcodeScanner()
    if st.session_state.logger is None:
        st.session_state.logger = DetectionLogger()
    if st.session_state.detector is None:
        st.session_state.detector = ObjectDetector()
    if st.session_state.alert_manager is None:
        st.session_state.alert_manager = AlertManager(
            st.session_state.twilio_sid,
            st.session_state.twilio_token,
            st.session_state.twilio_from,
            st.session_state.whatsapp_number
        )

ensure_initialized()
fe: FaceEngine = st.session_state.face_engine
bs: BarcodeScanner = st.session_state.barcode_scanner
am: AlertManager = st.session_state.alert_manager
logger: DetectionLogger = st.session_state.logger
detector: ObjectDetector = st.session_state.detector


# ════════════════════════════════════════════════════════════════════
# PAGE: LIVE MONITOR
# ════════════════════════════════════════════════════════════════════
if page == "Live Monitor":
    st.markdown('<div class="main-header">Live Monitor</div>', unsafe_allow_html=True)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f'<div class="metric-card"><div class="metric-num">{logger.count_today("detection")}</div><div class="metric-lbl">Detections today</div></div>', unsafe_allow_html=True)
    with col2:
        st.markdown(f'<div class="metric-card"><div class="metric-num">{logger.count_today("face_match")}</div><div class="metric-lbl">Faces matched</div></div>', unsafe_allow_html=True)
    with col3:
        st.markdown(f'<div class="metric-card"><div class="metric-num">{logger.count_today("unknown")}</div><div class="metric-lbl">Unknowns alerted</div></div>', unsafe_allow_html=True)
    with col4:
        st.markdown(f'<div class="metric-card"><div class="metric-num">{logger.count_today("barcode")}</div><div class="metric-lbl">Barcodes scanned</div></div>', unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Engine status banner
    engine_status = fe.engine_status
    if '✅' in engine_status:
        st.success(f'**Face Engine:** {engine_status}', icon=None)
    elif '⚠️' in engine_status:
        st.warning(f'**Face Engine:** {engine_status} — Install InsightFace for full recognition.')
    else:
        st.error(f'**Face Engine:** {engine_status}')

    left, right = st.columns([2, 1])

    with left:
        st.markdown('<div class="section-title">● Live feed</div>', unsafe_allow_html=True)

        input_src = st.selectbox("Input source", ["Webcam", "Upload Image", "Upload Video"])
        frame_placeholder = st.empty()
        status_placeholder = st.empty()

        if input_src == "Webcam":
            col_a, col_b = st.columns(2)
            with col_a:
                start = st.button("▶ Start", use_container_width=True)
            with col_b:
                stop = st.button("■ Stop", use_container_width=True)

            if start:
                st.session_state.running = True
            if stop:
                st.session_state.running = False

            if st.session_state.running:
                cap = open_camera(index=0, retries=4, delay=0.5)
                if cap is None:
                    st.error("❌ Could not open camera. On Mac, go to System Settings → Privacy & Security → Camera and allow Terminal/your browser.")
                    st.session_state.running = False
                while st.session_state.running and cap is not None:
                    ret, frame = cap.read()
                    if not ret or frame is None:
                        st.warning("⚠️ Lost camera feed — stopping.")
                        break

                    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

                    # Object detection
                    frame_rgb, objects = detector.detect(frame_rgb)

                    # Face recognition
                    frame_rgb, face_results = fe.recognize(frame_rgb)
                    for name, confidence, bbox, embedding in face_results:
                        ts = datetime.now().strftime("%H:%M:%S")
                        if name == "Unknown":
                            face_key = str(embedding[:4].tolist()) if embedding is not None else "unk"
                            st.session_state.unknown_tracker[face_key] = \
                                st.session_state.unknown_tracker.get(face_key, 0) + 1
                            count = st.session_state.unknown_tracker[face_key]
                            escalated = count >= 3
                            msg = f"{'🚨 REPEATED ' if escalated else '⚠️ '}Unknown person detected (sighting #{count})"
                            am.send_whatsapp(msg, frame_rgb if count == 1 else None)
                            logger.log("unknown", {"name": "Unknown", "sightings": count, "time": ts})
                            entry = {"time": ts, "type": "unknown", "msg": msg, "escalated": escalated}
                            st.session_state.alert_log.insert(0, entry)
                        else:
                            logger.log("face_match", {"name": name, "confidence": confidence, "time": ts})

                    # Barcode scanning
                    barcodes = bs.scan(frame_rgb)
                    for bc in barcodes:
                        ts = datetime.now().strftime("%H:%M:%S")
                        logger.log("barcode", {"value": bc, "time": ts})

                    logger.log("detection", {"objects": len(objects), "time": datetime.now().strftime("%H:%M:%S")})
                    frame_placeholder.image(frame_rgb, channels="RGB", use_container_width=True)
                    time.sleep(0.03)
                release_camera(cap)

        elif input_src == "Upload Image":
            uploaded = st.file_uploader("Upload image", type=["jpg", "jpeg", "png"])
            if uploaded:
                img = Image.open(uploaded).convert("RGB")
                frame_rgb = np.array(img)
                frame_rgb, objects = detector.detect(frame_rgb)
                frame_rgb, face_results = fe.recognize(frame_rgb)
                barcodes = bs.scan(frame_rgb)
                frame_placeholder.image(frame_rgb, channels="RGB", use_container_width=True)
                ts = datetime.now().strftime("%H:%M:%S")
                for name, confidence, bbox, _ in face_results:
                    st.info(f"Face: **{name}** — confidence {confidence:.1%}" if name != "Unknown" else "⚠️ Unknown face detected")
                for bc in barcodes:
                    st.success(f"Barcode: `{bc}`")

        elif input_src == "Upload Video":
            uploaded = st.file_uploader("Upload video", type=["mp4", "avi", "mov"])
            if uploaded:
                tfile = f"/tmp/sw_upload_{int(time.time())}.mp4"
                with open(tfile, "wb") as f:
                    f.write(uploaded.read())
                cap = cv2.VideoCapture(tfile)
                st.info("Processing video frame by frame...")
                while cap.isOpened():
                    ret, frame = cap.read()
                    if not ret:
                        break
                    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    frame_rgb, _ = detector.detect(frame_rgb)
                    frame_rgb, _ = fe.recognize(frame_rgb)
                    frame_placeholder.image(frame_rgb, channels="RGB", use_container_width=True)
                    time.sleep(0.04)
                cap.release()
                os.remove(tfile)

    with right:
        st.markdown('<div class="section-title">Recent alerts</div>', unsafe_allow_html=True)
        if st.session_state.alert_log:
            for entry in st.session_state.alert_log[:8]:
                cls = "alert-box escalated" if entry.get("escalated") else "alert-box"
                st.markdown(f'<div class="{cls}">{entry["msg"]}<br><span style="font-size:10px;opacity:0.6;">{entry["time"]}</span></div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="alert-box info">No alerts yet. Start the monitor to begin.</div>', unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown('<div class="section-title">Live detections</div>', unsafe_allow_html=True)
        df = logger.get_recent(10)
        if not df.empty:
            st.dataframe(df, use_container_width=True, hide_index=True)


# ════════════════════════════════════════════════════════════════════
# PAGE: FACE DATABASE
# ════════════════════════════════════════════════════════════════════
elif page == "Face Database":
    st.markdown('<div class="main-header">Face Database</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Manage known residents</div>', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    left, right = st.columns([1, 1])

    with left:
        st.markdown('<div class="section-title">Add new resident</div>', unsafe_allow_html=True)
        name = st.text_input("Resident name", placeholder="e.g. Dheeraj Meena")
        flat = st.text_input("Flat / unit", placeholder="e.g. B-204")
        phone = st.text_input("Phone (for alerts)", placeholder="+919876543210")
        photo = st.file_uploader("Upload face photo (clear, front-facing)", type=["jpg", "jpeg", "png"])
        if st.button("Add to database", use_container_width=True) and photo and name:
            img = Image.open(photo).convert("RGB")
            frame = np.array(img)
            success, msg = fe.add_face(name, frame, metadata={"flat": flat, "phone": phone})
            if success:
                st.success(f"✓ {name} added successfully")
            else:
                st.error(f"✗ {msg}")

    with right:
        st.markdown('<div class="section-title">Registered residents</div>', unsafe_allow_html=True)
        residents = fe.list_faces()
        if residents:
            for r in residents:
                col_a, col_b = st.columns([3, 1])
                with col_a:
                    st.markdown(f"""
                    <div style="background:#111418;border:1px solid #1e2a24;border-radius:10px;padding:10px 14px;margin-bottom:8px;">
                        <div style="font-weight:600;color:#e8f4f0;font-size:14px;">{r['name']}</div>
                        <div style="font-size:11px;color:#4a7c6f;font-family:'DM Mono',monospace;">{r.get('flat','—')} · {r.get('phone','—')}</div>
                        <div style="font-size:10px;color:#2a4a3e;margin-top:4px;">Added {r.get('added','—')}</div>
                    </div>
                    """, unsafe_allow_html=True)
                with col_b:
                    if st.button("Remove", key=f"rm_{r['name']}"):
                        fe.remove_face(r['name'])
                        st.rerun()
        else:
            st.info("No residents in database yet. Add faces using the form.")


# ════════════════════════════════════════════════════════════════════
# PAGE: BARCODE SCANNER
# ════════════════════════════════════════════════════════════════════
elif page == "Barcode Scanner":
    st.markdown('<div class="main-header">Barcode Scanner</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">1D barcode detection & logging</div>', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    left, right = st.columns([1, 1])
    with left:
        st.markdown('<div class="section-title">Scan from image or webcam</div>', unsafe_allow_html=True)
        bc_src = st.radio("Source", ["Upload Image", "Webcam Snapshot"], horizontal=True)

        if bc_src == "Upload Image":
            uploaded = st.file_uploader("Upload image with barcode", type=["jpg", "jpeg", "png"])
            if uploaded:
                img = Image.open(uploaded).convert("RGB")
                frame = np.array(img)
                barcodes = bs.scan(frame)
                st.image(img, use_container_width=True)
                if barcodes:
                    for bc in barcodes:
                        st.success(f"✓ Scanned: `{bc}`")
                        logger.log("barcode", {"value": bc, "time": datetime.now().strftime("%H:%M:%S")})
                else:
                    st.warning("No barcode found in image.")
        else:
            if st.button("📷 Capture from webcam"):
                cap = open_camera(index=0, retries=3)
                if cap is None:
                    st.error("❌ Could not open camera. Check camera permissions.")
                    ret = False
                    frame = None
                else:
                    ret, frame = cap.read()
                    release_camera(cap)
                if ret and frame is not None:
                    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    barcodes = bs.scan(frame_rgb)
                    st.image(frame_rgb, channels="RGB", use_container_width=True)
                    if barcodes:
                        for bc in barcodes:
                            st.success(f"✓ Scanned: `{bc}`")
                            logger.log("barcode", {"value": bc, "time": datetime.now().strftime("%H:%M:%S")})
                    else:
                        st.warning("No barcode detected.")

    with right:
        st.markdown('<div class="section-title">Barcode log</div>', unsafe_allow_html=True)
        bc_logs = logger.get_by_type("barcode")
        if not bc_logs.empty:
            st.dataframe(bc_logs, use_container_width=True, hide_index=True)
        else:
            st.info("No barcodes scanned yet.")




# ════════════════════════════════════════════════════════════════════
# PAGE: DELIVERY GATE
# ════════════════════════════════════════════════════════════════════
elif page == "Delivery Gate":
    st.markdown('<div class="main-header">📦 Delivery Gate</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Scan package barcode → identify resident → notify via WhatsApp</div>', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f'<div class="metric-card"><div class="metric-num">{ddb.count_pending_packages()}</div><div class="metric-lbl">Pending packages</div></div>', unsafe_allow_html=True)
    with col2:
        st.markdown(f'<div class="metric-card"><div class="metric-num">{ddb.count_today_deliveries()}</div><div class="metric-lbl">Delivered today</div></div>', unsafe_allow_html=True)
    with col3:
        st.markdown(f'<div class="metric-card"><div class="metric-num">{len(ddb.get_all_residents())}</div><div class="metric-lbl">Residents</div></div>', unsafe_allow_html=True)
    with col4:
        st.markdown(f'<div class="metric-card"><div class="metric-num">{len(ddb.get_all_packages())}</div><div class="metric-lbl">Total packages</div></div>', unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    tab1, tab2, tab3, tab4 = st.tabs(["🔍 Scan & Deliver", "📋 Register Package", "🏠 Residents", "📜 Delivery Log"])

    with tab1:
        st.markdown('<div class="section-title">Scan package barcode at gate</div>', unsafe_allow_html=True)
        scan_col, info_col = st.columns([1, 1])
        with scan_col:
            gate_src = st.radio("Source", ["Upload Image", "Webcam Snapshot", "Type manually"], horizontal=True, key="gate_src")
            scanned_code = None
            if gate_src == "Upload Image":
                uploaded = st.file_uploader("Upload package barcode image", type=["jpg", "jpeg", "png"], key="gate_upload")
                if uploaded:
                    img = Image.open(uploaded).convert("RGB")
                    frame = np.array(img)
                    codes = bs.scan(frame)
                    st.image(img, use_container_width=True)
                    if codes:
                        scanned_code = codes[0]
                        st.success(f"✓ Scanned: `{scanned_code}`")
                    else:
                        st.warning("No barcode found. Try another image or type manually.")
            elif gate_src == "Webcam Snapshot":
                if st.button("📷 Capture", key="gate_cam"):
                    cap = open_camera(index=0, retries=3)
                    if cap is None:
                        st.error("❌ Camera not available.")
                    else:
                        ret, frame = cap.read()
                        release_camera(cap)
                        if ret and frame is not None:
                            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                            codes = bs.scan(frame_rgb)
                            st.image(frame_rgb, channels="RGB", use_container_width=True)
                            if codes:
                                scanned_code = codes[0]
                                st.session_state["last_gate_scan"] = scanned_code
                                st.success(f"✓ Scanned: `{scanned_code}`")
                            else:
                                st.warning("No barcode detected.")
                if "last_gate_scan" in st.session_state:
                    scanned_code = st.session_state["last_gate_scan"]
            else:
                scanned_code = st.text_input("Enter tracking ID manually", placeholder="e.g. AMZN-4829301-IN", key="gate_manual")

        with info_col:
            if scanned_code and scanned_code.strip():
                pkg = ddb.lookup_package(scanned_code.strip())
                if pkg:
                    status_color = "#5dcea0" if pkg["status"] == "Pending" else "#4a7c6f"
                    st.markdown(f"""
                    <div style="background:#0d1a14;border:1px solid #1e3028;border-radius:12px;padding:20px;margin-bottom:12px;">
                        <div style="font-size:11px;color:#3a5a4e;font-family:'DM Mono',monospace;text-transform:uppercase;letter-spacing:0.1em;margin-bottom:12px;">Package found</div>
                        <div style="font-size:22px;font-weight:700;color:#e8f4f0;margin-bottom:4px;">Flat {pkg["flat_no"]}</div>
                        <div style="font-size:16px;color:#5dcea0;margin-bottom:12px;">{pkg["resident_name"]}</div>
                        <div style="font-size:12px;color:#4a7c6f;font-family:'DM Mono',monospace;line-height:2;">
                            📞 {pkg["resident_phone"]}<br>
                            📦 {pkg["courier"]} — {pkg.get("description","") or "No description"}<br>
                            🕐 Registered: {pkg["registered_at"]}<br>
                            <span style="color:{status_color};">● {pkg["status"]}</span>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    if pkg["status"] == "Pending":
                        col_a, col_b = st.columns(2)
                        with col_a:
                            if st.button("✅ Mark as Delivered", use_container_width=True, key="mark_delivered"):
                                ddb.mark_delivered(scanned_code.strip())
                                ddb.log_scan(scanned_code, pkg["flat_no"], pkg["resident_name"], "delivered")
                                msg = (f"📦 *Package Delivered!*\n\nFlat: *{pkg['flat_no']}*\n"
                                       f"Tracking: `{scanned_code}`\nCourier: {pkg['courier']}\n"
                                       f"Please collect from the gate.")
                                am.send_whatsapp(msg, key=f"delivery_{scanned_code}")
                                st.success("✓ Marked delivered + WhatsApp sent to resident!")
                                if "last_gate_scan" in st.session_state:
                                    del st.session_state["last_gate_scan"]
                                st.rerun()
                        with col_b:
                            if st.button("📲 Re-send WhatsApp", use_container_width=True, key="resend_wa"):
                                msg = (f"🔔 *Package at gate!*\n\nFlat: *{pkg['flat_no']}*\n"
                                       f"Tracking: `{scanned_code}`\nPlease come collect your package.")
                                am.send_whatsapp(msg, key=f"resend_{scanned_code}_{int(time.time())}")
                                st.success("WhatsApp sent!")
                    else:
                        st.info(f"This package was already delivered on {pkg.get('delivered_at','—')}")
                else:
                    st.markdown(f"""
                    <div style="background:#1a0f0f;border-left:3px solid #e05555;border-radius:0 8px 8px 0;padding:16px 20px;">
                        <div style="color:#f0c0c0;font-weight:600;margin-bottom:6px;">Package not registered</div>
                        <div style="color:#e05555;font-size:12px;font-family:'DM Mono',monospace;">{scanned_code}</div>
                        <div style="color:#8a4a4a;font-size:11px;margin-top:8px;">Ask delivery person for flat number and register it.</div>
                    </div>
                    """, unsafe_allow_html=True)
                    st.markdown("<br>", unsafe_allow_html=True)
                    st.markdown('<div class="section-title">Quick register this package</div>', unsafe_allow_html=True)
                    residents = ddb.get_all_residents()
                    if residents:
                        flat_options = [f"{r['flat_no']} — {r['name']}" for r in residents]
                        selected = st.selectbox("Select flat", flat_options, key="quick_flat")
                        q_courier = st.text_input("Courier", placeholder="Amazon / Flipkart / Swiggy etc.", key="quick_courier")
                        if st.button("Register & Mark Delivered", use_container_width=True, key="quick_register"):
                            flat_no = selected.split(" — ")[0]
                            ok, msg_r = ddb.register_package(scanned_code.strip(), flat_no, q_courier)
                            if ok:
                                ddb.mark_delivered(scanned_code.strip())
                                pkg2 = ddb.lookup_package(scanned_code.strip())
                                ddb.log_scan(scanned_code, flat_no, pkg2["resident_name"], "delivered", "quick-registered at gate")
                                wa_msg = (f"📦 *Package Delivered!*\n\nFlat: *{flat_no}*\n"
                                          f"Tracking: `{scanned_code}`\nCourier: {q_courier}\nPlease collect from the gate.")
                                am.send_whatsapp(wa_msg, key=f"delivery_{scanned_code}")
                                st.success("✓ Registered + delivered + WhatsApp sent!")
                                st.rerun()
                            else:
                                st.error(msg_r)
                    else:
                        st.warning("No residents registered yet.")
            else:
                st.markdown('<div class="alert-box info">Scan or enter a tracking ID to look up the package.</div>', unsafe_allow_html=True)

    with tab2:
        st.markdown('<div class="section-title">Pre-register an expected delivery</div>', unsafe_allow_html=True)
        reg_col, pkg_col = st.columns([1, 1])
        with reg_col:
            residents = ddb.get_all_residents()
            if not residents:
                st.warning("No residents registered yet. Add residents in the Residents tab first.")
            else:
                flat_options = [f"{r['flat_no']} — {r['name']}" for r in residents]
                r_flat = st.selectbox("Resident (flat)", flat_options, key="reg_flat")
                r_tracking = st.text_input("Tracking ID / AWB number", placeholder="e.g. AMZN-4829301-IN", key="reg_tracking")
                r_courier = st.selectbox("Courier", ["Amazon", "Flipkart", "Swiggy Instamart", "Blinkit", "Delhivery", "DTDC", "Blue Dart", "Other"], key="reg_courier")
                r_desc = st.text_input("Description (optional)", placeholder="e.g. Mobile phone, Groceries", key="reg_desc")
                if st.button("Register Package", use_container_width=True, key="do_register"):
                    if r_tracking.strip():
                        flat_no = r_flat.split(" — ")[0]
                        ok, msg_r = ddb.register_package(r_tracking.strip(), flat_no, r_courier, r_desc)
                        if ok:
                            st.success(f"✓ {msg_r}")
                        else:
                            st.error(f"✗ {msg_r}")
                    else:
                        st.warning("Please enter a tracking ID.")
        with pkg_col:
            st.markdown('<div class="section-title">Pending packages</div>', unsafe_allow_html=True)
            pending = ddb.get_all_packages(status_filter="Pending")
            if pending:
                for p in pending:
                    st.markdown(f"""
                    <div style="background:#111418;border:1px solid #1e2a24;border-radius:8px;padding:10px 14px;margin-bottom:6px;">
                        <div style="font-weight:600;color:#e8f4f0;font-size:13px;">Flat {p["flat_no"]} — {p["resident_name"]}</div>
                        <div style="font-size:11px;color:#4a7c6f;font-family:'DM Mono',monospace;">{p["tracking_id"]} · {p["courier"]}</div>
                        <div style="font-size:10px;color:#2a4a3e;margin-top:2px;">{p["registered_at"]}</div>
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.info("No pending packages.")

    with tab3:
        add_col, list_col = st.columns([1, 1])
        with add_col:
            st.markdown('<div class="section-title">Add resident</div>', unsafe_allow_html=True)
            r_name = st.text_input("Name", placeholder="e.g. Rahul Sharma", key="res_name")
            r_flat_no = st.text_input("Flat number", placeholder="e.g. A-304", key="res_flat")
            r_phone = st.text_input("WhatsApp number", placeholder="+919876543210", key="res_phone")
            if st.button("Add Resident", use_container_width=True, key="add_res"):
                if r_name and r_flat_no and r_phone:
                    ok, msg_r = ddb.add_resident(r_flat_no, r_name, r_phone)
                    if ok:
                        st.success(f"✓ {r_name} — Flat {r_flat_no.upper()} added")
                        st.rerun()
                    else:
                        st.error(msg_r)
                else:
                    st.warning("Please fill all fields.")
        with list_col:
            st.markdown('<div class="section-title">Registered residents</div>', unsafe_allow_html=True)
            all_res = ddb.get_all_residents()
            if all_res:
                for r in all_res:
                    c1, c2 = st.columns([4, 1])
                    with c1:
                        st.markdown(f"""
                        <div style="background:#111418;border:1px solid #1e2a24;border-radius:8px;padding:10px 14px;margin-bottom:6px;">
                            <div style="font-weight:600;color:#e8f4f0;font-size:13px;">{r["name"]}</div>
                            <div style="font-size:11px;color:#4a7c6f;font-family:'DM Mono',monospace;">Flat {r["flat_no"]} · {r["phone"]}</div>
                        </div>
                        """, unsafe_allow_html=True)
                    with c2:
                        if st.button("✕", key=f"del_res_{r['id']}"):
                            ddb.remove_resident(r["id"])
                            st.rerun()
            else:
                st.info("No residents yet.")

    with tab4:
        st.markdown('<div class="section-title">All delivery activity</div>', unsafe_allow_html=True)
        logs = ddb.get_delivery_log(limit=100)
        if logs:
            df_log = pd.DataFrame(logs)
            st.dataframe(df_log[["scanned_at", "tracking_id", "flat_no", "resident_name", "action", "note"]],
                        use_container_width=True, hide_index=True, height=400)
            st.download_button("⬇ Download CSV", df_log.to_csv(index=False), "delivery_log.csv", "text/csv")
        else:
            st.info("No delivery activity yet.")



# ════════════════════════════════════════════════════════════════════
# PAGE: DETECTION LOGS
# ════════════════════════════════════════════════════════════════════
elif page == "Detection Logs":
    st.markdown('<div class="main-header">Detection Logs</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Full audit trail</div>', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    filter_type = st.selectbox("Filter by type", ["All", "face_match", "unknown", "barcode", "detection"])
    if filter_type == "All":
        df = logger.get_all()
    else:
        df = logger.get_by_type(filter_type)

    col1, col2 = st.columns([3, 1])
    with col1:
        if not df.empty:
            st.dataframe(df, use_container_width=True, hide_index=True, height=400)
        else:
            st.info("No logs yet.")
    with col2:
        if not df.empty:
            csv = df.to_csv(index=False)
            st.download_button("⬇ Download CSV", csv, "sightwatch_logs.csv", "text/csv", use_container_width=True)
        if st.button("🗑 Clear logs", use_container_width=True):
            logger.clear()
            st.rerun()


# ════════════════════════════════════════════════════════════════════
# PAGE: ALERT SETTINGS
# ════════════════════════════════════════════════════════════════════
elif page == "Alert Settings":
    st.markdown('<div class="main-header">Alert Settings</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Configure WhatsApp notifications</div>', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    st.markdown("""
    <div style="background:#0d1a14;border:1px solid #1e3028;border-radius:12px;padding:20px;margin-bottom:20px;">
    <div style="color:#5dcea0;font-size:13px;font-weight:600;margin-bottom:10px;">Setup Guide — Twilio WhatsApp</div>
    <div style="color:#4a7c6f;font-size:12px;font-family:'DM Mono',monospace;line-height:2;">
    1. Sign up at twilio.com (free trial available)<br>
    2. Go to Messaging → Try it out → WhatsApp sandbox<br>
    3. Follow sandbox join instructions on your phone<br>
    4. Copy Account SID + Auth Token from console<br>
    5. From number is: whatsapp:+14155238886 (sandbox)<br>
    6. Enter all details in the sidebar and click Save Config
    </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="section-title">Alert thresholds</div>', unsafe_allow_html=True)
    escalate_at = st.slider("Escalate unknown alert after N sightings", 1, 10, 3)
    cooldown = st.slider("Alert cooldown (seconds) — avoid flooding", 10, 300, 60)
    send_snapshot = st.checkbox("Send snapshot image with unknown alerts", value=True)

    if st.button("Test WhatsApp alert"):
        result = am.send_whatsapp("🔔 SightWatch test alert — system is working correctly.")
        if result:
            st.success("Test alert sent!")
        else:
            st.error("Failed — check Twilio credentials in sidebar.")

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="section-title">Alert log</div>', unsafe_allow_html=True)
    if st.session_state.alert_log:
        for entry in st.session_state.alert_log:
            cls = "escalated" if entry.get("escalated") else ""
            st.markdown(f'<div class="alert-box {cls}">{entry["msg"]} <span style="opacity:0.5;font-size:10px;">— {entry["time"]}</span></div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="alert-box info">No alerts sent yet.</div>', unsafe_allow_html=True)
