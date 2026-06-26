# Spec: Phase 1 — The Left Viewport (Search Engine)
**Version:** 1.0.0 | **Component:** `src/services/search.py` + `src/components/left_pane.py`
**Status:** Ready for Implementation

---

## 1. Problem Statement

After Phase 0, the workspace loads but the left column is empty. Corporate users need to search the web without leaving the app — the Left Viewport must function as a self-contained Google-like SERP that displays live search results inside the Streamlit UI.

Additionally, Phase 1 must plant the first half of the "Bridge" — a button on every result card that queues a web snippet for injection into the right-pane AI chat. Without this bridge trigger, the two panes remain disconnected and the core UX value proposition (context-switching elimination) is never realized.

---

## 2. Objective

Render a fully functional DuckDuckGo-powered search results page in the left column — with per-card "↗ Use as Context" buttons that queue web snippets into `st.session_state.bridge_context_queue` for Phase 6 consumption.

---

## 3. Scope & Constraints

**Will Do:**
- Provide a `search_web(query, max_results)` pure Python function in `src/services/search.py` that calls DuckDuckGo and returns a standardized list of dicts.
- Render a search text input at the top of the left column.
- Render up to 10 search result cards per query — each with title (clickable hyperlink), URL (caption), and body snippet.
- Attach a `[ ↗ Use as Context ]` button to every card.
- On button click: format the snippet string and append to `st.session_state.bridge_context_queue`, then call `st.rerun()`.
- Show `st.spinner` while search is running.
- Show `st.info` message when no results are returned.

**Will NOT Do:**
- No iframe embedding of Google or any external page.
- No caching or persistent storage of search results across sessions.
- No search history or autocomplete.
- No rendering of images, favicons, or rich media from search results.
- No Right Pane bridge consumption logic — that is Phase 6.
- No rate limiting or retry logic — DuckDuckGo is free with no API key; failures return empty list.

**Hard Rules:**
- `src/services/search.py` must have **zero Streamlit imports** — pure Python only.
- `search_web()` must never raise an exception to the caller — all errors are caught internally and return `[]`.
- Button key for each card must be unique — derived from `result['href']` to prevent Streamlit `DuplicateWidgetID` errors.
- Bridge snippet format is fixed: `"Source Web Snippet ({href}): {body}"` — do not change this string format as Phase 6 will parse it.

---

## 4. Core Design

### 4.1 Service Layer — `search_web()`

**Location:** `src/services/search.py`

```
search_web(query: str, max_results: int = 10) -> list[dict]
```

- Opens a `DDGS()` context manager from `duckduckgo_search`.
- Calls `ddgs.text(query, max_results=max_results)`.
- Returns list of dicts. Each dict from DuckDuckGo has these keys:
  - `title` — page title string
  - `href` — full URL string
  - `body` — snippet/description string
- On any exception (network error, rate limit, parse failure) → catch all, return `[]`.

### 4.2 UI Layer — `render_left_pane()`

**Location:** `src/components/left_pane.py`

```
render_left_pane() -> None
```

Rendering sequence (top to bottom):
1. `st.subheader("🔍 Web Search")`
2. `st.text_input(...)` — `key="search_query"`, `label_visibility="collapsed"`, `placeholder="Enter your search query"`
3. If query is non-empty:
   - `with st.spinner("Searching...")` → call `search_web(query)`
   - If results non-empty → loop `_render_result_card(result)` for each
   - If results empty → `st.info("No results found. Try a different query.")`

### 4.3 Card Renderer — `_render_result_card()`

**Location:** `src/components/left_pane.py` (private function)

```
_render_result_card(result: dict) -> None
```

Inside `st.container(border=True)`:
1. `st.markdown(f"**[{title}]({href})**")` — bold clickable title
2. `st.caption(f"🔗 {href}")` — green URL line (Streamlit caption styling)
3. `st.write(body)` — snippet text
4. `st.button("↗ Use as Context", key=f"bridge_{href}", type="secondary")`
   - If clicked:
     - Build snippet: `f"Source Web Snippet ({href}): {body}"`
     - `st.session_state.bridge_context_queue.append(snippet)`
     - `st.rerun()`

