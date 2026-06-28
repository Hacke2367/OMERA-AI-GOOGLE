# Changelog

All notable changes to Omera are recorded here.

## [v0.3.0] — 2026-06-28

Phase 3 (Document Ingestion) complete, on a free Mistral + Supabase stack with a hardened PDF pipeline.

### ✅ Added
- **Mistral AI integration** — chat (`mistral-small-latest`) and embeddings (`mistral-embed`, 1024-dim) via the `openai` package against `https://api.mistral.ai/v1`. Free tier, no card.
- **Robust PDF ingestion** — multi-column reading order, native ruled tables → markdown grids, repeated header/footer stripping, encrypted/owner-locked handling, and corrupt-file guards.
- **Clear PDF rejection** — scanned/image-only and broken-font (cid-garbage) PDFs are rejected with a specific, actionable message instead of a generic error.
- **Verification scripts** — `test_e2e.py` (live Mistral + Supabase, 7/7), `test_mistral.py`, `test_supabase.py`.

### 🔧 Changed
- **PDF engine** — `pypdf` → `pymupdf4llm` (layout-aware markdown) in `rag.py`.
- **Embeddings** — Gemini `text-embedding-004` (768) → Mistral `mistral-embed` (1024) in `db.py`.
- **Chat** — Gemini → Mistral in `right_pane.py`; model selector now lists Mistral Small/Large.
- **Supabase schema** — `documents.embedding` `vector(768)` → `vector(1024)`; RLS disabled (isolation stays app-level via `metadata.owner` + `filename`).
- **Dependencies** — `requirements.txt`: added `openai`, removed `google-genai`, `pypdf` → `pymupdf4llm`. `CLAUDE.md` §4.7/§5 updated.

### 🐛 Fixed
- **Scanned-PDF noise** — pymupdf4llm "picture … intentionally omitted" placeholders were passing the text check and getting embedded as junk; now stripped during normalization.
- **Garbage detection** — cid/replacement-char detection switched to a character-fraction metric that actually triggers on broken-font PDFs.

### ⚠️ Breaking Changes
- **Embedding dimension 768 → 1024** — the Supabase `documents` table and `match_documents` RPC must be (re)created at `vector(1024)`.
- **AI provider Gemini → Mistral** — `MISTRAL_API` env var is now required; `GEMINI_API_KEY` is no longer used.
- **PDF engine pypdf → pymupdf4llm** — new dependency (AGPL-licensed).

### 📝 Notes
- Mistral is a **temporary** free-tier stack; reverting to Gemini/OpenAI later is trivial (all OpenAI-compatible — change base_url + key + model).
- **Tier 1 PDF**: scanned PDFs are *rejected*, not OCR'd. OCR, chart/figure understanding (VLM), form fields, and multi-page/merged-cell tables are **deferred to Tier 2** (Docling) and were declined for dependency weight.
- `pymupdf4llm` is **AGPL** — revisit before any commercial release.
- **Next:** Phase 4 — Tri-State RAG Brain.
