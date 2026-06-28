
# CLAUDE.md

This file provides strict guidance to Claude Code (claude.ai/code) when working in this repository. 

---

## 0. BEHAVIORAL DISCIPLINE (CRITICAL OPERATING RULES)

**Tradeoff:** These guidelines heavily bias toward caution, precision, and simplicity over speculative speed.

### 1. Think Before Coding
* **Don't assume. Don't hide confusion. Surface tradeoffs.**
* State your assumptions explicitly before writing code. If a requirement in the active spec is ambiguous, **STOP. Name what is confusing, present the possible interpretations, and ask the user to pick.** Do not choose silently.
* If you know a simpler, more standard Pythonic way to achieve the goal than what is requested, speak up. Push back gently when warranted.

### 2. Simplicity First
* **Write the minimum code that solves the immediate problem. Zero speculative engineering.**
* No features beyond what was asked in the active Phase.
* No abstractions, base classes, or helper files for single-use code.
* No "flexibility", "future-proofing", or "configurability" that wasn't requested.
* No complex error handling for impossible edge cases. 
* *The Acid Test:* Ask yourself, *"Would a brutal Senior Staff Engineer call this overcomplicated?"* If yes, delete half of it.

### 3. Surgical Changes (Protect the Git Diff)
* **Touch ONLY what you must. Clean up strictly your own mess.**
* When editing existing files, do NOT "improve" adjacent code, rewrite comments, or fix pre-existing bad formatting. 
* Match the existing file's coding style exactly, even if you personally prefer a different syntax.
* If your new logic makes pre-existing imports, variables, or functions orphaned/dead, delete them. Do NOT touch pre-existing dead code unless explicitly instructed.
* *The Acid Test:* Every single green line in your diff must trace directly to the user's immediate prompt.

### 4. Goal-Driven Execution (Adapted for UI Prototyping)
* Since this repo has no automated `pytest` suite, **your success criteria are verified via terminal scripts or the Streamlit UI.**
* Before writing a multi-step feature, output a 3-line verification plan:
  ```text
  1. [Write search.py] -> verify: run `python src/services/search.py` in terminal.
  2. [Wire UI widget] -> verify: check session_state update on button click.

```

---

## 1. PROJECT OVERVIEW

**Omera** — a dual-pane Streamlit research workspace.

* **Left Viewport:** A DuckDuckGo-powered live Search Engine Results Page (SERP).
* **Right Viewport:** A document-aware AI assistant (Chat + PDF RAG grounded over Supabase `pgvector`).
* *Scope Boundary:* This is strictly a single-user functional prototype. Do not optimize for high concurrency or enterprise traffic.

---

## 2. COMMANDS & SETUP

```bash
# Setup (first time)
python -m venv venv
venv/Scripts/activate          # Windows (Git Bash: source venv/Scripts/activate)
pip install -r requirements.txt
cp .env.example .env           # Fill OPENAI_API_KEY, SUPABASE_URL, SUPABASE_KEY

# Run the app
streamlit run app.py

```

* **One-Time Provisioning Rule:** Before the app works, the Supabase backend must be provisioned once by running the SQL found in `docs/active_spec.md` inside the Supabase SQL Editor.
* **Vector Sync:** The embedding dimension is strictly **768** (Gemini `text-embedding-004`). This number must remain strictly hardcoded and synced between the PostgreSQL schema and `src/services/db.py`.
* *Note:* There is no linting, unit testing, or CI/CD pipeline configured. Do not generate configuration files for them.

---

## 3. DEVELOPMENT PROTOCOL (MANDATORY SDD ROADMAP)

Progress is tracked strictly via `docs/project_development.md` across locked phases (Phase 0 to 7).

1. **The Stop-and-Wait Rule:** You are strictly forbidden from writing code for Phase `N+1` until the user explicitly marks all tasks in Phase `N` as `[x] LOCKED`.
2. **The Spec Handshake:** Before writing code for any phase, ask the user: *"Please provide the Implementation Spec for Phase X."* (The user will paste it into `docs/active_spec.md`). Read it, verify it against Section 0 above, and execute.
3. **Iterative Delivery:** Never output a 400-line monolithic script in a single response. Build module-by-module.

---

## 4. ARCHITECTURAL BOUNDARIES

