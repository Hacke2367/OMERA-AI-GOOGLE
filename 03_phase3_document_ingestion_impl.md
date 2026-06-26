# Implementation Plan: Phase 3 — Document Ingestion Pipeline
**Spec:** `specs/03_phase3_document_ingestion.md`
**Status:** Code already written for 8/9 ACs — this plan implements the ONE remaining gap

---

> **Key Finding:** The full ingestion pipeline (uploader → extract/chunk → embed/insert)
> is already built and verified. **8 of 9 acceptance criteria pass as-is.** The only
> unimplemented item is **§4.5 / AC#5 — idempotent "skip-if-exists" re-upload.** The
> current code *appends* a fresh set of chunks every time the same `(owner, filename)`
> PDF is uploaded across sessions / after a profile switch, producing duplicate vectors.
> This plan adds the existence check and wires it into the upload handler. **Nothing
> else in Phase 3 needs to change.**

---

## Already Built — NO ACTION (verified against current code)

| Spec item | Location | Status |
|-----------|----------|--------|
| AC1 — `.pdf`-only uploader | `right_pane.py:70` | ✅ done |
| AC2 — spinner + success + `active_pdf`/`pdf_chunks_loaded` | `right_pane.py:72-80` | ✅ done |
| AC3 — 1 row/chunk, `metadata{owner,filename}`, 768-dim | `db.py:40-57` | ✅ done |
| AC4 — scanned PDF → `ValueError` → `st.error` | `rag.py:25-26`, `right_pane.py:81-82` | ✅ done |
| AC6 — two profiles isolated by `owner` | `db.py:53` | ✅ done |
| AC7 — no `streamlit` import in services | `rag.py`, `db.py` | ✅ done |
| AC8 — chunk 1000/150, 768-dim | `rag.py:28`, `db.py:33-36` | ✅ done |
| AC9 — in-memory bytes, no temp disk file | `rag.py:20-21` | ✅ done |
| **AC5 — re-upload does not duplicate rows** | **absent** | ❌ **THIS PLAN** |

---

## Files

| Action   | File                            | Reason |
|----------|---------------------------------|--------|
| MODIFY   | `src/services/db.py`            | Add `document_exists(owner, filename) -> bool` (pure-Python read). |
| MODIFY   | `src/components/right_pane.py`  | Import `document_exists`; branch `_handle_pdf_upload` to skip-or-ingest. |
| NO CHANGE| `src/services/rag.py`           | Existence check goes in the UI handler, not the service (see Decision 1). `embed_and_store_chunks` stays untouched. |
| NO CHANGE| `src/utils/session.py`          | No new state keys needed; reuses `active_pdf`, `pdf_chunks_loaded`. |
| NO CHANGE| `app.py`                        | `render_right_pane()` already wired. |

---

## Architecture Decisions

### Decision 1 — Existence check lives in the UI handler (`_handle_pdf_upload`), not in `rag.embed_and_store_chunks`
**What:** `_handle_pdf_upload()` calls `document_exists(owner, filename)` **before** `extract_and_chunk_pdf()`, and branches on the result.
**Rationale:** Spec §4.5 explicitly permits "`_handle_pdf_upload()` calls it." Two concrete wins:
  1. The UI must show **two different messages** — `st.info` (reused) vs `st.success` (freshly ingested). A bool returned to the UI makes that trivial; burying the check inside the void-returning `embed_and_store_chunks` would force a return-type change.
  2. Checking before `extract_and_chunk_pdf()` also **skips the wasted PDF text-extraction**, not just the embedding.
**Alternative:** Add the check inside `embed_and_store_chunks` and have it return a status enum. **Rejected** — changes the service's `-> None` contract, leaves extraction running needlessly, and spreads UX-message logic into the service layer (CLAUDE.md §4.2 forbids business/UI coupling drift).

### Decision 2 — `document_exists` lives in `db.py` and is imported directly by `right_pane.py`
**What:** New pure-Python function in `db.py`, imported alongside `similarity_search`.
**Rationale:** It is a Supabase read, identical in nature to `similarity_search`, which `right_pane.py` *already* imports directly from `db.py` (`right_pane.py:7`). Following the established import path keeps the diff consistent and zero-surprise.
**Alternative:** Expose it via a `rag.py` pass-through (like `embed_and_store_chunks`). **Rejected** — adds an indirection layer for a single-line read with no transformation.

### Decision 3 — Single state-update after the branch (no duplicated state block, no new helper)
**What:** Both branches (skip / fresh-ingest) fall through to **one** block that sets `active_pdf`, `pdf_chunks_loaded`, and resets `summary_text`/`translation_text`. Only the message (`st.info` vs `st.success`) and whether embedding runs differ.
**Rationale:** Avoids duplicating the 4-line state block and avoids introducing a single-use `_activate_pdf()` helper — both flagged by CLAUDE.md §0.2 (Simplicity) and §0.3 (Surgical Changes). The state transition is identical for both outcomes, so it belongs after the `if/else`.
**Alternative:** Duplicate the state block in each branch, or extract a helper. **Rejected** — duplication is ugly; a helper is speculative abstraction for two adjacent call sites in the same function.

