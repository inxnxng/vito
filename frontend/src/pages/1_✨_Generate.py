import json
import os
import re
import time
from http import HTTPStatus

import requests
import streamlit as st
from src.utils.load_messages import load_translations

API_URL = os.getenv("API_URL", "http://localhost:8000")
API_VIDEO_URL = f"{API_URL}/api/v1/video"

st.set_page_config(page_title="Generate - Vito", layout="wide")

# --- Session State ---
if "language" not in st.session_state:
    st.session_state.language = "KR"
if "history" not in st.session_state:
    st.session_state.history = []
if "selected_model" not in st.session_state:
    st.session_state.selected_model = "llama3"
if "task_id" not in st.session_state:
    st.session_state.task_id = None

# --- Translations ---
T = load_translations(key=st.session_state.language, sub_key="generate")

# --- Header ---
st.title(T["header"])

# --- Global Options (Read from Settings Tab) ---
selected_model = st.session_state.selected_model
min_duration = st.session_state.get("min_duration", 30)
target_duration_pct = st.session_state.get("target_duration_pct", 33) / 100.0
add_subtitles = st.session_state.get("add_subtitles", False)

# --- Tabs ---
tabs = st.tabs([T["tab_upload"], T["tab_settings"], T["tab_status"]])
tab_upload, tab_settings, tab_status = tabs

# --- Upload Tab ---
with tab_upload:
    method = st.radio(
        T["upload_method"],
        [T["method_file"], T["method_url"]],
        horizontal=True,
        label_visibility="collapsed",
    )

    if method == T["method_file"]:
        uploaded_file = st.file_uploader(
            T["file_label"], type=["mp4", "mov", "avi", "webm"]
        )
        if uploaded_file and st.button(T["gen_btn"], key="btn_file"):
            with st.spinner(T["uploading"]):
                try:
                    opts = {
                        "add_subtitles": add_subtitles,
                        "model_name": selected_model,
                        "min_duration": min_duration,
                        "target_duration_percentage": target_duration_pct,
                    }
                    files = {
                        "file": (uploaded_file.name, uploaded_file, uploaded_file.type)
                    }
                    data = {"options": json.dumps(opts)}
                    res = requests.post(
                        f"{API_VIDEO_URL}/upload", files=files, data=data
                    )
                    if res.status_code == HTTPStatus.OK:
                        st.session_state.task_id = res.json()["task_id"]
                        st.info(f"👉 {T['tab_status']} 탭에서 진행 상황을 확인하세요!")
                        st.toast(f"Task Started: {st.session_state.task_id}")
                    else:
                        st.error(res.text)
                except Exception as e:
                    st.error(str(e))
    else:
        url_in = st.text_input(T["url_label"])
        if url_in:
            col1, col2 = st.columns(2)
            if col1.button(T["gen_btn"], key="btn_url"):
                with st.spinner(T["requesting"]):
                    try:
                        opts = {
                            "add_subtitles": add_subtitles,
                            "model_name": selected_model,
                            "min_duration": min_duration,
                            "target_duration_percentage": target_duration_pct,
                        }
                        payload = {"url": url_in, "options": opts}
                        res = requests.post(f"{API_VIDEO_URL}/upload-url", json=payload)
                        if res.status_code == HTTPStatus.OK:
                            st.session_state.task_id = res.json()["task_id"]
                            st.success(
                                f"✅ {T['started'].format(id=st.session_state.task_id)}"
                            )
                            st.info(
                                f"👉 {T['tab_status']} 탭에서 진행 상황을 확인하세요!"
                            )
                            st.toast(f"Task Started: {st.session_state.task_id}")
                        else:
                            st.error(res.text)
                    except Exception as e:
                        st.error(str(e))

            if col2.button(T["dl_btn"], key="btn_dl"):
                st.info(T["dl_info"])
                with st.spinner(T["dl_spinner"]):
                    try:
                        payload = {"url": url_in}
                        res = requests.post(
                            f"{API_VIDEO_URL}/download-url", json=payload
                        )
                        if res.status_code == HTTPStatus.OK:
                            # Extract filename from header
                            cd = res.headers.get("content-disposition")
                            fname = "downloaded_video.mp4"
                            if cd:
                                search = re.search('filename="([^"]+)"', cd)
                                if search:
                                    fname = search.group(1)

                            st.success(T["dl_success"])
                            st.download_button(
                                label="📥 " + fname,
                                data=res.content,
                                file_name=fname,
                                mime="video/mp4",
                            )
                        else:
                            st.error(res.text)
                    except Exception as e:
                        st.error(e)


