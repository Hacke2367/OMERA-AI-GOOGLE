# Comprehensive PDF Parsing Strategy for RAG Pipeline (Omera AI)

## The Objective
To build a highly robust, production-level PDF text extraction pipeline that can handle real-world, messy documents without crashing or feeding garbage data to the LLM.

## The 6 Core Problems & Solutions

### 1. Scanned PDFs (Image-Only Documents)
*   **Problem:** Document has no text layer; standard parsers return empty strings.
*   **Detection:** Extracted text length per page is unusually low (e.g., < 20 characters).
*   **Solution:** Fallback to OCR. Convert PDF page to image (`pdf2image`) and extract text using `pytesseract` or `EasyOCR`.

### 2. Complex Layouts (Multi-Column & Sidebars)
*   **Problem:** Basic line-by-line reading mixes text from adjacent columns, destroying sentence context.
*   **Detection:** Handled structurally by using advanced parsing libraries.
*   **Solution:** Read text in "Blocks" (Bounding Boxes) using `PyMuPDF` (`fitz`) or `Unstructured.io` to maintain reading order (left-to-right, top-to-bottom per column).

### 3. Tables & Data Formatting
*   **Problem:** Tabular data loses its grid structure and becomes a single continuous string, confusing the LLM.
*   **Detection:** Identify grid lines or table-like bounding boxes during layout analysis.
*   **Solution:** Route detected table blocks through table-specific parsers like `Camelot` or `pdfplumber` to convert them into Markdown format (`| Col1 | Col2 |`) before appending to the text chunk.

### 4. Weird Fonts & Encoding Issues (Jibberish Text)
*   **Problem:** Text is extracted but appears as garbage characters (e.g., `cid:14#$@!`) due to custom font encodings.
*   **Detection:** Run a Regex check on the extracted text. If the ratio of non-alphanumeric/garbage characters exceeds 15-20%, flag the page.
*   **Solution:** Discard the garbage text and treat the page as a scanned document. Route it through the OCR fallback (`pytesseract`).

### 5. Headers, Footers, & Watermarks
*   **Problem:** Repetitive text on every page pollutes the vector database and degrades search quality.
*   **Detection:** Analyze Y-axis coordinates of text blocks.
*   **Solution:** Define a crop box. Ignore any text blocks falling within the top 10% or bottom 10% of the page's height.

### 6. Password Protected / Encrypted PDFs
*   **Problem:** Code crashes attempting to read a locked file.
*   **Detection:** Pre-flight security check using `is_encrypted` flags in libraries like `PyMuPDF` or `PyPDF2`.
*   **Solution:** Halt processing immediately. Return a specific error to the UI prompting the user to enter the password or upload an unlocked file.

---

## Proposed Implementation: The Smart Decision-Tree Workflow
To ensure speed and efficiency, we will not run OCR on every page. We will use a fallback pipeline:

1.  **Security Check:** `if pdf.is_encrypted`: Ask for password -> Else: Continue.
2.  **Basic Extraction:** Attempt to extract layout-aware text using `PyMuPDF`.
3.  **Quality Assessment:** 
    *   If `len(text) < threshold` (Scanned) OR `garbage_ratio(text) > 20%` (Jibberish):
    *   **Trigger OCR Fallback** for this specific page.
4.  **Table Handling:** While parsing blocks, if a table is detected, convert it to Markdown.
5.  **Clean up:** Strip headers/footers based on Y-axis logic.
6.  **Return:** Clean, structured string ready for embedding chunking.