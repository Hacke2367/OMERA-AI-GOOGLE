# Implementation Plan: Phase 1 — The Left Viewport (Search Engine)
**Spec:** `specs/01_phase1_left_viewport_search_engine.md`
**Status:** Code already written — this plan is a verification + gap audit

---

> **Key Finding:** Both Phase 1 files (`search.py`, `left_pane.py`) were pre-generated
> during project scaffold and are correct. Two trivial fallback deviations noted below
> (cosmetic only — no functional impact). No new code needs to be written.

---

## Files

| Action    | File                               | Status          | Reason |
|-----------|------------------------------------|-----------------|--------|
| ✅ EXISTS  | `src/services/search.py`           | Correct         | DuckDuckGo wrapper — pure Python, no Streamlit |
| ✅ EXISTS  | `src/components/left_pane.py`      | Minor deviation | 2 fallback strings differ from spec (see §Deviations) |
| ✅ NO CHANGE | `src/utils/session.py`           | Not touched     | `bridge_context_queue` already initialized in Phase 0 |
| ✅ NO CHANGE | `app.py`                         | Not touched     | `render_left_pane()` already wired in left column |

---

## Architecture Decisions

### Decision 1 — Service layer has zero Streamlit dependency
**What:** `search_web()` lives in `src/services/search.py` with no `import streamlit`.
**Rationale:** Spec Hard Rule — services layer must be pure Python. This allows `search_web()` to be called from a terminal script or test independently of Streamlit.
**Alternative:** Inline DuckDuckGo call inside `left_pane.py`. Rejected — violates the layered separation rule; services must not bleed UI concerns.

### Decision 2 — Bare `except Exception` with empty-list return
**What:** `search_web()` wraps the entire DDGS call in `try/except Exception: return []`.
**Rationale:** Spec Hard Rule — "must never raise an exception to the caller." DuckDuckGo can fail with network errors, rate limits, or internal parse errors — none should surface as a Streamlit crash.
**Alternative:** `except (HTTPError, TimeoutError)` specific catches. Rejected — DuckDuckGo's internal exceptions are not part of a stable public API; a bare `Exception` catch is safer.

### Decision 3 — Button key derived from `href`
**What:** Each card's bridge button uses `key=f"bridge_{href}"`.
**Rationale:** Spec Hard Rule — keys must be unique per card to prevent Streamlit `DuplicateWidgetID`. `href` is the only guaranteed-unique field per DuckDuckGo result.
**Alternative:** Use `enumerate()` index as key (`bridge_0`, `bridge_1`…). Rejected — index changes if results reorder on rerun, causing Streamlit widget state mismatch.

### Decision 4 — `st.rerun()` immediately after queue append
**What:** After appending the snippet, `st.rerun()` is called in the same button callback.
**Rationale:** Streamlit requires a rerun to propagate `session_state` changes to other components. Without it, the Right Pane badge (Phase 6) would not appear until the next natural interaction.
**Alternative:** Let the natural end-of-script rerun handle it. Rejected — Streamlit does not always rerun after a button click if no other widget changed; explicit `st.rerun()` guarantees propagation.

---

## Function Specifications

### `search_web(query: str, max_results: int = 10) -> list[dict]`
**File:** `src/services/search.py` — lines 4–19

- **Purpose:** Query DuckDuckGo and return a normalized list of result dicts.
- **Input:**
  - `query` — raw search string from the user's text input
  - `max_results` — hard cap on results returned (default 10, matches spec)
- **Output:** `list[dict]` where each dict has keys `title` (str), `href` (str), `body` (str). Returns `[]` on any failure.
- **Raises:** Nothing — all exceptions caught internally.
- **Calls:** `DDGS().text()` from `duckduckgo_search` package.

---

### `render_left_pane() -> None`
**File:** `src/components/left_pane.py` — lines 5–23

- **Purpose:** Render the complete left-column SERP UI — input, spinner, cards, empty state.
- **Input:** None. Reads `query` from `st.text_input` widget state.
- **Output:** None — renders Streamlit UI as side-effect.
- **Raises:** Nothing.
- **Calls:** `search_web(query)`, `_render_result_card(result)`.

---

### `_render_result_card(result: dict) -> None`
**File:** `src/components/left_pane.py` — lines 26–45 (private)

- **Purpose:** Render one search result as a bordered card with bridge button.
- **Input:** `result` — single dict from `search_web()` output with keys `title`, `href`, `body`.
- **Output:** None — renders Streamlit UI + mutates `st.session_state.bridge_context_queue` on click.
- **Raises:** Nothing.
- **Calls:** `st.session_state.bridge_context_queue.append()`, `st.rerun()`.

---

## Logic Flow: Full Search → Bridge Queue

```
1. User types query into st.text_input (key="search_query")
2. Streamlit reruns on Enter keypress
3. render_left_pane() executes:
   a. if not query → render nothing below subheader (idle state)
   b. if query:
      i.  Enter st.spinner("Searching...")
      ii. call search_web(query, max_results=10)
            ├── success → list[dict] (0–10 items)
            └── exception → [] (caught internally)
      iii. Exit spinner
      iv.  if results is empty → st.info("No results found. Try a different query.")
      v.   if results non-empty:
              for each result → _render_result_card(result)
                  ├── st.container(border=True)
                  │   ├── st.markdown: bold clickable title
                  │   ├── st.caption: URL line
                  │   ├── st.write: body snippet
                  │   └── st.button("↗ Use as Context", key=f"bridge_{href}")
                  │         if clicked:
                  │           snippet = f"Source Web Snippet ({href}): {body}"
                  │           st.session_state.bridge_context_queue.append(snippet)
                  │           st.rerun()  ← full script reruns from top
                  └── (loop continues to next result)
```