### Decision 4 — Match via Supabase `.contains("metadata", {...})` (jsonb `@>`)
**What:** The query filters with the postgres jsonb containment operator, exactly matching the `match_documents` RPC's `metadata @> filter` semantics (Phase 0 schema, `specs/00...:118`).
**Rationale:** Guarantees the existence check and the retrieval RPC agree on what "this owner's file" means. `.limit(1)` keeps it cheap — we only need existence, not a count.
**Alternative:** `count="exact"` head request. **Rejected** — we don't need the number, only presence; `.limit(1)` + truthy `data` is simpler.

---

## Function Specifications

### `document_exists(owner: str, filename: str) -> bool`  *(NEW — `db.py`, place after `insert_document_chunks`, ~line 58)*
- **Purpose:** Report whether at least one chunk for this `owner` + `filename` is already stored.
- **Input:**
  - `owner` — active profile (`st.session_state.current_user`).
  - `filename` — uploaded PDF name.
- **Output:** `True` if ≥1 matching row exists, else `False`.
- **Raises:** Propagates any Supabase/network exception to the caller (the UI handler's `try/except` converts it to `st.error`). Does **not** swallow errors — a failed *check* must not be silently treated as "does not exist," which would re-trigger a duplicate insert.
- **Calls:** `_get_supabase()` → `.table("documents").select("id").contains("metadata", {"owner": owner, "filename": filename}).limit(1).execute()`; returns `bool(response.data)`.
- **Hard rule:** zero `streamlit` import (service layer).

### `_handle_pdf_upload() -> None`  *(MODIFY — `right_pane.py:68-82`)*
- **Purpose:** Unchanged role — render uploader, process a *new* upload. Now idempotent.
- **New behavior:** Inside the existing `try`, branch on `document_exists(current_user, name)`:
  - **True** → `st.info(f"📄 {name} is already loaded — reusing existing vectors.")` (no extract, no embed, no insert).
  - **False** → existing path: `extract_and_chunk_pdf` → `embed_and_store_chunks` → `st.success(...)`.
  - **Both** → fall through to the single shared state-update block.
- **Raises:** Nothing new uncaught — the existing `except Exception` now also covers a `document_exists` failure → `st.error`, and `active_pdf` is left unset.

---

## Logic Flow: `_handle_pdf_upload` (modified)

```
1. uploaded_file = st.file_uploader("Upload PDF", type=["pdf"], key="pdf_uploader")
2. IF not uploaded_file OR uploaded_file.name == active_pdf → return (no-op; existing guard)
3. with st.spinner("Processing {name}..."):
4.   try:
5.     IF document_exists(current_user, uploaded_file.name):        ← NEW
6.         st.info("📄 {name} is already loaded — reusing existing vectors.")
7.     ELSE:
8.         chunks = extract_and_chunk_pdf(uploaded_file)            ← existing
9.         embed_and_store_chunks(chunks, name, current_user)      ← existing
10.        st.success("✅ {name} loaded successfully!")
11.    # shared state update (runs for BOTH branches):              ← moved below if/else
12.    active_pdf        = uploaded_file.name
13.    pdf_chunks_loaded = True
14.    summary_text      = None
15.    translation_text  = None
16.  except Exception:
17.    st.error("Unable to read text from this PDF. Please upload a searchable document.")
```

**Branch contract:**
- IF exists → skip steps 8–10, vectors reused, no duplicate rows. ✅ AC5
- IF not exists → unchanged Phase-3 ingestion. ✅ AC2/AC3 preserved
- IF `document_exists` raises → except path; `active_pdf` NOT set (steps 12–15 skipped). ✅ matches §5 "read failure → st.error, active_pdf not set"

---

## Edge Case Implementation Map

| Edge Case (Spec §5 / §4.5) | Mechanism | Location |
|----------------------------|-----------|----------|
| Same `(owner, filename)` re-uploaded across sessions / after profile switch | `document_exists` → `True` → skip ingest, `st.info` | `right_pane.py` handler (new line 5) |
| Same filename, **different** owner | `.contains("metadata", {"owner": ...})` scoped by owner → `False` for the other user → ingests independently | `db.py document_exists` |
| `document_exists` DB/network failure | Not swallowed → bubbles to handler `except` → `st.error`; `active_pdf` stays unset (no false "loaded") | `right_pane.py:81-82` |
| Same file re-selected within one session | Pre-existing guard `name != active_pdf` short-circuits before the check even runs | `right_pane.py:71` |
| Partial prior ingestion (a failed mid-batch upload left some rows) | `document_exists` returns `True` on *any* match → would reuse a partial set. **Known limitation** — acceptable because `insert_document_chunks` does one batched `.insert(rows)` (all-or-nothing), so partial state is not normally reachable. | documented, no code |
| User wants to force re-ingest | Out of scope — spec §3 "Will NOT Do: no deletion/management UI." Skip is the defined behavior. | n/a |

---

## File Internal Layout

### `src/services/db.py` (after change)
```
Lines 1-11   — imports + module init (_genai, _supabase)        [unchanged]
Lines 14-21  — _get_supabase()                                  [unchanged]
Lines 24-37  — _embed()                                         [unchanged]
Lines 40-57  — insert_document_chunks()                         [unchanged]
NEW ~58-72   — document_exists(owner, filename) -> bool         ← ADD HERE
Lines ...    — similarity_search()                              [unchanged, shifts down]
```

### `src/components/right_pane.py` (after change)
```
Line 7       — from src.services.db import document_exists, similarity_search   ← EDIT import
Lines 68-83  — _handle_pdf_upload()  → add if/else branch + move state block    ← EDIT body
(everything else unchanged)
```

---

## Dependencies

### Required Imports
- `right_pane.py:7` — change `from src.services.db import similarity_search`
  → `from src.services.db import document_exists, similarity_search`
- `db.py` — no new imports (uses existing `_get_supabase`).

### Module Dependencies
- `st.session_state.current_user` — owner key (Phase 0 gate).
- `st.session_state.active_pdf`, `pdf_chunks_loaded`, `summary_text`, `translation_text` — all already initialized in `session.py` (Phase 0). No new session keys.
- Supabase `documents` table — `metadata` jsonb already indexed/queried by `match_documents`.

### Conflicts Found
- **None.** No existing function named `document_exists`, and no existing `.select(`/`.contains(` calls in `src/` (grep-verified). The change is purely additive in `db.py` and a surgical branch in `right_pane.py`.

---

## Hard Boundaries

Strictly forbidden in this change:
- [ ] No `import streamlit` in `db.py` — `document_exists` must stay pure Python.
- [ ] No new `st.session_state` keys — reuse `active_pdf` / `pdf_chunks_loaded`.
- [ ] Do NOT swallow exceptions inside `document_exists` (a failed check must not read as "does not exist").
- [ ] Do NOT add a delete/replace path — behavior is **skip**, not replace (spec §3 Will-NOT-Do).
- [ ] Do NOT change `embed_and_store_chunks` / `insert_document_chunks` / `extract_and_chunk_pdf`.
- [ ] Do NOT change the 768-dim embedding or 1000/150 chunking.
- [ ] Keep the diff surgical — no helper extraction, no reformatting of adjacent code.

---

## Acceptance Criteria

**AC5.1 — `document_exists` returns False for an un-ingested file**
```bash
python -c "from src.services.db import document_exists; print(document_exists('Boss', 'never_uploaded.pdf'))"
```
Expected: `False`

---

**AC5.2 — `document_exists` returns True after an upload**
1. Run `streamlit run app.py`, select **Boss**, upload `sample.pdf` → expect `✅ sample.pdf loaded successfully!`
2. Then:
```bash
python -c "from src.services.db import document_exists; print(document_exists('Boss', 'sample.pdf'))"
```
Expected: `True`

---

**AC5.3 — Re-upload does NOT duplicate rows (the core fix)**
1. In Supabase SQL editor, record the row count:
```sql
select count(*) from documents where metadata->>'owner'='Boss' and metadata->>'filename'='sample.pdf';
```
   → note `N`.
2. In the app, clear the uploader / start a fresh session as **Boss**, upload the **same** `sample.pdf` again.
   Expected UI: `📄 sample.pdf is already loaded — reusing existing vectors.` (an `st.info`, **not** `st.success`).
3. Re-run the SQL count.
Expected: count is **still `N`** (unchanged — no duplicate chunks inserted).

---

**AC5.4 — Cross-owner isolation preserved**
1. Switch profile to **Omera**, upload the same `sample.pdf`.
Expected: `✅ sample.pdf loaded successfully!` (fresh ingest — Omera had none).
2. SQL:
```sql
select metadata->>'owner' as owner, count(*) from documents
where metadata->>'filename'='sample.pdf' group by 1;
```
Expected: two independent owner groups (`Boss`, `Omera`); Boss's count unchanged from AC5.3.

---

**AC5.5 — Check failure does not falsely mark a doc loaded**
With invalid `SUPABASE_KEY` (simulate read failure), upload a PDF.
Expected: `st.error("Unable to read text...")` and `st.session_state.active_pdf` remains `None` (no action bar appears).

---

## Post-Implementation
After applying: run `graphify update .` (AST-only, free) to sync the graph, then run AC5.1–AC5.5. On green, mark roadmap tasks **3.1 / 3.2 / 3.3** `[x] LOCKED` in `docs/project_devlopment.md` (your call per the Stop-and-Wait rule).
