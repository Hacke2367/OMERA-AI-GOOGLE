import os

import streamlit as st
from openai import OpenAI

from src.services.db import document_exists, similarity_search
from src.services.rag import embed_and_store_chunks, extract_and_chunk_pdf

_mistral = OpenAI(
    api_key=os.environ["MISTRAL_API"],
    base_url="https://api.mistral.ai/v1",
)

_MODEL_OPTIONS: dict[str, str] = {
    "Mistral Small": "mistral-small-latest",
    "Mistral Large": "mistral-large-latest",
}

_SYSTEM_PROMPTS: dict[str, str] = {
    "A": "You are a helpful, precise executive research assistant.",
    "B": (
        "You are an expert analyst. You have been provided extracted context from the "
        "user's document below. Use this document context as your primary foundation, "
        "BUT you are fully permitted to synthesize this with your broader general world "
        "knowledge to give the user a comprehensive, highly insightful answer. If the "
        "document contradicts real-world facts, gently point it out."
    ),
    "C": (
        "You are a strict document parser. You have been given extracted chunks from a "
        "PDF below. Answer the user's prompt STRICTLY and EXCLUSIVELY using the facts "
        "contained within these chunks. Do NOT assume, extrapolate, or use outside "
        "training data. If the answer cannot be directly derived from the provided text, "
        "respond verbatim with: 'This specific information is not mentioned in the "
        "uploaded document.'"
    ),
}


def render_right_pane() -> None:
    """Render the right viewport: PDF uploader, action bar, and AI chat."""
    st.markdown('<div class="omera-panel-title">🤖 AI Assistant</div>', unsafe_allow_html=True)

    _render_model_selector()

    _handle_pdf_upload()

    if st.session_state.active_pdf:
        _render_action_bar()

    _render_bridge_badge()

    for message in st.session_state.chat_history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if user_input := st.chat_input("Ask anything..."):
        _handle_chat_input(user_input)


def _render_model_selector() -> None:
    """Render the LLM model dropdown and persist the choice in session state."""
    labels = list(_MODEL_OPTIONS)
    ids = list(_MODEL_OPTIONS.values())
    current = st.session_state.selected_model
    index = ids.index(current) if current in ids else 0
    choice = st.selectbox("🧠 Model", labels, index=index, key="model_select")
    st.session_state.selected_model = _MODEL_OPTIONS[choice]


def _handle_pdf_upload() -> None:
    """Render file uploader and process new PDF uploads."""
    uploaded_file = st.file_uploader("Upload PDF", type=["pdf"], key="pdf_uploader")
    if uploaded_file and uploaded_file.name != st.session_state.active_pdf:
        with st.spinner(f"Processing {uploaded_file.name}..."):
            try:
                if document_exists(st.session_state.current_user, uploaded_file.name):
                    st.info(f"📄 {uploaded_file.name} is already loaded — reusing existing vectors.")
                else:
                    chunks = extract_and_chunk_pdf(uploaded_file)
                    embed_and_store_chunks(chunks, uploaded_file.name, st.session_state.current_user)
                    st.success(f"✅ {uploaded_file.name} loaded successfully!")
                st.session_state.active_pdf = uploaded_file.name
                st.session_state.pdf_chunks_loaded = True
                st.session_state.summary_text = None
                st.session_state.translation_text = None
            except ValueError as exc:
                st.error(f"📄 {exc}")
            except Exception as exc:
                st.error(f"⚠️ Upload failed ({type(exc).__name__}): {exc}")


def _render_action_bar() -> None:
    """Render the contextual PDF toolbelt (toggle + action buttons + expanders)."""
    st.caption(f"📄 Active: **{st.session_state.active_pdf}**")
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        st.session_state.stick_on_pdf = st.toggle(
            "Stick on PDF (Strict RAG)", value=st.session_state.stick_on_pdf
        )
    with col2:
        if st.button("📑 Summarize", use_container_width=True):
            _run_summarize()
    with col3:
        if st.button("🌐 Translate", use_container_width=True):
            _run_translate()

    if st.session_state.summary_text:
        with st.expander(f"📑 Executive Summary: {st.session_state.active_pdf}", expanded=True):
            st.markdown(st.session_state.summary_text)

    if st.session_state.translation_text:
        with st.expander(f"🌐 English Translation: {st.session_state.active_pdf}", expanded=True):
            st.markdown(st.session_state.translation_text)


