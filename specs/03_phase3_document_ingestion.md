# Spec: Phase 3 — Document Ingestion Pipeline
**Version:** 1.0.0 | **Component:** `src/components/right_pane.py` + `src/services/rag.py` + `src/services/db.py`
**Status:** Ready for Implementation (documents as-built pipeline + one corrective delta)

---

## 1. Problem Statement

After Phase 2, the right pane is a working pure-LLM chat (State A), but it has no knowledge of any document. The core value proposition of Omera — a *document-aware* assistant that answers from the user's own PDFs without leaking them into a public chat window — cannot exist until uploaded PDFs are turned into searchable vectors.

Phase 3 builds the **ingestion half** of that pipeline: take a user-uploaded PDF, extract and chunk its text, embed each chunk, and persist the vectors to Supabase `pgvector` — every row strictly tagged with the active profile (`owner`) and `filename`. It does **not** retrieve or answer from those vectors; that is Phase 4's job. Phase 3 is the producer; Phase 4 is the consumer.

> **Implementation note:** The upload → extract → chunk → embed → insert path already exists in code (`_handle_pdf_upload`, `extract_and_chunk_pdf`, `embed_and_store_chunks`, `insert_document_chunks`). This spec documents that as-built pipeline as the source of truth **with one corrective delta**: re-uploading a PDF whose chunks already exist for the active owner must be **skipped** (idempotent), not re-inserted. The current code appends duplicates; see §4.5 and §6.

---

## 2. Objective

Turn a user-uploaded `.pdf` into owner-scoped, 768-dimensional vector rows in the Supabase `documents` table, set it as the session's active document, and surface clean success/error feedback — without ever crashing the Streamlit rerun loop.

---

## 3. Scope & Constraints

**Will Do:**
- Render an `st.file_uploader` restricted to `type=["pdf"]` in the right pane.
- Extract text from the PDF with `pypdf` and split it with `RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)`.
- Embed each chunk via Gemini `text-embedding-004` (768-dim) and batch-insert into Supabase `documents`, tagging every row with `metadata = {"owner": current_user, "filename": filename}`.
- Skip ingestion if chunks for this `owner` + `filename` already exist (idempotent re-upload).
- Set `st.session_state.active_pdf = filename` and `st.session_state.pdf_chunks_loaded = True` on success.
- Show `st.spinner` during processing, `st.success` on completion, and `st.error` with the fixed message on failure.
- Raise a clean `ValueError` for image-only / scanned (no extractable text) PDFs and surface it as `st.error`.

**Will NOT Do:**
- No similarity search / retrieval / RAG answering — that is Phase 4.
- No "Stick on PDF" toggle, Summarize, or Translate — those are Phases 4 and 5.
- No multi-file / folder ingestion in the UI — single active PDF at a time (the service signatures already accept lists of chunks, but the UI uploads one file).
- No OCR or image-based text recovery for scanned PDFs — they are rejected with a clean error.
- No persistent local disk writes — the PDF is read from memory bytes only (ephemeral; audited in Phase 7).
- No deletion/management UI for previously ingested documents.
- No embedding-cost batching, async, or retry/backoff logic.

**Hard Rules:**
- **Layered separation:** `src/services/rag.py` and `src/services/db.py` must have **zero `import streamlit`** — pure Python only. All Streamlit widgets/feedback live in `right_pane.py`.
- **Multi-tenant isolation (zero tolerance):** every inserted row's `metadata` MUST contain both `owner` (active profile) and `filename`. No row may be written without an `owner`.
- **Embedding dimension is fixed at 768** (Gemini `text-embedding-004`) and must stay in sync with the `documents.embedding vector(768)` column and the `match_documents` RPC signature. Do not introduce a 1536-dim path.
- **Fail-safe parsing:** all extraction + embedding + DB calls in the UI handler are wrapped so that no exception (corrupt PDF, DB error, embedding error) ever breaks the Streamlit rerun — failures render `st.error` and the app stays alive.
- **Chunking parameters are fixed:** `chunk_size=1000`, `chunk_overlap=150`. Do not change.

---

## 4. Core Design

### 4.1 Data Flow

