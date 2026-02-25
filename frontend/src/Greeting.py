import streamlit as st
from src.utils.load_messages import load_translations

# Initialize Session State Variables if not present
if "language" not in st.session_state:
    st.session_state.language = "KR"
if "history" not in st.session_state:
    st.session_state.history = []
if "task_id" not in st.session_state:
    st.session_state.task_id = None

st.set_page_config(page_title="Vito - Home", page_icon="✂️", layout="wide")


# --- Translations ---
T = load_translations(key=st.session_state.language, sub_key="greeting")


# --- Header ---
st.title(T["title"])
st.markdown(f"#### {T['subtitle']}")
st.divider()
st.markdown(T["welcome"])
st.markdown(T["desc_markdown"])

st.sidebar.success("Select a menu above.")