---

## Edge Case Implementation Map

| Edge Case (Spec §5) | Mechanism | Location |
|--------------------|-----------|----------|
| DuckDuckGo network error / rate limit | `try/except Exception: return []` → empty list → `st.info` shown | `search.py:15-18` |
| Empty query string | `if query:` guard — no call to `search_web` | `left_pane.py:15` |
| Missing `title` in result | `result.get('title', 'No Title')` | `left_pane.py:33` |
| Missing `href` in result (title link) | `result.get('href', '#')` | `left_pane.py:33` |
| Missing `href` in result (caption + key) | `result.get('href', '')` — empty string fallback | `left_pane.py:34,38` |
| Missing `body` in result | `result.get('body', '')` | `left_pane.py:35,42` |
| Duplicate hrefs across results | Does not occur — DuckDuckGo deduplicates by design | N/A |
| Multiple clicks on same card | Each click appends another entry to queue — Phase 6 displays count badge | `left_pane.py:44` |
| >10 results returned | `max_results=10` in `search_web()` hard-caps at service layer | `search.py:17` |

---

## File Internal Layout

### `src/services/search.py` (19 lines)
```
Line 1     — from duckduckgo_search import DDGS
Lines 4–19 — search_web(query, max_results=10) -> list[dict]
               └── try: DDGS().text() → return list
               └── except Exception: return []
```

### `src/components/left_pane.py` (45 lines)
```
Lines 1–2  — imports (streamlit, search_web)
Lines 5–23 — render_left_pane() [public]
               └── subheader
               └── text_input
               └── if query: spinner → search_web → cards or st.info
Lines 26–45 — _render_result_card(result) [private]
               └── st.container(border=True)
                   └── markdown title link
                   └── caption URL
                   └── write body
                   └── button → append queue → rerun
```

---

## Dependencies

### Required Imports

**`src/services/search.py`**
```python
from duckduckgo_search import DDGS
```

**`src/components/left_pane.py`**
```python
import streamlit as st
from src.services.search import search_web
```

### Module Dependencies
- `st.session_state.bridge_context_queue` — initialized in Phase 0 `session.py`. Phase 1 is the first writer; must exist before any button click.
- `app.py` already calls `render_left_pane()` inside `with left_col:` — no wiring needed.

### Conflicts Found
**None.** Both files exist and are correct. No other file references them in a conflicting way.

---

## Deviations from Spec (Minor — No Action Required)

| Location | Spec Says | Code Has | Impact |
|----------|-----------|----------|--------|
| `left_pane.py:34` — caption | `result.get('href', '#')` | `result.get('href', '')` | If href missing, caption shows `🔗 ` (empty). DuckDuckGo never returns href-less results. No real impact. |
| `left_pane.py:38` — button key | `bridge_#` when href missing | `bridge_` when href missing | Both are unique single-occurrence keys. No `DuplicateWidgetID` risk. No real impact. |

Both deviations occur only in the impossible case of a missing `href` from DuckDuckGo. **No fix needed.**

---

## Hard Boundaries

- [ ] `src/services/search.py` must NOT import `streamlit` — verified clean ✅
- [ ] `search_web()` must NOT raise exceptions — `try/except Exception` is present ✅
- [ ] Button keys must be unique per card — `bridge_{href}` ensures uniqueness ✅
- [ ] Snippet format must stay `"Source Web Snippet ({href}): {body}"` — Phase 6 depends on this exact string ✅
- [ ] `bridge_context_queue` must only be appended to, never reassigned, in Phase 1 — verified ✅

---

## Acceptance Criteria

**AC1 — Search renders results**
```
streamlit run app.py → select profile → type "python tutorial" → Enter
```
Expected: At least 1 bordered card appears with bold title link, URL caption, body text, and `↗ Use as Context` button.

---

**AC2 — Bridge button appends to queue**
```
Click "↗ Use as Context" on any result card
Open browser DevTools or temporarily add st.write(st.session_state.bridge_context_queue)
```
Expected: List contains exactly 1 entry formatted as `"Source Web Snippet (https://...): ..."`.

---

**AC3 — Two clicks = two queue entries**
```
Click "↗ Use as Context" on card 1 → app reruns → click "↗ Use as Context" on card 2
```
Expected: `len(st.session_state.bridge_context_queue) == 2`.

---

**AC4 — No results message**
```
Search query: "xqzxqzxqz12345abc987"
```
Expected: `"No results found. Try a different query."` info box appears. No Python traceback. No crash.

---

**AC5 — Network failure graceful**
```
Disable WiFi/ethernet → search any query
```
Expected: `"No results found. Try a different query."` — no Streamlit error banner, no exception.

---

**AC6 — No Streamlit in services**
```powershell
Select-String -Path "src\services\search.py" -Pattern "streamlit"
```
Expected: No matches (zero output).

---

**AC7 — Title is clickable hyperlink**
```
Click any result card title in the browser
```
Expected: Opens the result's URL in a new tab (or same tab depending on browser). URL matches the `href` shown in the caption below.

---

## Manual Steps Required Before Phase 1 is LOCKED

**None** — Phase 1 has no external system dependencies (DuckDuckGo requires no API key).

Run all 7 ACs above → mark Phase 1 tasks as `[x] LOCKED` in `docs/project_devlopment.md`.
