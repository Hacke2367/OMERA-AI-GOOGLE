# MASTER DEVELOPMENT ROADMAP: PROJECT OMERA
**Methodology:** Spec-Driven Development (SDD) & Iterative Milestones

---

## 0. DEV PROTOCOL FOR CLAUDE (MANDATORY OPERATING RULES)

1. **The Stop-and-Wait Rule:** This file is our absolute source of truth for progress. You (Claude) are strictly forbidden from writing code for `Phase (N+1)` until the user explicitly marks all tasks in `Phase (N)` as `[x] LOCKED`.
2. **The Spec Handshake:** Before writing the Python code for any phase below, you must ask the user: *"Please provide the Implementation Spec for Phase X."* Do not assume the implementation details.
3. **Coding Standards (Global):**
   * Language: Strict Python 3.11+
   * Type Hinting: Mandatory for all functions (e.g., `def parse(text: str) -> List[str]:`).
   * Docstrings: Google-style docstrings required for all backend utility functions.
   * State Mutability: Zero global variables. 100% of state lives in `st.session_state`.

---

## PHASE 0: FOUNDATION & THE IDENTITY GATE
**Goal:** Initialize the project shell, connect to Supabase, and build the zero-password profile gate.

- [x] **0.1 Environment Setup** — LOCKED
  - Generate `requirements.txt`.
  - Provide `.env.example` template.
- [x] **0.2 Database Provisioning** — LOCKED
  - Provide the exact PostgreSQL code to run in Supabase SQL Editor to enable `pgvector` and create the `documents` table.
- [x] **0.3 The Monolith Shell (`app.py`)** — LOCKED
  - Initialize standard `st.session_state` dictionary keys.
  - Set page config to `layout="wide"`.
- [x] **0.4 The Identity Gate View** — LOCKED
  - Build the landing screen rendering the 4 user selection buttons (`Omera`, `Boss`, `User_3`, `User_4`).
  - Wire session locking logic so `st.rerun()` routes the user to the main workspace.

---

## PHASE 1: THE LEFT VIEWPORT (SEARCH ENGINE)
**Goal:** Build a functional Google-like Search Engine Results Page (SERP) powered by DuckDuckGo.

- [x] **1.1 Search Orchestrator Utility** — LOCKED
  - Create a clean wrapper function using `duckduckgo-search` (`DDGS`) returning standardized JSON.
- [x] **1.2 SERP UI Rendering** — LOCKED
  - Implement Left Pane search input bar.
  - Render search results as clean vertical visual cards (Title hyperlink, green URL text, body snippet).
- [x] **1.3 The Bridge Action Trigger** — LOCKED
  - Attach the `[ ↗ Use as Context ]` button to every rendered card.
  - Wire button callback to push the selected string into `st.session_state.bridge_context_queue`.

---

## PHASE 2: THE RIGHT VIEWPORT (PURE CHAT ENGINE)
**Goal:** Establish a standard conversational LLM interface before introducing document complexity.

- [x] **2.1 Chat UI Shell** — LOCKED
  - Render scrollable chat container using native `st.chat_message`.
  - Render fixed `st.chat_input` box at the bottom of the Right Pane.
- [x] **2.2 LLM Orchestration (State A)** — LOCKED
  - Wire standard `gemini-2.5-flash` API completion call (migrated from OpenAI `gpt-4o-mini`).
  - Implement Token Sliding Window protection (passing only the last 6 messages to the API).
  - Model selector dropdown (Gemini 2.5 / 2.0 Flash) + graceful quota/error handling.

---

## PHASE 3: DOCUMENT INGESTION PIPELINE
**Goal:** Enable secure PDF uploading, text chunking, and database vector embedding.

- [x] **3.1 File Uploader Component** — LOCKED
  - Place `st.file_uploader` (restricted strictly to `.pdf`) at the top of the Right Pane.