### 4.4 Data Flow Diagram

```
User types query
      │
      ▼
st.text_input  (key="search_query")
      │  query string (non-empty)
      ▼
search_web(query, max_results=10)   ← src/services/search.py
      │  DDGS().text(query)
      ▼
list[dict]  ← [{title, href, body}, ...]
      │
      ▼
_render_result_card(result)  × N    ← src/components/left_pane.py
      │
      ├── Clickable title link
      ├── URL caption
      ├── Body text
      └── "↗ Use as Context" button
                │  on click
                ▼
      st.session_state.bridge_context_queue.append(snippet)
      st.rerun()
                │
                ▼
      Right Pane reads queue  ← Phase 6
```

---

## 5. Edge Cases & Error Handling

| Case | Handling |
|------|----------|
| DuckDuckGo network timeout or rate limit | `try/except` in `search_web()` catches all — returns `[]` → `st.info("No results found...")` shown |
| Query is empty string or whitespace | `if query:` check in `render_left_pane()` prevents any call to `search_web()` |
| Result card has missing `title` | `result.get('title', 'No Title')` — fallback to `"No Title"` |
| Result card has missing `href` | `result.get('href', '#')` — fallback to `#`; button key becomes `bridge_#` (safe, only one such card) |
| Result card has missing `body` | `result.get('body', '')` — empty string; snippet appended as `"Source Web Snippet (#): "` |
| Two results have identical `href` | DuckDuckGo does not return duplicate URLs in a single query. Non-issue in practice. |
| User clicks "↗ Use as Context" multiple times on same card | Each click appends another copy to the queue. Phase 6 will display count of queued items. Acceptable for prototype. |
| Search returns > 10 results | `max_results=10` hard-caps the list at the service layer — UI never sees more than 10 cards. |

---

## 6. Acceptance Criteria

1. Typing a query into the search input and pressing Enter renders at least 1 result card with a visible title link, URL, and snippet text.
2. Each result card has a `↗ Use as Context` button visible below the snippet.
3. Clicking `↗ Use as Context` on any card causes `st.session_state.bridge_context_queue` to contain exactly one new entry formatted as `"Source Web Snippet ({url}): {snippet}"`.
4. Clicking `↗ Use as Context` on two different cards results in `len(st.session_state.bridge_context_queue) == 2`.
5. Searching a nonsense/garbage query (e.g., `"xqzxqzxqz12345"`) shows `"No results found. Try a different query."` — no error, no crash.
6. Disconnecting from the internet and searching returns `"No results found."` — no exception reaches the UI.
7. `search_web()` has **no** `import streamlit` anywhere in `src/services/search.py`.
8. The title in each result card is a clickable hyperlink that opens the correct URL.

---

## 7. UI/UX Behavior

- **Search trigger:** Streamlit's `st.text_input` submits on Enter key natively — no separate search button needed.
- **Spinner:** Covers the time between user pressing Enter and results rendering — prevents blank flash.
- **Card layout:** Native `st.container(border=True)` gives each result a visible bounding box — no custom CSS.
- **Title styling:** `**[text](url)**` in `st.markdown` renders as bold hyperlink — closest to Google's blue title link achievable without custom CSS.
- **URL line:** `st.caption` renders in smaller, muted gray — acceptable visual substitute for Google's green URL display.
- **Button placement:** Below the snippet text, `type="secondary"` keeps it visually subordinate to the result content.

---

## 8. Dependencies

**Upstream (must be complete):**
- Phase 0 `[x] LOCKED` — `st.session_state.bridge_context_queue` must be initialized before any button click appends to it.

**Downstream (Phase 1 enables):**
- Phase 6 (Bridge Injection) — reads `bridge_context_queue` and prepends snippets to chat payload. Phase 1 is the producer; Phase 6 is the consumer.

**Package dependency:**
- `duckduckgo-search>=6.2.0` — already in `requirements.txt`. No API key required.
