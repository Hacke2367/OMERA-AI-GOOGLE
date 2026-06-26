import streamlit as st


def render_header() -> None:
    """Render the slim Omera brand bar: wordmark, user pill, and New Chat."""
    user = st.session_state.current_user
    initial = user[0].upper() if user else "?"

    bar, action = st.columns([5, 1])
    with bar:
        st.markdown(
            f"""
            <div class="omera-header">
              <span class="omera-brand">&#10022; OMERA</span>
              <span class="omera-userpill">
                <span class="omera-avatar">{initial}</span>{user}
              </span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with action:
        if st.button("＋ New Chat", key="new_chat", use_container_width=True):
            st.session_state.chat_history = []
            st.rerun()