# --- Settings Tab ---
with tab_settings:
    with st.expander(T["model_sec"], expanded=True):
        # Fetch available models
        available_models = ["llama3"]
        try:
            res = requests.get(f"{API_URL}/api/v1/models")
            if res.status_code == HTTPStatus.OK:
                available_models = res.json().get("models", ["llama3"])
        except Exception as e:
            st.error(f"Failed to load models: {e}")
            pass

        # Model Selector
        cur_model = st.session_state.selected_model
        try:
            idx = available_models.index(cur_model)
        except ValueError:
            idx = 0

        new_model = st.selectbox(T["model_label"], available_models, index=idx)
        st.session_state.selected_model = new_model
        st.info(T["dl_hint"])

    with st.expander(T["proc_opts"], expanded=True):
        col_opts1, col_opts2 = st.columns(2)
        with col_opts1:
            st.session_state.add_subtitles = st.checkbox(
                T["add_subtitles"], value=False, help=T["add_subtitles_help"]
            )
        with col_opts2:
            target_pct_val = st.slider("Target Length (% of video)", 10, 50, 33, 5)
            st.session_state.target_duration_pct = target_pct_val

    with st.expander(T["const_opts"], expanded=True):
        st.session_state.min_duration = st.slider(
            "Minimum Video Duration (seconds)", 10, 300, 30, 10
        )

# --- Status & Queue Tab ---
with tab_status:
    t_id = st.session_state.task_id

    # 1. Active Task Status
    if t_id:
        st.subheader(f"{T['status_header']} (ID: {t_id})")

        col_status, col_stop = st.columns([3, 1])
        status_text = col_status.empty()

        if col_stop.button(T["stop_btn"], type="primary"):
            requests.post(f"{API_VIDEO_URL}/cancel/{t_id}")
            st.session_state.task_id = None
            st.rerun()

        p_bar = st.progress(0)
        col1, col2, col3 = st.columns(3)
        step_map = {
            "stt": col1.empty(),
            "llm": col2.empty(),
            "render": col3.empty(),
        }
        log_area = st.expander("Logs", expanded=True).empty()

        # Place the gallery button placeholder here
        gallery_btn_placeholder = st.empty()

        # Status Loop (Use while loop to avoid full page rerun flickering)
        # We update containers in place.

        is_running = True
        while is_running:
            try:
                r = requests.get(f"{API_VIDEO_URL}/status/{t_id}")
                if r.status_code == HTTPStatus.OK:
                    d = r.json()
                    status, steps, logs = (
                        d["status"],
                        d.get("steps", {}),
                        d.get("logs", []),
                    )

                    p_bar.progress(d.get("progress", 0))
                    status_text.info(f"Status: {status.upper()}")

                    if logs:
                        # Only update logs if changed to avoid heavy DOM updates (optional optimization)
                        log_area.code("\n".join(logs))

                    for k, v in step_map.items():
                        s = steps.get(k, "pending")
                        icon = (
                            "🟢"
                            if s == "completed"
                            else "🔵" if s == "processing" else "⚪"
                        )
                        v.metric(k.upper(), s, delta=icon)

                    if status in ["completed", "failed", "cancelled"]:
                        is_running = False
                        if status == "completed":
                            st.success("🎉 Completed!")
                            # Show button
                            if gallery_btn_placeholder.button(
                                T["go_gallery"],
                                type="primary",
                                use_container_width=True,
                            ):
                                st.switch_page("pages/2_📂_History.py")
                        elif status == "cancelled":
                            st.warning("Task Cancelled.")
                        elif status == "failed":
                            st.error(f"Task Failed: {d.get('error')}")

                    else:
                        time.sleep(1.0)  # Poll every 1s
                else:
                    # API error, maybe temporary
                    time.sleep(2.0)
            except Exception as e:
                # Connection error
                status_text.error(f"Connection error: {e}")
                time.sleep(2.0)

    # 2. Queue List
    st.subheader(T["queue_header"])
    if st.button(T["refresh_queue"]):
        st.rerun()
    try:
        q_res = requests.get(f"{API_VIDEO_URL}/queue/list")
        if q_res.status_code == HTTPStatus.OK:
            tasks = q_res.json()
            if not tasks:
                st.info(T["no_tasks"])
            else:
                for task in tasks:
                    c1, c2 = st.columns([4, 1])
                    c1.text(
                        f"ID: {task['task_id']} | {task['status'].upper()} | {task['progress']}% "
                    )
                    if c2.button(
                        T["cancel_btn"], key=f"del_{task['task_id']}", type="primary"
                    ):
                        requests.post(f"{API_VIDEO_URL}/cancel/{task['task_id']}")
                        st.rerun()
                    st.divider()
    except Exception as e:
        st.error(f"Failed to load queue: {e}")
