from http import HTTPStatus

import requests
import streamlit as st


@st.dialog("System Status")
def check_connectivity_dialog(api_url):
    st.write("Checking connection to backend...")
    try:
        res = requests.get(f"{api_url}/health")
        if res.status_code == HTTPStatus.OK:
            st.success(f"✅ Backend is Online! (Status: {res.status_code})")
        else:
            st.error(f"❌ Backend Error: {res.status_code}")
    except Exception as e:
        st.error(f"❌ Connection Failed: {e}")

    if st.button("Close"):
        st.rerun()


@st.dialog("Delete All History")
def delete_all_dialog(api_video_url):
    st.warning("Are you sure you want to delete ALL history and files?")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Yes, Delete All", type="primary"):
            try:
                requests.delete(f"{api_video_url}/delete-all")
                st.success("All history deleted!")
                st.rerun()
            except Exception as e:
                st.error(f"Error: {e}")
    with col2:
        if st.button("Cancel"):
            st.rerun()


@st.dialog("Delete Task")
def delete_task_dialog(api_video_url, task_id):
    st.warning(f"Are you sure you want to delete task {task_id}?")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Delete", type="primary"):
            try:
                requests.delete(f"{api_video_url}/delete/{task_id}")
                st.success("Task deleted!")
                st.rerun()
            except Exception as e:
                st.error(f"Error: {e}")
    with col2:
        if st.button("Cancel"):
            st.rerun()
