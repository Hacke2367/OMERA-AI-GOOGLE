# SECTION 1: PROJECT OVERVIEW & VISION

## 1.1 Working Title
**Project Omera** (Dual-Pane Enterprise Research Workspace)

## 1.2 Core Objective
To build a specialized, single-screen web workspace that eliminates "Context-Switching Fatigue" for corporate users. It bridges a live Search Engine interface on the left half of the screen with an advanced, Document-Aware AI Assistant on the right half.

## 1.3 The Problem Statement
Corporate knowledge workers (executives, analysts) frequently deal with dense PDFs (Contracts, Legal files, Market Research). To verify facts or get definitions, they have to constantly jump between their PDF viewer, Google tabs, and ChatGPT tabs. This leads to:
1. Severe mental fatigue and lost train of thought.
2. High corporate data breach risks when users copy-paste proprietary documents into public AI chat windows.

## 1.4 Target Domain & Persona
While the system architecture is domain-agnostic (capable of reading any standard PDF), its primary operational domain is **Legal Analysis and Corporate Research**. Therefore, the AI assistant's persona must default to being highly objective, analytically precise, factual, and strictly bound to the source text.

## 1.5 Core UX Philosophy: The "Dual-Viewport"
* **The Left Viewport (Search Engine):** Must replicate the visual and functional sensation of browsing Google/Chrome natively (Search bar, clean clickable link list, snippet previews). *Note to Dev: Since standard search engines block `<iframe src="google.com">` via X-Frame-Options, the frontend must render a clean, custom Search Engine Results Page (SERP) powered by a dedicated Web Search API.*
* **The Right Viewport (AI + PDF Analyzer):** A dynamic conversational interface. When idle, it acts as a smart chat assistant. When a user uploads a PDF, the UI dynamically transforms to unlock document-specific tools.

## 1.6 Definition of Done (The "Khilona" Phase)
This current phase is strictly a **Functional Prototype**. It is deemed successful when an end-to-end single-user "Happy Path" works flawlessly:
1. User uploads a complex PDF -> system parses it successfully.
2. UI dynamically reveals 3 contextual buttons: `Stick on PDF`, `Summarize`, `Translate`.
3. Clicking `Summarize` returns a clean, structured breakdown of that PDF.
4. Clicking `Stick on PDF` and asking a niche question yields an answer sourced strictly from the text (or returns *"I don't know based on this document"*).
5. User highlights text on the Left SERP -> clicks a `Send to AI` bridge button -> the text pre-populates into the Right Chat input box.
*Zero optimization for high concurrent user traffic or heavy scalability is required at this phase.*

---

# SECTION 2: TECHNICAL STACK & ARCHITECTURE PARADIGM

## 2.1 Core Architectural Paradigm: "The Python Monolith"
To maximize prototype velocity and keep the codebase strictly unified, we are using a **Single-App Monolith approach**.
* Streamlit will handle **both** the UI presentation layer and the backend RAG / API orchestration layer.
* *Instruction to Dev:* Do NOT spin up a separate FastAPI/Express server. All PDF parsing, embedding generation, and database calls must happen natively within the Streamlit lifecycle.

## 2.2 The Locked Technology Stack
* **Frontend & UI Engine:** `streamlit` (v1.35.0 or higher)
  * *Layout Rule:* Use `st.columns([1, 1], gap="medium")` to strictly enforce the 50% Left (SERP) and 50% Right (AI Chat) split-viewport.
* **Document Processing:** `pypdf` (Lightweight text extraction).
* **AI Orchestration:** `langchain-core` & `langchain-community` (Used strictly for `RecursiveCharacterTextSplitter` and standard LLM wrapper calls).
* **Vector Database:** `Supabase` (utilizing the `pgvector` extension via the official `supabase-py` SDK).
* **Live Search Engine Provider:** `duckduckgo-search` (Python package `DDGS`). *Why: It requires ZERO API keys, has no rate limits for prototyping, and returns clean title/body/href JSON that easily maps to a Google-like UI.*
* **LLM & Embeddings Provider:** OpenAI API
  * *Conversational Model:* `gpt-4o-mini` (Fast, highly cost-effective for prototype loop).
  * *Embedding Model:* Gemini `text-embedding-004` (768-dim).

## 2.3 Critical Streamlit Engineering Constraints for Claude
1. **The Rerun Trap (Session State Mastery):** Streamlit reruns the entire Python script from top to bottom on every user interaction (button click, chat send). **Therefore, 100% of the application state MUST be locked inside `st.session_state`.** This includes:
   * `st.session_state.chat_history`
   * `st.session_state.active_pdf_name`
   * `st.session_state.pdf_chunks_loaded` (boolean)
   * `st.session_state.bridge_snippet`
