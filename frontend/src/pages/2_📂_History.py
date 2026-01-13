import math
import os

import requests
import streamlit as st
from src.utils.dialogs import delete_all_dialog, delete_task_dialog

API_URL = os.getenv("API_URL", "http://localhost:8000")
PUBLIC_API_URL = os.getenv("PUBLIC_API_URL", "http://localhost:8000")
API_VIDEO_URL = f"{API_URL}/api/v1/video"

st.set_page_config(page_title="Gallery - Vito", layout="wide")

if "language" not in st.session_state:
    st.session_state.language = "KR"

TRANS = {
    "KR": {
        "header": "🖼️ 갤러리 (Gallery)",
        "no_history": "아직 생성된 작업이 없습니다.",
        "task_id": "작업 ID",
        "status": "상태",
        "files": "결과물",
        "view_video": "영상 보기",
        "delete": "삭제",
        "delete_all": "🗑️ 전체 기록 삭제",
        "confirm_delete_all": "정말로 모든 기록과 파일을 삭제하시겠습니까?",
        "original_video": "원본 영상",
        "short_video": "숏폼 결과물",
        "page": "페이지",
    },
    "EN": {
        "header": "🖼️ Gallery",
        "no_history": "No history available.",
        "task_id": "Task ID",
        "status": "Status",
        "files": "Files",
        "view_video": "View Video",
        "delete": "Delete",
        "delete_all": "🗑️ Delete All History",
        "confirm_delete_all": "Are you sure you want to delete all history and files?",
        "original_video": "Original Video",
        "short_video": "Generated Shorts",
        "page": "Page",
    },
}
T = TRANS[st.session_state.language]

st.title(T["header"])

# Actions Row
col_h1, col_h2 = st.columns([4, 1])
with col_h2:
    if st.button(T["delete_all"], type="primary"):
        delete_all_dialog(API_VIDEO_URL)

# Fetch History from Backend
history_data = []
try:
    res = requests.get(f"{API_VIDEO_URL}/history")
    if res.status_code == 200:
        history_data = res.json()
        # Ensure sorting (newest first)
        history_data.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    else:
        st.error(f"Failed to load history: {res.status_code}")
except Exception as e:
    st.error(f"Backend offline: {e}")

if not history_data:
    st.info(T["no_history"])
else:
    # Pagination Logic
    ITEMS_PER_PAGE = 5
    total_items = len(history_data)
    total_pages = math.ceil(total_items / ITEMS_PER_PAGE)

    col_p1, col_p2 = st.columns([5, 1])
    with col_p2:
        page = st.number_input(T["page"], min_value=1, max_value=total_pages, value=1)

    start_idx = (page - 1) * ITEMS_PER_PAGE
    end_idx = start_idx + ITEMS_PER_PAGE
    current_items = history_data[start_idx:end_idx]

    for task in current_items:
        t_id = task.get("task_id", task.get("video_id", "Unknown"))
        status = task.get("status", "Unknown")
        created = task.get("created_at", "N/A")

        # Get filename
        meta = task.get("metadata", {})
        source_info = meta.get("source", {})
        filename = (
            source_info.get("filename") or source_info.get("url") or "Unknown File"
        )

        # Determine icon based on status
        icon = "🟢" if status == "completed" else "🔴" if status == "failed" else "⚪"

        with st.expander(
            f"{icon} {filename} ({t_id[:8]}...) - {status.upper()}", expanded=False
        ):
            col_info, col_del = st.columns([5, 1])
            with col_info:
                st.caption(f"ID: {t_id} | Created: {created}")
            with col_del:
                if st.button(T["delete"], key=f"del_{t_id}"):
                    delete_task_dialog(API_VIDEO_URL, t_id)

            if status == "completed":

                # Show Original Video if available
                original_url_raw = task.get("original_url")

                # Helper to format URL
                def format_url(path_str):
                    if not path_str:
                        return None
                    if path_str.startswith("http"):
                        return path_str
                    # remove leading slash if PUBLIC_API_URL has trailing slash
                    clean_path = path_str.lstrip("/")
                    return f"{PUBLIC_API_URL}/{clean_path}"

                # Layout: Original (Left) | Shorts (Right)
                c_orig, c_shorts = st.columns([1, 2])

                with c_orig:
                    st.markdown(f"**{T['original_video']}**")
                    if original_url_raw:
                        st.video(format_url(original_url_raw))
                    else:
                        st.info("Original video not available.")

                with c_shorts:
                    st.markdown(f"**{T['short_video']}**")
                    candidates = task.get("candidates", [])
                    output_files = task.get("output_files", [])

                    # Prioritize candidates structure if available
                    if candidates:
                        cols = st.columns(min(len(candidates), 2))
                        for idx, c in enumerate(candidates):
                            with cols[idx % 2]:
                                video_url = format_url(c.get("video_path"))
                                if video_url:
                                    st.video(video_url, width=300)
                                    # Show selection status or button
                                    if c.get("selected"):
                                        st.success("✅ Selected")
                                    else:
                                        label = (
                                            "🌟 Combined Summary"
                                            if c.get("id") == 999
                                            else f"Short #{c.get('id')}"
                                        )
                                        st.caption(label)

                    elif output_files:
                        cols = st.columns(min(len(output_files), 2))
                        for idx, f_path in enumerate(output_files):
                            with cols[idx % 2]:
                                video_url = format_url(f_path)
                                if video_url:
                                    st.video(video_url)
                                    st.caption(f"Short #{idx+1}")
            elif status == "failed":
                st.error(f"Error: {task.get('error')}")
            else:
                st.info("Processing...")
