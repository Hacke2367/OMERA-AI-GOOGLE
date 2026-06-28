# Progress

## Done ✅
- **Phase 0 — Foundation** (app shell, session state, identity gate, styling)
- **Phase 1 — Left Viewport** (DuckDuckGo web search SERP)
- **Phase 2 — Right Viewport** (tri-state chat engine, action bar, bridge pipeline)
- **Phase 3 — Document Ingestion**
  - PDF upload → extract → chunk → embed → Supabase, with idempotent re-upload (`document_exists`)
  - PDF pipeline upgraded to `pymupdf4llm` (Tier 1): multi-column, ruled tables, header/footer stripping, encrypted/corrupt handling, scanned/garbage rejection
  - All 6 PDF problems verified (`test_pdf_types.py` 12/12, `test_e2e.py` 7/7)
- **Infra** — Free Mistral stack (chat + 1024-dim embeddings); Supabase `documents` at `vector(1024)`, RLS off, `match_documents` RPC

## WIP 🔄
- (paused — finalizing before Phase 4)

## Planned 📋
- **Phase 4 — Tri-State RAG Brain** (formalize State A/B/C grounding) ← next
- Phases 5–7 per `docs/project_devlopment.md`
- Revert to Gemini/OpenAI when billing is available (trivial — all OpenAI-compatible)
- Tier 2 PDF (Docling: OCR, charts, form fields, complex tables) — only if scanned/complex docs become a requirement
