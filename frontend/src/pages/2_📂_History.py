import math
import os
from http import HTTPStatus

import pandas as pd
import requests
import streamlit as st
from src.utils.dialogs import delete_all_dialog, delete_task_dialog
from src.utils.load_messages import load_translations

# --- Config ---
API_URL = os.getenv("API_URL", "http://localhost:8000")
PUBLIC_API_URL = os.getenv("PUBLIC_API_URL", "http://localhost:8000")
API_VIDEO_URL = f"{API_URL}/api/v1/video"

st.set_page_config(page_title="Gallery - Vito", layout="wide")

if "language" not in st.session_state:
    st.session_state.language = "KR"

# --- Translations ---
T = load_translations(key=st.session_state.language, sub_key="history")


# --- Helper Functions ---
def format_url(path_str):
    if not path_str:
        return None
    if path_str.startswith("http"):
        return path_str
    clean_path = path_str.lstrip("/")
    return f"{PUBLIC_API_URL}/{clean_path}"


def get_status_icon(status):
    if status == "completed":
        return "🟢"
    if status == "failed":
        return "🔴"
    if status == "processing":
        return "🔵"
    return "⚪"


def format_timestamp(seconds: float) -> str:
    """Formats seconds into MM:SS."""
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{minutes:02}:{secs:02}"


def transcript_to_text(transcript: list[dict]) -> str:
    lines = []
    for seg in transcript:
        try:
            start = float(seg.get("start", 0))
            end = float(seg.get("end", 0))
            text = (seg.get("text") or "").strip()
            lines.append(f"[{start:06.2f}-{end:06.2f}] {text}")
        except Exception:
            continue
    return "\n".join(lines)


# --- Main Layout ---
st.title(T["header"])
st.markdown(T["subheader"])
st.divider()

# 1. Fetch Data
history_data = []
try:
    res = requests.get(f"{API_VIDEO_URL}/history")
    if res.status_code == HTTPStatus.OK:
        history_data = res.json()
        history_data.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    else:
        st.error(f"Failed to load history: {res.status_code}")
except Exception as e:
    st.error(f"Backend offline: {e}")

# 2. Search & Controls
if not history_data:
    st.info(T["no_history"])