```
User selects file in st.file_uploader (type=["pdf"])
        │  UploadedFile (in-memory bytes)
        ▼
_handle_pdf_upload()                         ← right_pane.py (UI + orchestration)
        │  guard: only process if name != active_pdf
        ▼
extract_and_chunk_pdf(uploaded_file)         ← rag.py (pure Python)
        │  pypdf read → join page text → ValueError if empty
        │  RecursiveCharacterTextSplitter(1000, 150)
        ▼
list[str] chunks
        │
        ▼
document_exists(owner, filename)?            ← db.py (NEW — see §4.5)
        ├── True  → skip insert, set active, done
        └── False ↓
embed_and_store_chunks(chunks, filename, owner)   ← rag.py
        ▼
insert_document_chunks(chunks, filename, owner)   ← db.py
        │  for each chunk: _embed(chunk) → 768-dim vector
        │  rows = [{content, embedding, metadata:{owner, filename}}, ...]
        ▼
supabase.table("documents").insert(rows).execute()
        ▼
st.session_state.active_pdf = filename
st.session_state.pdf_chunks_loaded = True
st.success("✅ {filename} loaded successfully!")
```

### 4.2 UI Layer — `_handle_pdf_upload()` (`right_pane.py`)

```
_handle_pdf_upload() -> None
```

- Renders `st.file_uploader("Upload PDF", type=["pdf"], key="pdf_uploader")`.
- Only acts when a file is present **and** its name differs from `st.session_state.active_pdf` (prevents re-processing on every rerun).
- Wraps the full extract → (existence check) → embed → store sequence in `st.spinner(f"Processing {name}...")` and a `try/except Exception`.
- On success: set `active_pdf`, `pdf_chunks_loaded = True`, reset `summary_text` and `translation_text` to `None` (stale Phase-5 outputs from a previous doc must not leak), and show `st.success`.
- On any exception: show `st.error("Unable to read text from this PDF. Please upload a searchable document.")` — fixed string.

### 4.3 Extraction & Chunking — `extract_and_chunk_pdf()` (`rag.py`)

```
extract_and_chunk_pdf(uploaded_file) -> list[str]
```

- Reads raw bytes (`uploaded_file.read()`), opens with `pypdf.PdfReader(io.BytesIO(...))`.
- Concatenates `page.extract_text() or ""` across all pages.
- If the joined text is empty/whitespace → `raise ValueError("No readable text found in PDF.")`.
- Otherwise splits via `RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)` and returns the chunk list.

### 4.4 Embedding & Insertion — `insert_document_chunks()` (`db.py`)

```
insert_document_chunks(chunks: list[str], filename: str, owner: str) -> None
_embed(text: str) -> list[float]   # 768-dim, Gemini text-embedding-004
```

- `_embed` calls `genai.Client().models.embed_content(model="models/text-embedding-004", contents=text)` and returns `result.embeddings[0].values` (768 floats).
- Builds one row per chunk: `{"content": chunk, "embedding": _embed(chunk), "metadata": {"owner": owner, "filename": filename}}`.
- Single batched `supabase.table("documents").insert(rows).execute()`.
- `embed_and_store_chunks()` in `rag.py` is the thin pass-through the UI calls (keeps the UI ignorant of `db.py` internals).

### 4.5 Idempotent Re-upload — `document_exists()` (`db.py`) — CORRECTIVE DELTA

The current code does **not** check for prior ingestion, so re-uploading the same PDF (e.g., after a profile switch, or in a new session) inserts a second full set of chunks → duplicate vectors that skew retrieval. Per the chosen behavior (**skip if exists**), add:

```
document_exists(owner: str, filename: str) -> bool
```

- Queries `documents` for at least one row whose `metadata` matches `{"owner": owner, "filename": filename}` (e.g. `.select("id").contains("metadata", {...}).limit(1)`).
- Returns `True` if any row is found.

`_handle_pdf_upload()` calls it (or `embed_and_store_chunks` wraps it) **before** embedding:
- If `True` → skip extraction/embedding/insert entirely, set `active_pdf` + `pdf_chunks_loaded`, show an informational `st.info(f"📄 {filename} is already loaded — reusing existing vectors.")`.
- If `False` → proceed with the full pipeline.

> This keeps ingestion idempotent per `(owner, filename)` without adding deletion semantics. Two **different** users uploading the same filename remain fully isolated (existence check is scoped by `owner`).

### 4.6 Embedding Provider — Canonical Stack

- **Embeddings:** Gemini `text-embedding-004` → **768 dimensions**. This supersedes the stale OpenAI `text-embedding-3-small` / 1536 references in `CLAUDE.md`, `docs/project_context.md`, and `docs/project_devlopment.md`. The live code (`db.py`) and the Phase 0 schema spec are the authority.

---

## 5. Edge Cases & Error Handling

