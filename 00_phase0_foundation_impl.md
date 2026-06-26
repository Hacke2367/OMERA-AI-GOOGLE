# Implementation Plan: Phase 0 — Foundation & The Identity Gate
**Spec:** `specs/00_phase0_foundation_identity_gate.md`
**Status:** Code already written — this plan is a verification + gap audit

---

> **Key Finding:** All Phase 0 Python files were pre-generated during project scaffold.
> This plan documents the exact state of each file, flags one minor deviation, and
> provides the exact verification commands to mark Phase 0 as `[x] LOCKED`.

---

## Files

| Action   | File                          | Status         | Reason |
|----------|-------------------------------|----------------|--------|
| ✅ EXISTS | `app.py`                      | Correct        | Entry point — routing + page config |
| ✅ EXISTS | `src/utils/session.py`        | Correct        | All 8 session keys initialized |
| ✅ EXISTS | `src/components/gate.py`      | Minor deviation | One `unsafe_allow_html` call (see §3) |
| ✅ EXISTS | `requirements.txt`            | Correct        | All locked dependencies present |
| ✅ EXISTS | `.env.example`                | Correct        | 3 required keys present |
| ✅ EXISTS | `docs/active_spec.md`         | Correct        | Supabase SQL script included |
| ⬜ PENDING | Supabase SQL execution       | Manual step    | Must be run in Supabase dashboard |
| ⬜ PENDING | `.env` file                  | Manual step    | Copy from `.env.example`, fill keys |

---

## Architecture Decisions

### Decision 1 — Session state initialized in one dedicated utility
**What:** `init_session_state()` lives exclusively in `src/utils/session.py`. `app.py` calls it once at the top — before any routing.
**Rationale:** Spec Hard Rule — "Every session key must be initialized in exactly one place." Centralizing prevents phase-by-phase duplication and ensures every key exists before any widget reads it.
**Alternative:** Initialize keys inline in each component file as needed. Rejected — creates race conditions where a component reruns before its key exists.

### Decision 2 — Guard pattern `if key not in st.session_state`
**What:** Each key is only set if it does not already exist in session state.
**Rationale:** Streamlit reruns the entire script on every user interaction. Without this guard, every click would reset `chat_history`, `active_pdf`, etc. to defaults — destroying in-progress session data.
**Alternative:** Unconditional assignment. Rejected — would wipe state on every rerun.

### Decision 3 — Routing via `if not st.session_state.current_user`
**What:** `app.py` checks the truthiness of `current_user` (None → falsy) to decide gate vs workspace.
**Rationale:** Simple, zero-overhead. `None` is the initialized default; any non-empty string (profile name) is truthy. No separate boolean flag needed.
**Alternative:** A separate `is_authenticated: bool` key. Rejected — redundant when `current_user` itself encodes the same information.

### Decision 4 — Profile list as module-level constant in `gate.py`
**What:** `_PROFILES = ["Omera", "Boss", "User_3", "User_4"]` is a private constant at the top of `gate.py`.
**Rationale:** Profiles are fixed for this prototype. A constant is simpler than a config file or DB lookup. Private prefix `_` signals it is not imported elsewhere.
**Alternative:** Hardcode strings directly in the button loop. Rejected — makes profile list harder to update in one place.

---

## Function Specifications

### `init_session_state() -> None`
**File:** `src/utils/session.py`
- **Purpose:** Initialize all session state keys before any widget or component runs.
- **Input:** None — reads/writes `st.session_state` directly.
- **Output:** None — side-effect only (populates `st.session_state`).
- **Raises:** Nothing — safe to call on every rerun.
- **Calls:** Nothing — no external dependencies.
- **Key invariant:** After this function returns, all 8 keys below are guaranteed to exist:

