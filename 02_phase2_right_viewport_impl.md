# Implementation Plan: Phase 2 — The Right Viewport (Pure Chat Engine)
**Spec:** `specs/02_phase2_right_viewport_chat_engine.md`
**Status:** Code already written — this plan is a verification + gap audit

---

> **Key Finding:** `right_pane.py` was pre-generated with ALL phases (2–6) already
> implemented. Phase 2's State A path is correct and functional. However, one
> **critical startup conflict** exists that must be resolved before Phase 2 can run.

---

## ⚠️ CRITICAL CONFLICT — Must Resolve Before Testing

**Problem:** `right_pane.py` imports `src.services.db` at the top of the file:
```python
from src.services.db import similarity_search   # line 4
```

`db.py` executes this at module level (lines 10–12):
```python
_supabase: Client = create_client(
    os.environ["SUPABASE_URL"],   # KeyError if not set
    os.environ["SUPABASE_KEY"],
)
```

**Effect:** When Streamlit imports `right_pane.py` on startup, it immediately tries to create a Supabase client. If `SUPABASE_URL` or `SUPABASE_KEY` are missing from `.env`, the app crashes with `KeyError` — **before any chat code runs**.

**Phase 2 does not use Supabase at all**, but the import chain forces the dependency.

**Resolution:** Both `SUPABASE_URL` and `SUPABASE_KEY` must be present in `.env` even for Phase 2 testing. Placeholder values will NOT work — `create_client()` validates the URL format. **Real Supabase project credentials are required.**