### 4.1 The Entry Point (`app.py`)

* **Hard Cap: 45 Lines.** It strictly does three things: sets page config, calls `init_session_state()`, and routes views (`if not current_user -> render_gate() else col1, col2`).

### 4.2 Layered Separation

* `src/components/` — UI only (Streamlit widgets). Zero business logic.
* `src/services/` — Pure Python brain (`search.py`, `rag.py`, `db.py`). **Importing `streamlit` inside this folder is strictly illegal.**
* `src/utils/session.py` — The single source of truth for `st.session_state` initialization.

### 4.3 State is Everything

Streamlit reruns the entire script top-to-bottom on every click. **100% of application state lives in `st.session_state`.** Module-level global variables are banned. All state callbacks must mutate the dictionary and immediately fire `st.rerun()`.

### 4.4 Tri-State Chat Engine (`right_pane._handle_chat_input`)

Routed via document presence + UI toggle (`_SYSTEM_PROMPTS` A/B/C):

* **State A (No PDF):** Standard AI assistant.
* **State B (PDF Active + Toggle OFF):** Hybrid Mode (Retrieved vector chunks + LLM general world knowledge).
* **State C (PDF Active + Toggle ON):** Grounded RAG (Strictly answer from retrieved chunks; if missing, output fixed refusal string).
* *Token Window:* Strictly pass only `chat_history[-6:]` to the OpenAI API.

### 4.5 Multi-Tenant Data Isolation (Zero Tolerance)

Every Supabase write/read MUST be scoped by `owner` (active profile) **and** `filename`.

* `insert_document_chunks` must attach `metadata={"owner": user, "filename": fname}`.
* `similarity_search` must filter by both via the `match_documents` RPC. *Users must be 100% blind to each other's data.*

### 4.6 The Bridge Pipeline

Clicking *"↗ Use as Context"* on a Left-Pane SERP card pushes the text into `st.session_state.bridge_context_queue`. The Right Pane displays a pill badge. On the user's next chat submission, the queued text is silently prepended to the API system payload (hidden from the UI chat thread), and the queue is flushed.

### 4.7 Document Ingestion

`pymupdf4llm` (layout-aware markdown) -> `RecursiveCharacterTextSplitter(chunk_size=1000, overlap=150)` -> Gemini `text-embedding-004` -> Supabase DB.

* Catch image-only/scanned PDFs, raise a clean `ValueError`, and surface `st.error()` in the UI. Never allow a corrupted PDF to break the Streamlit rerun loop.

---

## 5. LOCKED TECH STACK & GUARDRAILS

* **Language:** Python 3.11+ (Mandatory type hinting on all functions; Google-style docstrings on service utilities).
* **Allowed Packages:** `streamlit`, `openai`, `supabase`, `pymupdf4llm`, `langchain_text_splitters`, `duckduckgo_search`. *Importing anything else requires explicit user authorization.* *(Note: `pymupdf4llm` is AGPL — revisit before any commercial release.)*
* **UI Widgets:** Strictly native (`st.chat_message`, `st.chat_input`, `st.file_uploader`, `st.button`, `st.expander`). No custom HTML/JS CSS hacks.
* **AI Models:** `gpt-4o-mini` (Chat/Summary/Translate), Gemini `text-embedding-004` (Vectors).

```

## graphify

This project has a knowledge graph at `graphify-out/`. **Always use it before grepping or reading raw source files — it saves significant tokens.**

```bash
graphify query "<question>"          # broad codebase questions (BFS traversal)
graphify path "<NodeA>" "<NodeB>"    # how two concepts are connected
graphify explain "<concept>"         # focused explanation of one node
graphify update .                    # rebuild after code changes (AST-only, free)
```

Rules:
- **Check first:** if `graphify-out/graph.json` exists, run `graphify query` before any Grep/Read/Glob on source files.
- Use `graphify path` for "how does X connect to Y?" questions.
- Use `graphify explain` for deep-dive on a single function, class, or concept.
- Read `graphify-out/GRAPH_REPORT.md` only for full architecture review — it is large; prefer the query commands above.
- After every code edit, run `graphify update .` to keep the graph in sync (no LLM cost, AST only).
- If `graphify-out/graph.json` does not exist yet, run `/graphify .` to build it before asking codebase questions.
