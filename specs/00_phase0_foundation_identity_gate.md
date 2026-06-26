# Spec: Phase 0 — Foundation & The Identity Gate
**Version:** 1.0.0 | **Component:** App Shell + Session State + Profile Gate
**Status:** Ready for Implementation

---

## 1. Problem Statement

Project Omera will be hosted on a public URL and shared among 3–4 specific internal users. Without any entry barrier, any visitor can access another user's uploaded PDFs and chat history. Additionally, Streamlit's rerun lifecycle requires all state to be initialized upfront — failing to do so causes `KeyError` crashes on any widget interaction before the key is set.

Phase 0 establishes the two mandatory prerequisites that all later phases depend on:
1. A stable, fully-initialized `st.session_state` that will never crash from a missing key.
2. A zero-password profile gate that locks in `current_user` before the workspace loads — enabling data isolation in all future Supabase operations.

---

## 2. Objective

Launch the app, present a 4-profile selection screen, and route the selected user into the main (empty) workspace — with all session state keys pre-initialized and the identity permanently locked for the session.

---

## 3. Scope & Constraints

**Will Do:**
- Initialize all 8 session state keys with safe defaults on every cold start.
- Render a minimal landing screen with 4 profile buttons.
- Lock `st.session_state.current_user` on click and trigger `st.rerun()` to route to the workspace.
- Set Streamlit page config to `layout="wide"` with sidebar collapsed.
- Provide `requirements.txt` with all locked dependencies.
- Provide `.env.example` with the 3 required environment variable placeholders.
- Provide SQL script to provision Supabase: enable `pgvector`, create `documents` table, create `match_documents` RPC.

**Will NOT Do:**
- No password, PIN, or OAuth — zero authentication.
- No "logout" or profile-switching once a user is selected (session is the scope).
- No Supabase connection test or health check on startup.
- No custom CSS, icons, or branding beyond native Streamlit widgets.
- No workspace UI — that begins in Phase 1.

**Hard Rules:**
- `app.py` must stay under 45 lines total.
- Every session key must be initialized in exactly one place: `src/utils/session.py:init_session_state()`.
- No Streamlit imports inside `src/services/` — that layer must stay pure Python.

---

## 4. Core Design

### 4.1 Session State Keys (all initialized in `init_session_state()`)

| Key | Type | Default | Purpose |
|-----|------|---------|---------|
| `current_user` | `str \| None` | `None` | Active profile name; gate checks this |
| `chat_history` | `list` | `[]` | Conversation turns for right pane |
| `active_pdf` | `str \| None` | `None` | Filename of currently loaded PDF |
| `pdf_chunks_loaded` | `bool` | `False` | Guards against re-ingesting same file |
| `bridge_context_queue` | `list` | `[]` | Web snippets queued from left pane |
| `stick_on_pdf` | `bool` | `False` | Strict RAG toggle state |
| `summary_text` | `str \| None` | `None` | Last summarize output |
| `translation_text` | `str \| None` | `None` | Last translate output |

Initialization pattern — **only set if key not already present** (avoids overwriting on rerun):
```python
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value
```

### 4.2 App Routing Logic (`app.py`)

```
streamlit run app.py
    │
    ├── st.set_page_config(layout="wide", sidebar="collapsed")
    ├── init_session_state()
    │
    └── if not st.session_state.current_user:
            render_gate()           ← Phase 0
        else:
            col1, col2 = st.columns([1,1])
            render_left_pane()      ← Phase 1+
            render_right_pane()     ← Phase 2+
```

### 4.3 Gate UI (`src/components/gate.py`)

- Centered layout using `st.columns([1, 2, 1])` — content in middle column only.
- Title: `"🔍 Omera AI Research Workspace"` + caption `"Select your profile to continue"`.
- 4 buttons rendered in a loop over `["Omera", "Boss", "User_3", "User_4"]`.
- Each button: `use_container_width=True`, label `"Continue as {profile}"`, unique key `gate_{profile}`.
- On click: set `st.session_state.current_user = profile` → `st.rerun()`.

### 4.4 Supabase Schema

```sql
-- Run once in Supabase SQL Editor
create extension if not exists vector;

create table if not exists documents (
  id         bigserial primary key,
  content    text not null,
  embedding  vector(768),
  metadata   jsonb default '{}'::jsonb,
  created_at timestamptz default now()
);

create or replace function match_documents (
  query_embedding vector(768),
  match_count     int,
  filter          jsonb default '{}'::jsonb
)
returns table (id bigint, content text, metadata jsonb, similarity float)
language sql stable as $$
  select id, content, metadata,
         1 - (embedding <=> query_embedding) as similarity
  from documents
  where metadata @> filter
  order by embedding <=> query_embedding
  limit match_count;
$$;

create index if not exists documents_embedding_idx
  on documents using ivfflat (embedding vector_cosine_ops) with (lists = 100);
```

Vector dimension is **768** — fixed to Gemini `text-embedding-004`. Must stay in sync with `src/services/db.py`.

---

## 5. Edge Cases & Error Handling

| Case | Handling |
|------|----------|
| User refreshes browser mid-session | `current_user` is lost (Streamlit session reset) → gate re-appears, user selects profile again. Expected behavior. |
| `init_session_state()` called multiple times on reruns | `if key not in st.session_state` guard prevents overwrite. Safe. |
| User opens two browser tabs | Each tab gets its own independent Streamlit session. No cross-tab interference. |
| `.env` file missing or keys empty | Phase 0 does not read `.env` — no crash. Supabase/OpenAI calls begin in Phase 2+. |
| Supabase `pgvector` extension not enabled | No crash in Phase 0. Will surface as DB error in Phase 3 when first insert is attempted. |

---

## 6. Acceptance Criteria

1. Running `streamlit run app.py` launches without errors and renders the gate screen (4 profile buttons visible).
2. Clicking any profile button sets `st.session_state.current_user` to the correct string and reruns — gate screen disappears.
3. After profile selection, a two-column workspace layout renders (columns may be empty at this phase — that is expected).
4. Refreshing the browser returns to the gate screen (session cleared).
5. `app.py` line count is ≤ 45.
6. All 8 session state keys exist in `st.session_state` immediately after `init_session_state()` runs (verifiable via `st.write(st.session_state)` temporarily in app.py).
7. No `KeyError` is raised on any page interaction.

---

## 7. Dependencies

**Phase 0 has no upstream dependencies** — it is the foundation all other phases build on.

Downstream phases that depend on Phase 0 being `[x] LOCKED`:
- Phase 1 (Left Pane) requires `current_user` routing to exist.
- Phase 2 (Chat) requires `chat_history` key to be pre-initialized.
- Phase 3 (PDF) requires `active_pdf`, `pdf_chunks_loaded` to be pre-initialized.
- Phase 4 (RAG) requires `stick_on_pdf` to be pre-initialized.
- Phase 6 (Bridge) requires `bridge_context_queue` to be pre-initialized.

---

## 8. Verification Steps

```
1. [Environment] pip install -r requirements.txt → no errors
2. [App launch]  streamlit run app.py → gate screen visible at localhost:8501
3. [Gate flow]   Click "Continue as Omera" → workspace columns render, current_user == "Omera"
4. [State check] Add st.write(st.session_state) temporarily → all 8 keys present with correct defaults
5. [Line cap]    wc -l app.py (or equivalent) → ≤ 45 lines
```