| Key | Default |
|-----|---------|
| `current_user` | `None` |
| `chat_history` | `[]` |
| `active_pdf` | `None` |
| `pdf_chunks_loaded` | `False` |
| `bridge_context_queue` | `[]` |
| `stick_on_pdf` | `False` |
| `summary_text` | `None` |
| `translation_text` | `None` |

---

### `render_gate() -> None`
**File:** `src/components/gate.py`
- **Purpose:** Render the profile selection landing screen. Block workspace from loading.
- **Input:** None — reads nothing, writes `st.session_state.current_user`.
- **Output:** None — renders UI as side-effect.
- **Raises:** Nothing.
- **Calls:** `st.rerun()` when a button is clicked.
- **Side-effect:** Sets `st.session_state.current_user = profile_name` then immediately reruns.

---

## Logic Flow: App Startup & Gate Resolution

```
1. Python imports execute (app.py top-level)
2. st.set_page_config() runs — must be FIRST Streamlit call
3. init_session_state() runs
   └── for each of 8 keys:
         if key not in st.session_state → set default
         else → skip (preserve existing value)
4. Check: if not st.session_state.current_user
   ├── True (None or empty) → render_gate()
   │     └── Render centered column layout
   │         ├── st.title(...)
   │         ├── st.caption(...)
   │         ├── st.divider()
   │         └── for profile in ["Omera", "Boss", "User_3", "User_4"]:
   │               st.button("Continue as {profile}")
   │               if clicked:
   │                 st.session_state.current_user = profile
   │                 st.rerun()  ← triggers full script rerun from step 1
   │                 (on next rerun, current_user is set → routes to else branch)
   └── False (profile name set) → workspace layout
         left_col, right_col = st.columns([1, 1], gap="medium")
         render_left_pane()   ← Phase 1 (stub/empty for now)
         render_right_pane()  ← Phase 2 (stub/empty for now)
```

---

## Edge Case Implementation Map

| Edge Case (Spec §5) | Mechanism | Location |
|--------------------|-----------|----------|
| Browser refresh mid-session | Streamlit kills the session naturally — `current_user` resets to `None` → gate re-appears. No special code needed. | Handled by Streamlit runtime |
| `init_session_state()` called on every rerun | `if key not in st.session_state` guard — skips keys that already exist. | `session.py:16-18` |
| Two browser tabs | Each tab = independent Streamlit session. No shared state. No action needed. | Streamlit runtime |
| `.env` file missing | Phase 0 never imports `db.py` or calls any API. No crash. | By design — deferred to Phase 2+ |
| `pgvector` not enabled in Supabase | No Supabase call in Phase 0. Error surfaces in Phase 3 on first insert. | By design |

---

## File Internal Layout

### `app.py` (24 lines — well under 45-line cap ✅)
```
Line 1     — import streamlit
Lines 3-6  — imports from src.*
Lines 8-13 — st.set_page_config(...)
Line 15    — init_session_state()
Line 17    — if not st.session_state.current_user:
Line 18    —   render_gate()
Line 19    — else:
Lines 20-24 — two-column workspace layout
```

### `src/utils/session.py`
```
Line 1    — import streamlit as st
Lines 4-18 — init_session_state() function
              └── defaults dict (8 keys)
              └── for loop with guard
```

### `src/components/gate.py`
```
Line 1     — import streamlit as st
Line 3     — _PROFILES constant
Lines 6-21 — render_gate() function
              └── st.markdown (spacing — see deviation note)
              └── st.columns([1,2,1])
              └── with center: title, caption, divider, button loop
```

---

## Dependencies

### Required Imports per File

**`app.py`**
```python
import streamlit as st
from src.components.gate import render_gate
from src.components.left_pane import render_left_pane
from src.components.right_pane import render_right_pane
from src.utils.session import init_session_state
```

**`src/utils/session.py`**
```python
import streamlit as st
```

**`src/components/gate.py`**
```python
import streamlit as st
```