2. **The Bridge Implementation in Streamlit:**
   * When a user clicks "Send to AI" on a Left-Pane search result, the callback function must append that result's text to `st.session_state.bridge_snippet` and trigger `st.rerun()`.
   * The Right-Pane chat widget must check: `if st.session_state.bridge_snippet:`, render a temporary "Attached Context" pill inside the chat box ready for the user's next prompt.
3. **No Frivolous UI Hacks:** Do not attempt complex custom HTML/JS injections to override Streamlit's native design. Rely strictly on native widgets: `st.chat_message()`, `st.chat_input()`, `st.file_uploader()`, and standard `st.button()` for the contextual PDF tools.

---

# SECTION 3: CORE ARCHITECTURE & DATA FLOW

## 3.1 The Profile Gate (Zero-Password Multi-Tenancy)
Because this app will be hosted on a public URL (e.g., Render) and shared among 3 to 4 specific internal users, the Streamlit lifecycle must open with an **Identity Gate**:
* **On Load:** Check `if "current_user" not in st.session_state:`.
* **The Gate UI:** Render a clean, minimalist landing screen with 4 distinct selector buttons: `[ Continue as Omera ]`, `[ Continue as Boss ]`, `[ Continue as User_3 ]`, `[ Continue as User_4 ]`.
* **State Lock:** Clicking a profile sets `st.session_state.current_user = "selected_name"` and triggers `st.rerun()`.
* **Data Isolation Rule:** Every database operation (inserting PDF embeddings, fetching chat history) MUST include a metadata filter: `where metadata->>'owner' == st.session_state.current_user`. Users must strictly be blind to each other's uploaded files and chats.

## 3.2 The Tri-State Chat Engine (Crucial Logic)
When the user submits a query in the Right Viewport, the backend orchestrator must route the prompt through one of **Three distinct operational states**:

### State A: Pure LLM Mode (No PDF uploaded)
* **Condition:** `active_pdf == None`
* **Behavior:** Standard conversational AI.
* **System Prompt:** *"You are a helpful, precise executive research assistant."*

### State B: Hybrid Research Mode (PDF uploaded + `Stick on PDF` toggle is OFF)
* **Condition:** `active_pdf != None` AND `stick_toggle == False`
* **Behavior:** The system retrieves the top 4 relevant chunks from Supabase `pgvector` regarding the query. It passes both the chunks AND allows the LLM to use its pre-trained weights.
* **System Prompt:** *"You are an expert analyst. You have been provided extracted context from the user's document below. Use this document context as your primary foundation, BUT you are fully permitted to synthesize this with your broader general world knowledge to give the user a comprehensive, highly insightful answer. If the document contradicts real-world facts, gently point it out."*

### State C: Grounded RAG Mode (PDF uploaded + `Stick on PDF` toggle is ON)
* **Condition:** `active_pdf != None` AND `stick_toggle == True`
* **Behavior:** Strict Retrieval-Augmented Generation.
* **System Prompt:** *"You are a strict document parser. You have been given extracted chunks from a PDF below. Answer the user's prompt STRICTLY and EXCLUSIVELY using the facts contained within these chunks. Do NOT assume, extrapolate, or use outside training data. If the answer cannot be directly derived from the provided text, respond verbatim with: 'This specific information is not mentioned in the uploaded document.'"*

## 3.3 Document Ingestion Pipeline (Upload to Vector DB)
1. User uploads `file.pdf` via `st.file_uploader`.
2. Streamlit reads raw bytes -> passes to `pypdf` -> extracts a single long string of text.
3. `LangChain`'s `RecursiveCharacterTextSplitter` breaks text into `chunk_size=1000`, `chunk_overlap=150`.
4. Generate embeddings via Gemini `text-embedding-004` (768-dim).
5. Batch-insert into Supabase `documents` table with payload:
   `{ "content": chunk_text, "embedding": vector, "metadata": { "owner": current_user, "filename": file.name } }`
6. Set `st.session_state.active_pdf = file.name`.

## 3.4 The Left-to-Right "Bridge" Pipeline
1. Left Pane renders SERP results (Title, Snippet, URL) via DuckDuckGo JSON.
2. Each result card has a native Streamlit button: `[ ↗ Use as Context ]`.
3. **On Click Callback:**
   * Formats string: `"Source Web Snippet ([URL]): [Snippet Text]"`
   * Appends to `st.session_state.bridge_context_queue` (a list).
   * Reruns app.
