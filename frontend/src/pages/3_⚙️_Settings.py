import os
import time
from http import HTTPStatus

import requests
import streamlit as st
from src.utils.dialogs import check_connectivity_dialog
from src.utils.load_messages import load_translations

API_URL = os.getenv("API_URL", "http://localhost:8000")
API_MODELS_URL = f"{API_URL}/api/v1/models"
API_VIDEO_URL = f"{API_URL}/api/v1/video"

st.set_page_config(page_title="Settings - Vito", layout="wide")

if "language" not in st.session_state:
    st.session_state.language = "KR"

# --- Translations ---
T = load_translations(key=st.session_state.language, sub_key="settings")

# --- Header ---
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

# Fetch saved model from backend
saved_model = None
try:
    response = requests.get(f"{API_URL}/api/v1/settings/llm_model")
    if response.status_code == HTTPStatus.OK:
        saved_model = response.json().get("model_name")
except Exception as e:
    st.error(f"Error fetching saved model: {e}")


available_models = ["llama3"]
try:
    models_res = requests.get(API_MODELS_URL)
    if models_res.status_code == HTTPStatus.OK:
        available_models = models_res.json().get("models", ["llama3"])
except Exception:
    pass

# Determine the default index for the selectbox
default_index = 0
if saved_model and saved_model in available_models:
    default_index = available_models.index(saved_model)
elif "llama3" in available_models:
    default_index = available_models.index("llama3")

selected_model = st.selectbox(
    T["model_sel"], available_models, index=default_index, key="llm_model_selector"
)
# Store selected model in session state so other pages can use it
st.session_state.selected_model = selected_model

# Check if the selected model has changed from the last saved state
if (
    "last_saved_llm_model" not in st.session_state
    or st.session_state.last_saved_llm_model != selected_model
):
    try:
        save_res = requests.post(
            f"{API_URL}/api/v1/settings/llm_model", json={"model_name": selected_model}
        )
        if save_res.status_code == HTTPStatus.OK:
            st.session_state.last_saved_llm_model = selected_model
            st.success(f"LLM model saved as {selected_model}")
        else:
            st.error(f"Failed to save LLM model setting: {save_res.text}")
    except Exception as e:
        st.error(f"Error saving LLM model setting: {e}")

new_model = st.text_input(T["pull_new"])
if st.button(T["pull_btn"]):
    if new_model:
        with st.spinner(f"Pulling {new_model}..."):
            try:
                res = requests.post(
                    f"{API_MODELS_URL}/pull", json={"model_name": new_model}
                )
                if res.status_code == HTTPStatus.OK:
                    st.success(f"Pulled {new_model}!")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error(res.text)
            except Exception as e:
                st.error(str(e))
