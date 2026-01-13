import streamlit as st

# Initialize Session State Variables if not present
if "language" not in st.session_state:
    st.session_state.language = "KR"
if "history" not in st.session_state:
    st.session_state.history = []
if "task_id" not in st.session_state:
    st.session_state.task_id = None

st.set_page_config(page_title="Vito - Home", page_icon="✂️", layout="wide")

TRANS = {
    "KR": {
        "title": "✂️ Vito",
        "subtitle": "AI 기반 숏폼 자동 생성기",
        "welcome": "### 👋 환영합니다!",
        "desc_markdown": """
        **Vito**는 긴 영상을 AI로 분석하여 숏폼(Shorts)으로 변환해주는 서비스입니다.

        #### 🚀 주요 기능
        1.  **하이라이트 추출**: LLM(Llama 3)이 대본을 분석하여 가장 재미있는 구간을 찾습니다.
        2.  **스마트 크롭**: 얼굴 인식 기술(MediaPipe)로 화자를 9:16 화면 중앙에 배치합니다.
        3.  **자동 자막**: (예정) 음성을 분석하여 자막을 생성합니다.

        #### 💡 사용 방법
        1.  **⚙️ Settings** 메뉴에서 언어와 AI 모델을 설정하세요.
        2.  **✨ Generate** 메뉴에서 영상(파일/URL)을 업로드하세요.
        3.  **📂 History** 메뉴에서 완료된 작업물을 확인하세요.
        """,
    },
    "EN": {
        "title": "✂️ Vito",
        "subtitle": "AI-powered Automated Shorts Generator",
        "welcome": "### 👋 Welcome!",
        "desc_markdown": """
        **Vito** is an AI-powered service that converts long videos into Shorts.

        #### 🚀 Key Features
        1.  **Highlight Extraction**: LLM (Llama 3) analyzes transcripts to find interesting segments.
        2.  **Smart Crop**: Face tracking (MediaPipe) keeps the speaker centered in 9:16 ratio.
        3.  **Auto Subtitles**: (Coming Soon) Automatically generates subtitles.

        #### 💡 How to Use
        1.  Configure Language & Model in **⚙️ Settings**.
        2.  Upload video in **✨ Generate**.
        3.  View results in **📂 History**.
        """,
    },
}

T = TRANS[st.session_state.language]

st.title(T["title"])
st.markdown(f"#### {T['subtitle']}")
st.divider()
st.markdown(T["welcome"])
st.markdown(T["desc_markdown"])

st.sidebar.success("Select a menu above.")
