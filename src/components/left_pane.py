import streamlit as st
from src.services.search import search_web


def render_left_pane() -> None:
    """Render the left viewport: DuckDuckGo-powered SERP."""
    st.markdown('<div class="omera-panel-title">🔍 Web Search</div>', unsafe_allow_html=True)
    query = st.text_input(
        "Search the web...",
        key="search_query",
        placeholder="Enter your search query",
        label_visibility="collapsed",
    )

    if query:
        with st.spinner("Searching..."):
            results = search_web(query)

        if results:
            for result in results:
                _render_result_card(result)
        else:
            st.info("No results found. Try a different query.")


def _render_result_card(result: dict) -> None:
    """Render a single search result as a Google-style card.

    Args:
        result: Dict with keys 'title', 'href', 'body' from DuckDuckGo.
    """
    with st.container(border=True):
        st.markdown(f"**[{result.get('title', 'No Title')}]({result.get('href', '#')})**")
        st.caption(f"🔗 {result.get('href', '')}")
        st.write(result.get("body", ""))
        if st.button(
            "↗ Use as Context",
            key=f"bridge_{result.get('href', '')}",
            type="secondary",
        ):
            snippet = (
                f"Source Web Snippet ({result.get('href', '')}): {result.get('body', '')}"
            )
            st.session_state.bridge_context_queue.append(snippet)
            st.rerun()