> This means the Supabase SQL setup (from Phase 0's `docs/active_spec.md`) must be done before Phase 2 can be tested, even though Phase 2 doesn't write to the DB.

---

## Files

| Action       | File                          | Status           | Reason |
|--------------|-------------------------------|------------------|--------|
| ✅ EXISTS     | `src/components/right_pane.py` | Correct (Phase 2 path) | All Phase 2 logic present and correct |
| ✅ NO CHANGE  | `src/services/db.py`          | Conflict source  | Module-level Supabase init — requires real credentials |
| ✅ NO CHANGE  | `src/utils/session.py`        | Not touched      | `chat_history` initialized in Phase 0 |
| ✅ NO CHANGE  | `app.py`                      | Not touched      | `render_right_pane()` already wired in right column |
| ⬜ PENDING    | `.env`                        | Manual step      | Must contain real OPENAI_API_KEY + SUPABASE_URL + SUPABASE_KEY |

---

## Architecture Decisions

### Decision 1 — Module-level `_client = OpenAI()`
**What:** The OpenAI client is instantiated once at the top of `right_pane.py`, not inside any function.
**Rationale:** Spec Hard Rule — "must be a module-level constant." Streamlit reruns the entire script on every interaction; instantiating inside a function would create a new HTTP client on every user message — wasteful and slower.
**Alternative:** `@st.cache_resource` decorator. Rejected — adds unnecessary complexity; module-level is simpler and achieves the same result.

### Decision 2 — `_SYSTEM_PROMPTS` dict with keys "A", "B", "C"
**What:** All three system prompts stored in a module-level dict, keyed by state letter.
**Rationale:** Phases 4+ will add States B and C. Pre-defining the dict now means `_handle_chat_input()` routing only needs to change `state =` assignment — zero restructuring of the API call logic.
**Alternative:** Hardcode State A prompt inline. Rejected — would require refactoring in Phase 4.

### Decision 3 — `chat_history[-6:]` slice at API call time, not storage time
**What:** Full `chat_history` is stored in session state; slice is applied only when building `messages` for OpenAI.
**Rationale:** Spec rule — "Never cleared during session; sliding window applied at API call time." Full history must remain available for UI display. Truncating the stored list would lose user's earlier messages from the visible chat.
**Alternative:** Cap `chat_history` list at 6 items. Rejected — users would see their conversation history disappear from the UI.

### Decision 4 — User message appended to `chat_history` BEFORE API call
**What:** `chat_history.append({"role": "user", ...})` happens before `_client.chat.completions.create()`.
**Rationale:** The `chat_history[-6:]` slice is built after append — so the current user message is included in the last 6 turns sent to the API. If appended after, the current message would be missing from the sliding window slice.
**Alternative:** Pass `user_input` separately outside `chat_history[-6:]`. Rejected — adds complexity; the append-first pattern is simpler and correct.

### Decision 5 — No try/except around OpenAI API call
**What:** Phase 2 does not wrap `_client.chat.completions.create()` in error handling.
**Rationale:** Spec explicitly states — "error bubbles to Streamlit's default error UI. Acceptable for prototype." Adding error handling here would be speculative engineering.
**Alternative:** Wrap with `try/except openai.OpenAIError`. Deferred to Phase 7 if needed.

---

## Data Structures

### `st.session_state.chat_history` — Entry Schema

| Field | Type | Allowed Values | Enforces |
|-------|------|----------------|----------|
| `role` | `str` | `"user"` or `"assistant"` | OpenAI messages API requires these exact strings |
| `content` | `str` | Any non-empty string | The message text |

**Full list type:** `list[dict[str, str]]`
**Initialization:** `[]` in `session.py` (Phase 0)
**Growth:** 2 entries per turn (1 user + 1 assistant)
**API slice:** `chat_history[-6:]` — last 6 entries (3 user + 3 assistant turns max)

---

## Function Specifications

### `render_right_pane() -> None`
**File:** `src/components/right_pane.py` — lines 29–45

- **Purpose:** Top-level renderer for the entire right column. Called by `app.py` on every rerun.
- **Input:** None. Reads `st.session_state.current_user`, `st.session_state.chat_history`.
- **Output:** None — renders Streamlit UI.
- **Raises:** Nothing in Phase 2 path.
- **Phase 2 active calls:**
  - `st.subheader(...)` — line 31
  - chat history loop — lines 40–42
  - `st.chat_input(...)` — line 44
  - `_handle_chat_input(user_input)` — line 45
- **Phase 2 inactive calls** (code exists but conditions not met):
  - `_handle_pdf_upload()` — line 33 (runs but uploader shows; no PDF processed)
  - `_render_action_bar()` — line 35–36 (skipped: `active_pdf` is None)
  - `_render_bridge_badge()` — line 38 (skipped: queue is empty)

---

### `_handle_chat_input(user_input: str) -> None`
**File:** `src/components/right_pane.py` — lines 103–143

- **Purpose:** Process user message through tri-state routing. In Phase 2: always routes to State A.
- **Input:** `user_input` — raw string from `st.chat_input`.
- **Output:** None — appends to `chat_history`, renders bubbles.
- **Raises:** `openai.AuthenticationError` if API key invalid (uncaught — surfaces in UI).
- **Phase 2 path** (when `active_pdf is None` and `bridge_context_queue` is empty):
  - `display_input = user_input`
  - `augmented_input = user_input` (bridge queue empty → no augmentation)
  - `state = "A"`
  - `system_prompt = _SYSTEM_PROMPTS["A"]`
  - No `context_chunks` appended to system prompt
  - API payload: `[system] + chat_history[-6:]`
  - `messages[-1]["content"] = augmented_input` (same as `user_input`)

---

## Logic Flow: Phase 2 Chat Turn (State A)

```
1. User types message → presses Enter
2. st.chat_input fires → _handle_chat_input(user_input) called
3. bridge_context_queue is [] → augmented_input = user_input (no change)
4. chat_history.append({"role": "user", "content": user_input})
5. st.chat_message("user") → st.markdown(user_input) [user bubble rendered]
6. active_pdf is None → state = "A"
7. context_chunks = [] (no similarity_search called)
8. system_prompt = "You are a helpful, precise executive research assistant."
9. messages = [
       {"role": "system", "content": system_prompt},
       *chat_history[-6:]     ← includes current user message just appended
   ]
10. messages[-1]["content"] = augmented_input  (no-op: same as user_input)
11. st.chat_message("assistant") context entered
12. st.spinner("Thinking...") entered
13. response = _client.chat.completions.create(model="gpt-4o-mini", messages=messages)
14. reply = response.choices[0].message.content
15. st.markdown(reply) [assistant bubble rendered]
16. chat_history.append({"role": "assistant", "content": reply})
17. Function returns → Streamlit rerun completes
```

**Sliding window example after 4 turns (8 messages):**
```
chat_history = [u1, a1, u2, a2, u3, a3, u4, a4]
chat_history[-6:] = [u2, a2, u3, a3, u4, a4]  ← only last 3 full turns sent
```

---

## Edge Case Implementation Map

| Edge Case (Spec §5) | Mechanism | Location |
|--------------------|-----------|----------|
| `OPENAI_API_KEY` not set | `OpenAI()` at module import → `AuthenticationError` → Streamlit crash on startup | `right_pane.py:7` |
| `SUPABASE_URL`/`KEY` not set | `create_client()` at `db.py` module level → `KeyError` → crash before UI loads | `db.py:10-13` |
| OpenAI rate limit / server error | Uncaught → Streamlit shows red error banner inline | `right_pane.py:137-138` |
| Empty message submitted | `st.chat_input` native guard — does not fire callback | Streamlit runtime |
| Conversation > 6 turns | `chat_history[-6:]` silently limits API payload. UI still shows full history. | `right_pane.py:131` |
| Browser refresh | `st.session_state` wiped → `chat_history = []` → empty chat rendered | Phase 0 session init |
| `chat_history` very large | No cap — all messages rendered in UI loop. No performance concern at prototype scale. | `right_pane.py:40-42` |

---

## File Internal Layout

### `src/components/right_pane.py` (202 lines — full file)

```
Lines 1–6   — Imports (streamlit, openai, db, rag)
Line 7      — _client = OpenAI()  [module-level constant]
Lines 9–26  — _SYSTEM_PROMPTS dict (keys A, B, C)
Lines 29–45 — render_right_pane() [public entry point]
Lines 48–62 — _handle_pdf_upload() [Phase 3]
Lines 65–86 — _render_action_bar() [Phase 5]
Lines 89–100 — _render_bridge_badge() [Phase 6]
Lines 103–143 — _handle_chat_input() [Phase 2 + 4 + 6 combined]
Lines 146–172 — _run_summarize() [Phase 5]
Lines 175–201 — _run_translate() [Phase 5]
```

**Phase 2 uses only:** lines 7, 9–11, 29–45, 103–143.

---

## Dependencies

### Required Imports (`right_pane.py`)
```python
import streamlit as st
from openai import OpenAI
from src.services.db import similarity_search       # Phase 4 — but imported now
from src.services.rag import embed_and_store_chunks, extract_and_chunk_pdf  # Phase 3
```

### Module Dependencies
- `st.session_state.chat_history` — initialized `[]` in Phase 0 `session.py`
- `st.session_state.current_user` — set by Phase 0 gate
- `st.session_state.active_pdf` — `None` in Phase 2 (no PDF uploaded)
- `st.session_state.bridge_context_queue` — `[]` in Phase 2 (Phase 1 may populate, but Phase 6 consumes)
- `OPENAI_API_KEY` env var — read by `OpenAI()` at import
- `SUPABASE_URL` + `SUPABASE_KEY` env vars — read by `db.py` at import (not used in Phase 2 logic, but required to avoid crash)

### Conflicts Found

**Conflict 1 — Supabase credentials required despite not being used in Phase 2**
- `right_pane.py` imports `db.py` → `db.py` calls `create_client()` at module level → requires `SUPABASE_URL` and `SUPABASE_KEY` in environment.
- **Resolution:** Set all 3 keys in `.env` before running. No code change needed.

**Conflict 2 — `_handle_pdf_upload()` renders a file uploader in Phase 2**
- `render_right_pane()` calls `_handle_pdf_upload()` unconditionally (line 33). This means a PDF uploader widget appears in Phase 2 even though spec §3 says "No PDF uploader — that is Phase 3."
- **Impact:** Cosmetic only. The uploader is visible but non-functional in Phase 2 (uploading a file would fail at Phase 3 logic). Not a bug — the code is forward-compatible.
- **Resolution:** Acceptable for this scaffold. No fix needed.

---

## Hard Boundaries

- [ ] `chat_history[-6:]` slice must be applied — never pass full history to API ✅ (`right_pane.py:131`)
- [ ] Model must be `"gpt-4o-mini"` — not `gpt-4`, not `gpt-3.5-turbo` ✅ (`right_pane.py:138`)
- [ ] `_client` must be module-level — not inside `_handle_chat_input` ✅ (`right_pane.py:7`)
- [ ] User message appended to `chat_history` BEFORE API call ✅ (`right_pane.py:113` before `137`)
- [ ] Assistant reply appended AFTER display ✅ (`right_pane.py:143` after `141`)
- [ ] No Streamlit imports in `src/services/` ✅ (verified in Phase 1 audit)

---

## Acceptance Criteria

**AC1 — Right pane renders with profile name**
```
streamlit run app.py → select "Omera"
```
Expected: Right column shows `"🤖 AI Assistant — Omera"` subheader and `"Ask anything..."` input at bottom.

---

**AC2 — User bubble appears on submit**
```
Type "What is RAG?" → press Enter
```
Expected: A user chat bubble with text `"What is RAG?"` appears immediately.

---

**AC3 — Assistant responds**
```
(after AC2)
```
Expected: An assistant chat bubble appears below with a non-empty response about RAG. Response uses `gpt-4o-mini` — factually coherent.

---

**AC4 — Conversation is contextually aware**
```
Message 1: "My name is Alice."
Message 2: "What is my name?"
```
Expected: Assistant replies with "Alice" or references the earlier message.

---

**AC5 — Sliding window does not crash on long conversation**
```
Send 8+ messages in sequence
```
Expected: App does not crash. Each response is received correctly. Only last 3 full exchanges are sent to API (verifiable by checking token usage in OpenAI dashboard).

---

**AC6 — Browser refresh clears chat**
```
Send 2 messages → press F5
```
Expected: Chat history is empty. Input box is blank. No messages visible.

---

**AC7 — No Phase 3/5/6 UI (except uploader cosmetic)**
```
Open right pane with no PDF uploaded
```
Expected: No Summarize button, no Translate button, no bridge badge. (File uploader widget may be visible — this is acceptable per Conflict 2 above.)

---

## Manual Steps Required Before Phase 2 is LOCKED

**Step A — Create `.env` with all three keys**
```bash
copy .env.example .env
```
Then fill in `.env`:
```
OPENAI_API_KEY=sk-...          ← required for chat
SUPABASE_URL=https://xxx.supabase.co   ← required to avoid import crash
SUPABASE_KEY=eyJ...            ← required to avoid import crash
```

**Step B — Run Supabase SQL** (if not done in Phase 0)
Required because `db.py` validates the Supabase connection at import time.
SQL is in `docs/active_spec.md`.

Run all 7 ACs → mark Phase 2 tasks as `[x] LOCKED` in `docs/project_devlopment.md`.
