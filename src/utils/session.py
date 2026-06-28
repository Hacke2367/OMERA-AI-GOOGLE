import streamlit as st


def init_session_state() -> None:
    """Initialize all required session state keys with safe default values."""
    defaults: dict = {
        "current_user": None,
        "chat_history": [],
        "active_pdf": None,
        "pdf_chunks_loaded": False,
        "bridge_context_queue": [],
        "stick_on_pdf": False,
        "summary_text": None,
        "translation_text": None,
        "selected_model": "mistral-small-latest",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
