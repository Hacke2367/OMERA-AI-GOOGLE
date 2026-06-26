# Spec: Phase 2 — The Right Viewport (Pure Chat Engine)
**Version:** 1.0.0 | **Component:** `src/components/right_pane.py`
**Status:** Ready for Implementation

---

## 1. Problem Statement

After Phase 1, the left pane has a working SERP. The right column is still empty. Phase 2 establishes the foundational chat interface — a standard conversational AI that works before any PDF is involved. This is intentional: the chat engine must be validated in its simplest form (State A — pure LLM) before Phases 3 and 4 layer in document-awareness and RAG routing.

Without Phase 2, there is no user-facing AI at all — the core value proposition of Omera (AI + search in one screen) cannot be tested end-to-end.

---

## 2. Objective

Render a fully functional conversational chat interface in the right column — backed by `gpt-4o-mini` with a sliding 6-message token window — operating in State A (no PDF, pure LLM).

---

## 3. Scope & Constraints

**Will Do:**
- Render a subheader showing active profile name.
- Render scrollable chat history using `st.chat_message` for each turn.
- Render a fixed `st.chat_input` box at the bottom of the pane.
- On user message submit: append to `chat_history`, display user bubble, call `gpt-4o-mini`, display assistant bubble, append reply to `chat_history`.
- Use only the last 6 turns of `chat_history` when building the API payload (sliding window).
- Use State A system prompt: `"You are a helpful, precise executive research assistant."`

**Will NOT Do:**
- No PDF uploader — that is Phase 3.
- No RAG / vector search — that is Phase 4.
- No Summarize / Translate buttons — that is Phase 5.
- No bridge snippet badge or consumption — that is Phase 6.
- No streaming responses — `create()` blocking call only.
- No conversation persistence across sessions or browser refreshes.
- No per-user conversation isolation in DB — chat is in-memory only.

**Hard Rules:**
- `chat_history` is the single source of truth — every message (user + assistant) must be appended to it immediately after display.
- The API payload must NEVER contain more than `chat_history[-6:]` turns — no exceptions.
- The model is fixed to `gpt-4o-mini` — do not change this.
- The `OpenAI()` client must be a module-level constant `_client` — not instantiated on every call.
- `right_pane.py` may import `streamlit` — it is a component file, not a service.

---

## 4. Core Design

### 4.1 System Prompt — State A

```
"You are a helpful, precise executive research assistant."
```

This is the only system prompt used in Phase 2. States B and C (Phases 4+) are out of scope here.

### 4.2 Chat History Schema

Stored in `st.session_state.chat_history` as `list[dict]`:

```python
# Each entry:
{"role": "user" | "assistant", "content": str}
```

- Initialized as `[]` in Phase 0 `session.py`.
- Appended on every turn (user message first, then assistant reply).
- Never cleared during the session — the sliding window is applied at API call time, not at storage time.

### 4.3 Token Sliding Window

When building the OpenAI messages payload:
```
messages = [
    {"role": "system", "content": STATE_A_PROMPT},
    *chat_history[-6:]   ← last 6 turns only
]
```

The final item in `chat_history[-6:]` is the user's current message (just appended). This ensures the API sees the freshest context without exceeding token limits on long conversations.

### 4.4 Rendering Sequence (`render_right_pane()`)

Top to bottom on every rerun:

```
1. st.subheader("🤖 AI Assistant — {current_user}")
2. [Phase 3 slot — _handle_pdf_upload() — not in Phase 2]
3. [Phase 5 slot — _render_action_bar() — not in Phase 2]
4. [Phase 6 slot — _render_bridge_badge() — not in Phase 2]
5. for message in st.session_state.chat_history:
       with st.chat_message(message["role"]):
           st.markdown(message["content"])
6. if user_input := st.chat_input("Ask anything..."):
       _handle_chat_input(user_input)
```

Steps 2–4 are placeholders for future phases. In Phase 2, only steps 1, 5, 6 are active.

### 4.5 Chat Input Handler (`_handle_chat_input()`) — Phase 2 Path