### Module Dependencies
- `src/components/left_pane.py` — imported by `app.py`; must exist (even as empty stub) to avoid `ImportError` at startup.
- `src/components/right_pane.py` — same. Both stubs already exist in the scaffold.

### Conflicts Found
**None.** All existing files are consistent with the spec. No removals or overwrites needed.

---

## Deviation from Spec (Minor)

**Location:** `src/components/gate.py` line 8
**Code:** `st.markdown("<br><br>", unsafe_allow_html=True)`
**Spec Rule:** "No custom CSS, icons, or branding beyond native Streamlit widgets."

This is a minimal HTML spacer — not custom CSS or branding. It is safe and has no functional impact. However, spec section 3 ("Will NOT Do") says no custom HTML. Two options:

| Option | Code | Trade-off |
|--------|------|-----------|
| Keep as-is | `st.markdown("<br><br>", unsafe_allow_html=True)` | Slightly violates spec letter; vertical spacing is better |
| Remove it | Delete line 8 | Fully spec-compliant; gate renders at top of page without padding |

**Recommendation:** Remove line 8 to stay 100% spec-compliant. Vertical spacing on the gate screen is cosmetic, not functional.

To fix:
```python
# DELETE this line from gate.py:
st.markdown("<br><br>", unsafe_allow_html=True)
```

---

## Hard Boundaries

- [ ] `app.py` must NOT exceed 45 lines total (currently 24 — safe)
- [ ] `src/services/` files must NOT import `streamlit` (currently clean)
- [ ] `init_session_state()` must NOT be called inside component files — only in `app.py`
- [ ] No new session state keys may be added outside `session.py` without updating the defaults dict
- [ ] `st.set_page_config()` must remain the first Streamlit call in `app.py` (Streamlit throws if widgets appear before it)

---

## Acceptance Criteria

**AC1 — App launches and gate renders**
```bash
streamlit run app.py
# Open browser: http://localhost:8501
```
Expected: Page loads with title "🔍 Omera AI Research Workspace" and 4 buttons: Continue as Omera, Continue as Boss, Continue as User_3, Continue as User_4.

---

**AC2 — Profile selection routes to workspace**
```
Click "Continue as Omera"
```
Expected: Gate disappears. Two-column layout renders. No error in terminal.

---

**AC3 — Browser refresh resets to gate**
```
While on workspace → press F5 / browser refresh
```
Expected: Gate screen re-appears (session cleared, current_user = None).

---

**AC4 — All 8 session keys initialized**
```python
# Temporarily add to app.py after init_session_state():
st.write(st.session_state)
```
Expected output contains all 8 keys:
```
current_user: None
chat_history: []
active_pdf: None
pdf_chunks_loaded: False
bridge_context_queue: []
stick_on_pdf: False
summary_text: None
translation_text: None
```
Remove the debug line after verifying.

---

**AC5 — Line count cap respected**
```bash
# PowerShell
(Get-Content app.py).Count
```
Expected: ≤ 45

---

**AC6 — No Streamlit in services layer**
```bash
# PowerShell
Select-String -Path "src\services\*.py" -Pattern "import streamlit"
```
Expected: No matches.

---

## Manual Steps Required Before Phase 0 is LOCKED

These two actions cannot be automated — they require external systems:

**Step A — Create `.env` file**
```bash
copy .env.example .env
# Then open .env and fill in real values:
# OPENAI_API_KEY=sk-...
# SUPABASE_URL=https://xxxx.supabase.co
# SUPABASE_KEY=eyJ...
```

**Step B — Run Supabase SQL**
1. Open Supabase dashboard → SQL Editor
2. Copy the full SQL block from `docs/active_spec.md` (Section: Supabase Setup SQL)
3. Run it
4. Confirm: `documents` table exists, `match_documents` function exists, `vector` extension enabled

Once both manual steps and all 6 ACs pass → mark all Phase 0 tasks as `[x] LOCKED` in `project  detail/project_devlopment.md`.
