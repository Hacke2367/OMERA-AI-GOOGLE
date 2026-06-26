import streamlit as st

from src.components.gate import render_gate
from src.components.header import render_header
from src.components.left_pane import render_left_pane
from src.components.right_pane import render_right_pane
from src.utils.session import init_session_state
from src.utils.styles import inject_global_css

st.set_page_config(
    page_title="Omera AI Research Workspace",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="collapsed",
)

init_session_state()
inject_global_css()

if not st.session_state.current_user:
    render_gate()
else:
    render_header()
    left_col, right_col = st.columns([1, 1], gap="medium")
    with left_col:
        render_left_pane()
    with right_col:
        render_right_pane()