4. Right Pane checks the queue list. If not empty, displays a visual green dismissible badge above the chat box: *"📎 1 Web Snippet attached to next message"*.
5. When user types their next chat message, the system prepends the queued web snippets invisibly to the user's prompt before sending to OpenAI.

---

# SECTION 4: CORE FEATURES & UI MECHANICS

## 4.1 The Dynamic Right-Pane Action Bar
When `st.session_state.active_pdf` is NOT None, render a clean horizontal toolbelt directly above the chat window:
1. **Toggle Switch:** `[ ] Stick on PDF (Strict RAG)` *(Defaults to False)*
2. **Action Button:** `[ 📑 Summarize PDF ]`
   * *Behavior:* On click, call `gpt-4o-mini` to generate a structured Executive Summary (Key Takeaways, Critical Dates, Core Financial/Legal Figures).
   * *UI Output:* Render this inside a native Streamlit expandable container: `with st.expander(f"📑 Executive Summary: {active_pdf_name}", expanded=True): st.markdown(summary)` placed above the chat window. Do NOT append this as a standard chat message.
3. **Action Button:** `[ 🌐 Translate to English ]`
   * *Behavior:* On click, pass extracted text chunks to `gpt-4o-mini` with the prompt: *"Detect the source language. Translate the core document accurately into clean, professional corporate English."*
   * *UI Output:* Render inside `with st.expander(f"🌐 English Translation: {active_pdf_name}", expanded=True):`.

## 4.2 Context Window Protection (Token Optimization)
To prevent OpenAI API token overflow during long research sessions:
* Do NOT pass the entire raw `chat_history` list to the API.
* *Rule:* Always slice the array to pass strictly the **System Prompt + the last 6 conversation turns** (`chat_history[-6:]`).

---

# SECTION 5: STRICT ENGINEERING GUARDRAILS FOR CLAUDE

## 5.1 No Hallucinated Imports
Stick strictly to standard locked libraries (`streamlit`, `openai`, `supabase`, `pypdf`, `langchain_text_splitters`, `duckduckgo_search`). Do NOT import unvetted 3rd-party UI components.

## 5.2 Fail-Safe Parsing & Graceful Degradation
Wrap all PDF extraction and Vector DB embedding calls in a `try...except Exception as e:` block. If a user uploads a scanned image-only PDF or a corrupted file, catch it and render `st.error("Unable to read text from this PDF. Please upload a searchable document.")` instead of crashing the app lifecycle.

## 5.3 The Iterative Delivery Rule
Do NOT generate a 700-line monolithic script in your very first response. Break your output into logical phases:
* **Phase 1:** Provide `requirements.txt` and the exact SQL table creation script for Supabase `pgvector`.
* **Phase 2:** Write the skeleton `app.py` (UI layout + DuckDuckGo search + Profile Gate).
* **Phase 3:** Wire up the RAG PDF pipeline and Chat logic.

## 5.4 Strict Session State Hygiene
Never mutate standard Python global variables. 100% of the UI state, active document flags, selected user profiles, and queued bridge snippets must reside safely inside `st.session_state`.

---

# SECTION 6: DEVELOPMENT PHILOSOPHY (THE SCALABLE MVP)

We are building a **Production-Grade MVP**, not a disposable toy. The developer (Claude) must strictly follow this engineering philosophy:

## 6.1 Architect for Scalability, Code for Velocity
* Write core document ingestion functions to accept **Collections/Lists**, even if the current UI only uploads one file at a time (e.g., implement `def process_documents(files: List[UploadedFile])` instead of a single-file function).
* Keep database payloads and vector metadata standardized so that upgrading to "Multi-PDF Folder Chat" later requires **zero refactoring** of the backend RAG logic.

## 6.2 100% Feature Integrity
* Do NOT write "mocked" responses, hardcoded text placeholders, or half-baked `pass` statements for core features (`Stick on PDF`, `Summarize`, `Translate`, `SERP Bridge`). Every single feature requested must be fully implemented and working end-to-end.

## 6.3 Strict Anti-Bloat Rule (What to strictly ignore)
* **NO** Dockerfiles, Kubernetes YAMLs, or CI/CD pipelines.
* **NO** complex user sign-up/password hashing flows (strictly use the Session State Profile Gate).
* **NO** time wasted writing custom CSS overrides for Streamlit widgets (rely 100% on native Streamlit styling).
* *Rule of Thumb for Claude: If a piece of code makes the Document AI smarter, faster, or more stable, write it. If it exists purely for corporate compliance or visual decoration, skip it.*