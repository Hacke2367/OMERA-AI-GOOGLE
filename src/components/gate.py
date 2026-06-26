import streamlit as st

_PROFILES: list[str] = ["Omera", "Boss", "User_3", "User_4"]


def render_gate() -> None:
    """Render the zero-password identity gate landing screen."""
    st.markdown("<br><br>", unsafe_allow_html=True)
    _, center, _ = st.columns([1, 1.6, 1])
    with center:
        with st.container(border=True):
            st.markdown(
                """
                <div style="text-align:center">
                  <div class="omera-wordmark">OMERA</div>
                  <div class="omera-sub">AI Research Workspace &middot; select your profile to continue</div>
                </div>
                <br>
                """,
                unsafe_allow_html=True,
            )
            for profile in _PROFILES:
                if st.button(
                    f"👤   {profile}",
                    key=f"gate_{profile}",
                    use_container_width=True,
                ):
                    st.session_state.current_user = profile
                    st.rerun()
