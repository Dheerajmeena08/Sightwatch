DELIVERY_PAGE = '''
# ════════════════════════════════════════════════════════════════════
# PAGE: DELIVERY GATE
# ════════════════════════════════════════════════════════════════════
elif page == "Delivery Gate":
    st.markdown(\'<div class="main-header">📦 Delivery Gate</div>\', unsafe_allow_html=True)
    st.markdown(\'<div class="sub-header">Scan package barcode → identify resident → notify via WhatsApp</div>\', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    # Metrics row
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f\'<div class="metric-card"><div class="metric-num">{ddb.count_pending_packages()}</div><div class="metric-lbl">Pending packages</div></div>\', unsafe_allow_html=True)
    with col2:
        st.markdown(f\'<div class="metric-card"><div class="metric-num">{ddb.count_today_deliveries()}</div><div class="metric-lbl">Delivered today</div></div>\', unsafe_allow_html=True)
    with col3:
        st.markdown(f\'<div class="metric-card"><div class="metric-num">{len(ddb.get_all_residents())}</div><div class="metric-lbl">Residents</div></div>\', unsafe_allow_html=True)
    with col4:
        st.markdown(f\'<div class="metric-card"><div class="metric-num">{len(ddb.get_all_packages())}</div><div class="metric-lbl">Total packages</div></div>\', unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    tab1, tab2, tab3, tab4 = st.tabs(["🔍 Scan & Deliver", "📋 Register Package", "🏠 Residents", "📜 Delivery Log"])

    # ── TAB 1: SCAN & DELIVER ────────────────────────────────────────
    with tab1:
        st.markdown(\'<div class="section-title">Scan package barcode at gate</div>\', unsafe_allow_html=True)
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
                        <div style="font-size:11px;color:#3a5a4e;font-family:\'DM Mono\',monospace;text-transform:uppercase;letter-spacing:0.1em;margin-bottom:12px;">Package found</div>
                        <div style="font-size:22px;font-weight:700;color:#e8f4f0;margin-bottom:4px;">Flat {pkg["flat_no"]}</div>
                        <div style="font-size:16px;color:#5dcea0;margin-bottom:12px;">{pkg["resident_name"]}</div>
                        <div style="font-size:12px;color:#4a7c6f;font-family:\'DM Mono\',monospace;line-height:2;">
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
                                msg = (
                                    f"📦 *Package Delivered!*\\n\\n"
                                    f"Flat: *{pkg[\'flat_no\']}*\\n"
                                    f"Tracking: `{scanned_code}`\\n"
                                    f"Courier: {pkg[\'courier\']}\\n"
                                    f"Please collect from the gate."
                                )
                                am.send_whatsapp(msg, key=f"delivery_{scanned_code}")
                                st.success("✓ Marked delivered + WhatsApp sent to resident!")
                                if "last_gate_scan" in st.session_state:
                                    del st.session_state["last_gate_scan"]
                                st.rerun()
                        with col_b:
                            if st.button("📲 Re-send WhatsApp", use_container_width=True, key="resend_wa"):
                                msg = (
                                    f"🔔 *Package at gate!*\\n\\n"
                                    f"Flat: *{pkg[\'flat_no\']}*\\n"
                                    f"Tracking: `{scanned_code}`\\n"
                                    f"Please come collect your package."
                                )
                                am.send_whatsapp(msg, key=f"resend_{scanned_code}_{int(time.time())}")
                                st.success("WhatsApp sent!")
                    else:
                        st.info(f"This package was already delivered on {pkg.get('delivered_at','—')}")

                else:
                    st.markdown(f"""
                    <div style="background:#1a0f0f;border-left:3px solid #e05555;border-radius:0 8px 8px 0;padding:16px 20px;">
                        <div style="color:#f0c0c0;font-weight:600;margin-bottom:6px;">Package not registered</div>
                        <div style="color:#e05555;font-size:12px;font-family:\'DM Mono\',monospace;">{scanned_code}</div>
                        <div style="color:#8a4a4a;font-size:11px;margin-top:8px;">Ask the delivery person for the flat number and register it in the "Register Package" tab.</div>
                    </div>
                    """, unsafe_allow_html=True)

                    # Quick register from scan
                    st.markdown("<br>", unsafe_allow_html=True)
                    st.markdown(\'<div class="section-title">Quick register this package</div>\', unsafe_allow_html=True)
                    residents = ddb.get_all_residents()
                    if residents:
                        flat_options = [f"{r[\'flat_no\']} — {r[\'name\']}" for r in residents]
                        selected = st.selectbox("Select flat", flat_options, key="quick_flat")
                        q_courier = st.text_input("Courier", placeholder="Amazon / Flipkart / Swiggy etc.", key="quick_courier")
                        if st.button("Register & Mark Delivered", use_container_width=True, key="quick_register"):
                            flat_no = selected.split(" — ")[0]
                            ok, msg_r = ddb.register_package(scanned_code.strip(), flat_no, q_courier)
                            if ok:
                                ddb.mark_delivered(scanned_code.strip())
                                pkg2 = ddb.lookup_package(scanned_code.strip())
                                ddb.log_scan(scanned_code, flat_no, pkg2["resident_name"], "delivered", "quick-registered at gate")
                                wa_msg = (
                                    f"📦 *Package Delivered!*\\n\\n"
                                    f"Flat: *{flat_no}*\\n"
                                    f"Tracking: `{scanned_code}`\\n"
                                    f"Courier: {q_courier}\\n"
                                    f"Please collect from the gate."
                                )
                                am.send_whatsapp(wa_msg, key=f"delivery_{scanned_code}")
                                st.success("✓ Registered + delivered + WhatsApp sent!")
                                st.rerun()
                            else:
                                st.error(msg_r)
                    else:
                        st.warning("No residents registered yet. Add residents in the Residents tab first.")
            else:
                st.markdown(\'<div class="alert-box info">Scan or enter a tracking ID to look up the package.</div>\', unsafe_allow_html=True)

    # ── TAB 2: REGISTER PACKAGE ──────────────────────────────────────
    with tab2:
        st.markdown(\'<div class="section-title">Pre-register an expected delivery</div>\', unsafe_allow_html=True)
        reg_col, pkg_col = st.columns([1, 1])

        with reg_col:
            residents = ddb.get_all_residents()
            if not residents:
                st.warning("No residents registered yet. Add residents in the Residents tab first.")
            else:
                flat_options = [f"{r[\'flat_no\']} — {r[\'name\']}" for r in residents]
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
            st.markdown(\'<div class="section-title">Pending packages</div>\', unsafe_allow_html=True)
            pending = ddb.get_all_packages(status_filter="Pending")
            if pending:
                for p in pending:
                    st.markdown(f"""
                    <div style="background:#111418;border:1px solid #1e2a24;border-radius:8px;padding:10px 14px;margin-bottom:6px;">
                        <div style="font-weight:600;color:#e8f4f0;font-size:13px;">Flat {p["flat_no"]} — {p["resident_name"]}</div>
                        <div style="font-size:11px;color:#4a7c6f;font-family:\'DM Mono\',monospace;">{p["tracking_id"]} · {p["courier"]}</div>
                        <div style="font-size:10px;color:#2a4a3e;margin-top:2px;">{p["registered_at"]}</div>
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.info("No pending packages.")

    # ── TAB 3: RESIDENTS ─────────────────────────────────────────────
    with tab3:
        add_col, list_col = st.columns([1, 1])

        with add_col:
            st.markdown(\'<div class="section-title">Add resident</div>\', unsafe_allow_html=True)
            r_name = st.text_input("Name", placeholder="e.g. Rahul Sharma", key="res_name")
            r_flat = st.text_input("Flat number", placeholder="e.g. A-304", key="res_flat")
            r_phone = st.text_input("WhatsApp number", placeholder="+919876543210", key="res_phone")
            if st.button("Add Resident", use_container_width=True, key="add_res"):
                if r_name and r_flat and r_phone:
                    ok, msg_r = ddb.add_resident(r_flat, r_name, r_phone)
                    if ok:
                        st.success(f"✓ {r_name} — Flat {r_flat.upper()} added")
                        st.rerun()
                    else:
                        st.error(msg_r)
                else:
                    st.warning("Please fill all fields.")

        with list_col:
            st.markdown(\'<div class="section-title">Registered residents</div>\', unsafe_allow_html=True)
            all_res = ddb.get_all_residents()
            if all_res:
                for r in all_res:
                    c1, c2 = st.columns([4, 1])
                    with c1:
                        st.markdown(f"""
                        <div style="background:#111418;border:1px solid #1e2a24;border-radius:8px;padding:10px 14px;margin-bottom:6px;">
                            <div style="font-weight:600;color:#e8f4f0;font-size:13px;">{r["name"]}</div>
                            <div style="font-size:11px;color:#4a7c6f;font-family:\'DM Mono\',monospace;">Flat {r["flat_no"]} · {r["phone"]}</div>
                        </div>
                        """, unsafe_allow_html=True)
                    with c2:
                        if st.button("✕", key=f"del_res_{r[\'id\']}"):
                            ddb.remove_resident(r["id"])
                            st.rerun()
            else:
                st.info("No residents yet. Add them using the form.")

    # ── TAB 4: DELIVERY LOG ──────────────────────────────────────────
    with tab4:
        st.markdown(\'<div class="section-title">All delivery activity</div>\', unsafe_allow_html=True)
        logs = ddb.get_delivery_log(limit=100)
        if logs:
            import pandas as pd_inner
            df_log = pd_inner.DataFrame(logs)
            st.dataframe(df_log[["scanned_at", "tracking_id", "flat_no", "resident_name", "action", "note"]],
                        use_container_width=True, hide_index=True, height=400)
            csv_log = df_log.to_csv(index=False)
            st.download_button("⬇ Download CSV", csv_log, "delivery_log.csv", "text/csv")
        else:
            st.info("No delivery activity yet.")

'''