| Case | Handling |
|------|----------|
| Scanned / image-only PDF (no extractable text) | `extract_and_chunk_pdf` raises `ValueError` → caught in `_handle_pdf_upload` → `st.error("Unable to read text from this PDF. Please upload a searchable document.")`. App stays alive. |
| Corrupt / unparseable PDF bytes | `pypdf` raises → caught by the same `except Exception` → same `st.error`. |
| Non-PDF file | `st.file_uploader(type=["pdf"])` blocks selection natively — handler never sees it. |
| Same file re-selected within one session | Guard `uploaded_file.name != active_pdf` short-circuits; no reprocessing. |
| Same `(owner, filename)` re-uploaded across sessions / after profile switch | `document_exists()` returns `True` → ingestion skipped, vectors reused (no duplicates). |
| Embedding API failure (quota / network) mid-ingest | Exception caught → `st.error` shown; partial rows may have been inserted if failure occurs after some inserts — acceptable for prototype (single batched insert minimizes this; the whole `rows` list is embedded *then* inserted in one call). |
| Supabase insert failure | Caught → `st.error`; `active_pdf` is **not** set, so the app does not falsely believe a doc is loaded. |
| Empty PDF (0 pages or all-blank pages) | Joined text is empty → `ValueError` → `st.error`. |
| Very large PDF (many chunks) | No hard cap; `st.spinner` covers latency. Acceptable for single-user prototype. |
| User switches profile after upload | `active_pdf` lives in `st.session_state`; Phase 4 retrieval is owner-scoped, so a switched profile cannot read the prior owner's vectors. |

---

## 6. Acceptance Criteria

1. The right pane shows an "Upload PDF" file uploader that accepts **only** `.pdf` files.
2. Uploading a valid text-based PDF shows a processing spinner, then `"✅ {filename} loaded successfully!"`, and sets `st.session_state.active_pdf == filename` and `pdf_chunks_loaded == True`.
3. After a successful upload, the Supabase `documents` table contains one row **per chunk**, each with `metadata.owner == current_user` and `metadata.filename == filename`, and a 768-element `embedding`.
4. Uploading a scanned/image-only PDF shows `"Unable to read text from this PDF. Please upload a searchable document."` and the app does **not** crash (rerun loop survives).
5. Re-uploading a PDF already ingested for the same profile does **not** create additional rows in `documents` (row count for that `owner`+`filename` is unchanged) and shows the "already loaded — reusing existing vectors" info.
6. The same filename uploaded by two **different** profiles produces two independent, owner-scoped row sets; neither profile's existence check sees the other's.
7. `src/services/rag.py` and `src/services/db.py` contain **no** `import streamlit`.
8. Chunking uses exactly `chunk_size=1000, chunk_overlap=150`, and embeddings are exactly 768-dimensional.
9. No temporary `.pdf` (or other) file is written to local disk during or after ingestion (bytes read from memory only).

---

## 7. Data Schema

Phase 3 writes to the `documents` table provisioned in Phase 0 (no schema change required):

```sql
create table if not exists documents (
  id         bigserial primary key,
  content    text not null,
  embedding  vector(768),                 -- Gemini text-embedding-004
  metadata   jsonb default '{}'::jsonb,   -- {"owner": <profile>, "filename": <pdf name>}
  created_at timestamptz default now()
);
```

- Phase 3 populates `content`, `embedding`, and `metadata` only.
- `metadata` is the isolation key — Phase 4's `match_documents` RPC filters via `metadata @> {"owner", "filename"}`.

---

## 8. Dependencies

**Upstream (must be complete):**
- Phase 0 `[x] LOCKED` — `documents` table + `match_documents` RPC provisioned (768-dim); `active_pdf`, `pdf_chunks_loaded` initialized in `session.py`.
- Phase 2 `[x] LOCKED` — right pane render loop exists; `_handle_pdf_upload()` slots into `render_right_pane()`.
- Valid `GEMINI_API_KEY`, `SUPABASE_URL`, `SUPABASE_KEY` in `.env`.

**Package dependencies (already in `requirements.txt`):**
- `pypdf>=4.2.0`, `langchain-text-splitters>=0.2.0`, `google-genai>=1.0.0`, `supabase>=2.4.0`.

**Downstream (Phase 3 enables):**
- Phase 4 (Tri-State RAG) — `similarity_search` reads exactly the owner+filename-scoped vectors Phase 3 writes.
- Phase 5 (Summarize / Translate) — both pull chunks via the same owner-scoped retrieval over Phase 3's vectors.