def _render_bridge_badge() -> None:
    """Render the dismissible web-snippet attachment badge above the chat."""
    if not st.session_state.bridge_context_queue:
        return
    count = len(st.session_state.bridge_context_queue)
    col1, col2 = st.columns([4, 1])
    with col1:
        st.success(f"📎 {count} Web Snippet{'s' if count > 1 else ''} attached to next message")
    with col2:
        if st.button("✕ Clear", key="clear_bridge"):
            st.session_state.bridge_context_queue = []
            st.rerun()


def _handle_chat_input(user_input: str) -> None:
    """Route user input through the tri-state engine and stream the reply."""
    display_input = user_input
    if st.session_state.bridge_context_queue:
        bridge_text = "\n\n".join(st.session_state.bridge_context_queue)
        augmented_input = f"[Web Context]\n{bridge_text}\n\n[User Question]\n{user_input}"
        st.session_state.bridge_context_queue = []
    else:
        augmented_input = user_input

    st.session_state.chat_history.append({"role": "user", "content": display_input})
    with st.chat_message("user"):
        st.markdown(display_input)

    context_chunks: list[str] = []
    if st.session_state.active_pdf:
        context_chunks = similarity_search(
            user_input, st.session_state.current_user, st.session_state.active_pdf
        )
        state = "C" if st.session_state.stick_on_pdf else "B"
    else:
        state = "A"

    system_prompt = _SYSTEM_PROMPTS[state]
    if context_chunks:
        system_prompt += "\n\n[DOCUMENT CONTEXT]\n" + "\n---\n".join(context_chunks)

    history_slice = st.session_state.chat_history[-6:]
    chat_msgs = []
    for i, m in enumerate(history_slice):
        role = "assistant" if m["role"] == "assistant" else "user"
        text = augmented_input if i == len(history_slice) - 1 else m["content"]
        chat_msgs.append({"role": role, "content": text})

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            reply = _generate_reply(chat_msgs, system_prompt)
            st.markdown(reply)

    st.session_state.chat_history.append({"role": "assistant", "content": reply})


def _generate_reply(messages: list, system_prompt: str) -> str:
    """Call Mistral and return the reply text, mapping failures to clean messages.

    Args:
        messages: List of OpenAI-format chat turns (sliding-window history).
        system_prompt: System instruction for the active chat state.

    Returns:
        The model reply, or a user-friendly error string on failure.
    """
    try:
        response = _mistral.chat.completions.create(
            model=st.session_state.selected_model,
            messages=[{"role": "system", "content": system_prompt}] + messages,
        )
        return response.choices[0].message.content or "⚠️ No response generated. Please try again."
    except Exception as exc:
        detail = str(exc)
        if "429" in detail or "rate limit" in detail.lower():
            return (
                "⚠️ Free-tier rate limit hit. "
                "Wait a moment and retry, or switch the model above."
            )
        return f"⚠️ Model error ({type(exc).__name__}). Please try again or switch the model above."


def _run_summarize() -> None:
    """Call Gemini to produce an executive summary of the active PDF."""
    chunks = similarity_search(
        "summarize the document",
        st.session_state.current_user,
        st.session_state.active_pdf,
        k=8,
    )
    if not chunks:
        st.warning("No content retrieved for summarization.")
        return
    context = "\n---\n".join(chunks)
    st.session_state.summary_text = _mistral.chat.completions.create(
        model=st.session_state.selected_model,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an executive document summarizer. Extract and structure: "
                    "Key Takeaways, Critical Dates, Core Financial/Legal Figures, and Overall Conclusion."
                ),
            },
            {"role": "user", "content": f"Summarize this document:\n\n{context}"},
        ],
    ).choices[0].message.content or ""
    st.rerun()


def _run_translate() -> None:
    """Detect source language and translate the active PDF to English."""
    chunks = similarity_search(
        "translate document",
        st.session_state.current_user,
        st.session_state.active_pdf,
        k=8,
    )
    if not chunks:
        st.warning("No content retrieved for translation.")
        return
    context = "\n---\n".join(chunks)
    st.session_state.translation_text = _mistral.chat.completions.create(
        model=st.session_state.selected_model,
        messages=[
            {
                "role": "system",
                "content": (
                    "Detect the source language. Translate the core document accurately "
                    "into clean, professional corporate English."
                ),
            },
            {"role": "user", "content": context},
        ],
    ).choices[0].message.content or ""
    st.rerun()