- [x] **3.2 Text Extraction & Chunking Utility** — LOCKED
  - Write pure Python function utilizing `pypdf` to extract text.
  - Pass text through LangChain `RecursiveCharacterTextSplitter`.
- [x] **3.3 Embedding & DB Insertion** — LOCKED
  - Generate vectors via Gemini `text-embedding-004` (768-dim).
  - Write Supabase insert function attaching `owner: st.session_state.current_user` to every chunk's metadata.

---

## PHASE 4: THE TRI-STATE RAG BRAIN
**Goal:** Upgrade the chat engine to respect uploaded documents and the "Stick on PDF" toggle.

- [ ] **4.1 Supabase Similarity Search Utility**
  - Write the `rpc` / vector query function filtering strictly by `active_user` and `active_filename`.
- [ ] **4.2 The "Stick on PDF" Toggle Widget**
  - Render the UI checkbox toggle above the chat window.
- [ ] **4.3 State C Implementation (Grounded RAG)**
  - Wire strict system prompt forcing the LLM to answer *exclusively* from retrieved chunks.
- [ ] **4.4 State B Implementation (Hybrid RAG)**
  - Wire open system prompt allowing the LLM to combine retrieved chunks with general world knowledge.

---

## PHASE 5: CONTEXTUAL DOCUMENT UTILITIES
**Goal:** Implement the "Summarize" and "Translate" one-click executive tools.

- [ ] **5.1 Action Bar Layout**
  - Render horizontal action buttons (`[📑 Summarize]`, `[🌐 Translate]`) next to the RAG toggle.
- [ ] **5.2 Executive Summarizer Pipeline**
  - Wire LLM prompt to extract core dates, metrics, and takeaways -> render inside `st.expander`.
- [ ] **5.3 Language Translator Pipeline**
  - Wire auto-detect translation prompt -> render inside `st.expander`.

---

## PHASE 6: CROSS-PANE "BRIDGE" INJECTION
**Goal:** Connect Phase 1 (SERP queue) to Phase 2/4 (Chat Input).

- [ ] **6.1 Active Queue UI Pill**
  - Render a dynamic notification badge over the chat box showing attached web snippets.
- [ ] **6.2 Prompt Pre-pend Logic**
  - Intercept user's chat submission -> silently merge queued web snippets into the API payload -> flush the queue.

---

## PHASE 7: MVP STRESS & ISOLATION AUDIT
**Goal:** Verify multi-tenant privacy before deploying to Render.

- [ ] **7.1 Privacy Isolation Test**
  - Upload `secret.pdf` as `Boss`. Switch profile to `Omera`. Attempt to query `secret.pdf`. Verify system returns blind response.
- [ ] **7.2 Ephemeral Storage Audit**
  - Verify zero temporary files are left sitting in local disk storage post-ingestion.

---

## PHASE 8: PERSISTENT & RESUMABLE CHAT HISTORY
**Goal:** Save conversations per user and let the user revisit and continue any past chat (standard chatbot behavior). Multi-tenant isolation is mandatory — users must be blind to each other's conversations.

- [ ] **8.1 Conversations Table Provisioning**
  - Provide SQL to create a `conversations` table in Supabase (`id`, `owner`, `title`, `messages` jsonb, `updated_at`).
  - Every read/write strictly scoped by `owner` (active profile) — same isolation rule as `documents`.
- [ ] **8.2 Persistence Service (`src/services/chats.py`)**
  - Pure Python (zero Streamlit imports): `save_conversation`, `list_conversations`, `load_conversation`, `delete_conversation` — all filtered by `owner`.
- [ ] **8.3 Save / Auto-Save Logic**
  - After each completed turn, upsert the active conversation. Derive a title from the first user message.
- [ ] **8.4 History Sidebar UI**
  - Render a list of the active user's past conversations (title + timestamp). Click loads that conversation into `st.session_state.chat_history` and resumes it.
  - `+ New Chat` starts a fresh conversation (clears active id + history).