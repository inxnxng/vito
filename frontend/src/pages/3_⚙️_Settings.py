import os
import time

import requests
import streamlit as st
from src.utils.dialogs import check_connectivity_dialog

API_URL = os.getenv("API_URL", "http://localhost:8000")
API_MODELS_URL = f"{API_URL}/api/v1/models"
API_VIDEO_URL = f"{API_URL}/api/v1/video"

st.set_page_config(page_title="Settings - Vito", layout="wide")

if "language" not in st.session_state:
    st.session_state.language = "KR"

TRANS = {
    "KR": {
        "header": "⚙️ 설정 (Settings)",
        "lang_sec": "언어 설정 (Language)",
        "conn_sec": "시스템 상태 (System Status)",
        "conn_btn": "서버 연결 확인",
        "conn_ok": "백엔드 온라인",
        "conn_err": "백엔드 오프라인",
        "queue_sec": "대기열 (Queue)",
        "llm_sec": "AI 모델 설정 (LLM)",
        "model_sel": "모델 선택",
        "pull_new": "새 모델 다운로드",
        "pull_btn": "다운로드 시작",
    },
    "EN": {
        "header": "⚙️ Settings",
        "lang_sec": "Language",
        "conn_sec": "System Status",
        "conn_btn": "Check Connectivity",
        "conn_ok": "Backend Online",
        "conn_err": "Backend Offline",
        "queue_sec": "Queue Status",
        "llm_sec": "AI Model Configuration",
        "model_sel": "Select Model",
        "pull_new": "Download New Model",
        "pull_btn": "Start Download",
    },
}

T = TRANS[st.session_state.language]

st.title(T["header"])

# 1. Language
st.subheader(T["lang_sec"])
lang = st.radio(
    "Language",
    ["Korean", "English"],
    index=0 if st.session_state.language == "KR" else 1,
)
st.session_state.language = "KR" if lang == "Korean" else "EN"

st.divider()

# 2. Connectivity
st.subheader(T["conn_sec"])
if st.button(T["conn_btn"]):
    check_connectivity_dialog(API_URL)

st.divider()

# 3. LLM Settings
st.subheader(T["llm_sec"])

available_models = ["llama3"]
try:
    models_res = requests.get(API_MODELS_URL)
    if models_res.status_code == 200:
        available_models = models_res.json().get("models", ["llama3"])
except Exception:
    pass

selected_model = st.selectbox(
    T["model_sel"], available_models, index=0 if "llama3" in available_models else 0
)
# Store selected model in session state so other pages can use it
st.session_state.selected_model = selected_model

new_model = st.text_input(T["pull_new"])
if st.button(T["pull_btn"]):
    if new_model:
        with st.spinner(f"Pulling {new_model}..."):
            try:
                res = requests.post(
                    f"{API_MODELS_URL}/pull", json={"model_name": new_model}
                )
                if res.status_code == 200:
                    st.success(f"Pulled {new_model}!")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error(res.text)
            except Exception as e:
                st.error(str(e))