```
user_input (str)
    │
    ├── append {"role": "user", "content": user_input} to chat_history
    ├── display user bubble: st.chat_message("user") → st.markdown(user_input)
    │
    ├── active_pdf is None → state = "A"
    │
    ├── build messages:
    │     [{"role": "system", "content": PROMPT_A}]
    │     + [each m in chat_history[-6:]]
    │
    ├── call: _client.chat.completions.create(model="gpt-4o-mini", messages=messages)
    ├── reply = response.choices[0].message.content
    │
    ├── display assistant bubble: st.chat_message("assistant") → st.markdown(reply)
    └── append {"role": "assistant", "content": reply} to chat_history
```

### 4.6 Module-Level Client

```python
_client = OpenAI()   # reads OPENAI_API_KEY from environment at import time
```

Initialized once at module level — not inside any function. This avoids re-creating the HTTP client on every Streamlit rerun.

---

## 5. Edge Cases & Error Handling

| Case | Handling |
|------|----------|
| `OPENAI_API_KEY` not set in `.env` | `OpenAI()` raises `AuthenticationError` at import — Streamlit shows a startup crash. User must set the key before running. No special handling needed. |
| OpenAI API returns an error (rate limit, server error) | Phase 2 does not add try/except around the API call — error bubbles to Streamlit's default error UI. Acceptable for prototype. |
| User sends empty message | `st.chat_input` does not fire if input is blank — Streamlit native behavior. No extra guard needed. |
| Very long conversation (>6 turns) | `chat_history[-6:]` silently truncates to 6 most recent turns for the API. Full history still stored and displayed in UI. |
| User refreshes browser | `chat_history` is in `st.session_state` — session cleared on refresh. Chat resets to empty. Expected behavior. |
| `chat_history` grows indefinitely | No cap on stored history — only the API slice is capped. UI renders all messages. Acceptable for prototype. |

---

## 6. Acceptance Criteria

1. After selecting a profile, the right pane shows `"🤖 AI Assistant — {profile}"` and a `"Ask anything..."` input box.
2. Typing a message and pressing Enter displays a user bubble with the sent text.
3. An assistant bubble appears below with a response from `gpt-4o-mini`.
4. Sending a follow-up message displays both bubbles again and the reply is contextually aware of the previous turn.
5. After 7+ messages, the app does not crash and the assistant still responds correctly (sliding window is working).
6. Refreshing the browser clears the chat history — next message starts a fresh conversation.
7. The right pane has no PDF uploader, no Summarize/Translate buttons, and no bridge badge in Phase 2.

---

## 7. UI/UX Behavior

- **Subheader:** `"🤖 AI Assistant — {current_user}"` — personalizes the pane without a separate login UI.
- **Chat history display:** Each turn rendered with `st.chat_message(role)` → `st.markdown(content)`. Markdown rendering allows assistant to use bullet points, bold, code blocks in replies.
- **Input box:** `st.chat_input("Ask anything...")` sticks to the bottom of the pane — native Streamlit behavior, no CSS needed.
- **Spinner:** `st.spinner("Thinking...")` wraps the API call — prevents blank screen during latency.
- **No streaming:** Full response appears at once after API returns. Acceptable for prototype; streaming is a Phase 7+ improvement if needed.

---

## 8. Dependencies

**Upstream (must be complete):**
- Phase 0 `[x] LOCKED` — `chat_history` and `current_user` must be initialized.
- `.env` file with valid `OPENAI_API_KEY` — Phase 2 is the first phase that actually calls OpenAI.

**Package dependency:**
- `openai>=1.30.0` — already in `requirements.txt`.

**Downstream (Phase 2 enables):**
- Phase 4 (Tri-State RAG) — adds States B and C into the same `_handle_chat_input()` routing. Phase 2's State A is the base case that Phases B/C extend.
- Phase 6 (Bridge) — augments `user_input` with queued web snippets before the API call. Phase 2's clean input path becomes the fallback when queue is empty.
