import math
import os

import requests
import streamlit as st
from src.utils.dialogs import delete_all_dialog, delete_task_dialog

# --- Config ---
API_URL = os.getenv("API_URL", "http://localhost:8000")
PUBLIC_API_URL = os.getenv("PUBLIC_API_URL", "http://localhost:8000")
API_VIDEO_URL = f"{API_URL}/api/v1/video"

st.set_page_config(page_title="Gallery - Vito", layout="wide")

if "language" not in st.session_state:
    st.session_state.language = "KR"

# --- Translations ---
TRANS = {
    "KR": {
        "header": "📂 히스토리 (History)",
        "subheader": "생성된 숏폼 영상과 작업 기록을 관리합니다.",
        "search_placeholder": "🔍 파일명 또는 작업 ID로 검색...",
        "no_history": "아직 생성된 작업이 없습니다.",
        "task_id": "작업 ID",
        "status": "상태",
        "files": "결과물",
        "view_video": "영상 보기",
        "delete": "삭제",
        "delete_all": "🗑️ 전체 기록 삭제",
        "confirm_delete_all": "정말로 모든 기록과 파일을 삭제하시겠습니까?",
        "original_video": "원본 영상",
        "short_video": "생성된 숏폼",
        "page": "페이지",
        "tab_result": "🎥 결과물 확인",
        "tab_details": "📄 상세 정보 & 로그",
        "tab_transcript": "📝 자막 스크립트",
        "download_video": "영상 다운로드",
        "download_srt": "자막 다운로드",
        "created_at": "생성일",
        "duration": "길이",
        "model": "사용 모델",
        "unknown_file": "알 수 없는 파일",
        "selected_best": "🏆 AI 추천",
        "summary": "✨ 요약본",
    },
    "EN": {
        "header": "📂 History",
        "subheader": "Manage your generated shorts and tasks.",
        "search_placeholder": "🔍 Search by filename or Task ID...",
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
        "tab_result": "🎥 Results",
        "tab_details": "📄 Details & Logs",
        "tab_transcript": "📝 Transcript",
        "download_video": "Download Video",
        "download_srt": "Download SRT",
        "created_at": "Created At",
        "duration": "Duration",
        "model": "Model",
        "unknown_file": "Unknown File",
        "selected_best": "🏆 AI Recommended",
        "summary": "✨ Summary",
    },
}
T = TRANS[st.session_state.language]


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


# --- Main Layout ---
st.title(T["header"])
st.markdown(T["subheader"])
st.divider()

# 1. Fetch Data
history_data = []
try:
    res = requests.get(f"{API_VIDEO_URL}/history")
    if res.status_code == 200:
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
            c2.markdown(f"**🤖 {T['model']}**: `{model_name}`")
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
                                        f"⏱ {h.get('start',0):.1f}s - {h.get('end',0):.1f}s | Score: {h.get('score',0):.2f}"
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