else:
    col_search, col_del_all = st.columns([4, 1])
    with col_search:
        search_query = st.text_input(
            "", placeholder=T["search_placeholder"], label_visibility="collapsed"
        )
    with col_del_all:
        if st.button(T["delete_all"], type="primary", use_container_width=True):
            delete_all_dialog(API_VIDEO_URL)

    # 3. Filtering
    filtered_data = history_data
    if search_query:
        query = search_query.lower()
        filtered_data = [
            t
            for t in history_data
            if query in t.get("task_id", "").lower()
            or query
            in (t.get("metadata", {}).get("source", {}).get("filename") or "").lower()
        ]

    # 4. Pagination
    if "current_page" not in st.session_state:
        st.session_state.current_page = 1

    ITEMS_PER_PAGE = 5
    total_items = len(filtered_data)
    total_pages = math.ceil(total_items / ITEMS_PER_PAGE) if total_items > 0 else 1

    # Ensure current_page is within bounds
    if st.session_state.current_page > total_pages:
        st.session_state.current_page = total_pages
    if st.session_state.current_page < 1:
        st.session_state.current_page = 1

    # Pagination UI
    col_info, col_prev, col_page_num, col_next = st.columns([4, 1, 2, 1])
    with col_info:
        st.caption(f"Total {total_items} items")

    with col_prev:
        if st.button(
            "⬅️", disabled=(st.session_state.current_page <= 1), use_container_width=True
        ):
            st.session_state.current_page -= 1
            st.rerun()

    with col_page_num:
        st.markdown(
            f"<p style='text-align: center; margin-top: 5px;'><b>{st.session_state.current_page}</b> / {total_pages}</p>",
            unsafe_allow_html=True,
        )

    with col_next:
        if st.button(
            "➡️",
            disabled=(st.session_state.current_page >= total_pages),
            use_container_width=True,
        ):
            st.session_state.current_page += 1
            st.rerun()

    start_idx = (st.session_state.current_page - 1) * ITEMS_PER_PAGE
    end_idx = start_idx + ITEMS_PER_PAGE
    current_items = filtered_data[start_idx:end_idx]

    # 5. List Rendering
    for task in current_items:
        t_id = task.get("task_id", task.get("video_id", "Unknown"))
        status = task.get("status", "Unknown")
        created = task.get("created_at", "N/A")[:16].replace("T", " ")

        meta = task.get("metadata", {})
        source_info = meta.get("source", {})
        filename = (
            source_info.get("filename") or source_info.get("url") or T["unknown_file"]
        )

        # Options used
        options = meta.get("options", {})
        model_name = options.get("model_name", "N/A")

        icon = get_status_icon(status)

        # Expandable Card
        with st.expander(
            f"{icon}  **{filename}**  Hashtag#`{t_id[:6]}`", expanded=False
        ):
            # Header Info
            c1, c2, c3, c4 = st.columns([2, 2, 2, 1])
            c1.markdown(f"**📅 {T['created_at']}**: {created}")
            c2.markdown(f"**🦾 {T['model']}**: `{model_name}`")
            c3.markdown(f"**DATA**: `{status.upper()}`")
            with c4:
                if st.button(T["delete"], key=f"del_{t_id}", type="secondary"):
                    delete_task_dialog(API_VIDEO_URL, t_id)

            # Content Tabs
            if status == "completed":
                tab_res, tab_transcript, tab_det = st.tabs(
                    [T["tab_result"], T["tab_transcript"], T["tab_details"]]
                )

                with tab_res:
                    # 1. Original Video
                    st.markdown(f"### {T['original_video']}")
                    original_url = format_url(task.get("original_url"))
                    if original_url:
                        st.video(original_url)
                    else:
                        st.info("Original video link expired or unavailable.")

                    st.divider()

                    # 2. Generated Shorts
                    st.markdown(f"### {T['short_video']}")

                    # Separate SRT files from Video files
                    output_files = task.get("output_files", [])
                    srt_files = [f for f in output_files if f.endswith(".srt")]
                    video_files_list = [f for f in output_files if f.endswith(".mp4")]

                    candidates = task.get("candidates", [])

                    # Common SRT download (if any SRT exists for the task)
                    srt_url = None
                    if srt_files:
                        srt_url = format_url(
                            srt_files[0]
                        )  # Assuming one SRT per task usually
                        st.link_button(f"📥 {T['download_srt']}", srt_url)

                    # Display Candidates Grid
                    if candidates:
                        cols = st.columns(2)
                        for idx, cand in enumerate(candidates):
                            c_idx = idx % 2
                            with cols[c_idx]:
                                with st.container(border=True):
                                    v_path = cand.get("video_path")
                                    v_url = format_url(v_path)
                                    is_summary = cand.get("id") == 999

                                    # Title Badge
                                    if is_summary:
                                        st.markdown(f"#### {T['summary']}")
                                    else:
                                        st.markdown(f"#### Short #{cand.get('id')}")

                                    if v_url:
                                        st.video(v_url)
                                        # Download Button
                                        st.link_button(
                                            f"📥 {T['download_video']}", v_url
                                        )
                                    else:
                                        st.error("File missing")

                                    # Metadata for this short
                                    h = cand.get("highlight", {})
                                    st.caption(
                                        f"⏱ {h.get('start', 0):.1f}s - {h.get('end', 0):.1f}s | Score: {h.get('score', 0):.2f}"
                                    )
                                    st.text(h.get("reason", ""))
                    elif video_files_list:
                        # Fallback if no candidate structure
                        cols = st.columns(2)
                        for idx, v_path in enumerate(video_files_list):
                            with cols[idx % 2]:
                                with st.container(border=True):
                                    v_url = format_url(v_path)
                                    st.video(v_url)
                                    st.link_button(f"📥 {T['download_video']}", v_url)

                with tab_transcript:
                    output_files = task.get("output_files", []) or []
                    original_srt = f"/outputs/{t_id}.srt"
                    corrected_srt = f"/outputs/{t_id}_corrected.srt"

                    original_transcript = task.get("transcript") or []
                    corrected_transcript = task.get("transcript_corrected") or []

                    has_corrected = bool(corrected_transcript)
                    if has_corrected:
                        view = st.radio(
                            T["subtitle_view"],
                            options=[T["subtitle_view_corrected"], T["subtitle_view_original"]],
                            horizontal=True,
                            key=f"subtitle_view_{t_id}",
                        )
                        if view == T["subtitle_view_corrected"]:
                            transcript = corrected_transcript
                            target = "corrected"
                        else:
                            transcript = original_transcript
                            target = "original"
                    else:
                        transcript = original_transcript
                        target = "original"

                    c1, c2 = st.columns([3, 1])
                    with c1:
                        if transcript:
                            st.markdown(f"#### {T['subtitle_edit_header']}")
                            df = pd.DataFrame(transcript)
                            for col in ["start", "end", "text"]:
                                if col not in df.columns:
                                    df[col] = "" if col == "text" else 0.0
                            df = df[["start", "end", "text"]]

                            edited = st.data_editor(
                                df,
                                use_container_width=True,
                                hide_index=True,
                                num_rows="fixed",
                                disabled=["start", "end"],
                                column_config={
                                    "start": st.column_config.NumberColumn(format="%.2f"),
                                    "end": st.column_config.NumberColumn(format="%.2f"),
                                },
                                key=f"subtitle_editor_{t_id}_{target}",
                            )

                            if st.button(
                                T["subtitle_save_btn"],
                                key=f"subtitle_save_{t_id}_{target}",
                                type="primary",
                            ):
                                with st.spinner(T["subtitle_saving"]):
                                    try:
                                        payload = {
                                            "target": target,
                                            "texts": edited["text"]
                                            .fillna("")
                                            .astype(str)
                                            .tolist(),
                                        }
                                        r = requests.post(
                                            f"{API_VIDEO_URL}/subtitles/update/{t_id}",
                                            json=payload,
                                            timeout=60,
                                        )
                                        if r.status_code == HTTPStatus.OK:
                                            st.success(T["subtitle_saved"])
                                            st.rerun()
                                        else:
                                            st.error(
                                                f"{T['subtitle_save_failed']}: {r.text}"
                                            )
                                    except Exception as e:
                                        st.error(f"{T['subtitle_save_failed']}: {e}")
                        else:
                            st.info(T["no_transcript"])

                    with c2:
                        st.caption(T["subtitle_edit_hint"])

                        if original_srt in output_files:
                            st.link_button(
                                f"📥 {T['download_srt']}", format_url(original_srt)
                            )
                        if corrected_srt in output_files:
                            st.link_button(
                                f"📥 {T['download_srt_corrected']}",
                                format_url(corrected_srt),
                            )

                        st.divider()

                        if st.button(
                            T["ai_fix_btn"], key=f"ai_fix_{t_id}", type="primary"
                        ):
                            with st.spinner(T["ai_fixing"]):
                                try:
                                    r = requests.post(
                                        f"{API_VIDEO_URL}/subtitles/correct/{t_id}",
                                        timeout=180,
                                    )
                                    if r.status_code == HTTPStatus.OK:
                                        st.success(T["ai_fixed"])
                                        st.rerun()
                                    else:
                                        st.error(f"{T['ai_fix_failed']}: {r.text}")
                                except Exception as e:
                                    st.error(f"{T['ai_fix_failed']}: {e}")

                with tab_det:
                    st.json(task)

            elif status == "failed":
                st.error(f"Task Failed: {task.get('error')}")
                st.json(task)
            else:
                st.info(f"Processing... Progress: {task.get('progress', 0)}%")
                st.progress(task.get("progress", 0))
                with st.expander("Logs"):
                    st.code("\n".join(task.get("logs", [])))
