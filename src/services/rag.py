import re
import unicodedata
from collections import Counter
from typing import List

import fitz  # PyMuPDF
import pymupdf4llm
from langchain_text_splitters import RecursiveCharacterTextSplitter

_MIN_TEXT_CHARS = 20  # fewer alphanumeric chars than this => scanned/unreadable
_PAGE_NUM_RE = re.compile(r"^(page\s+)?\d+(\s*/\s*\d+)?$", re.IGNORECASE)


def _normalize(text: str) -> str:
    """Clean extracted markdown: NFKC, de-hyphenate line breaks, collapse whitespace.

    Args:
        text: Raw extracted text/markdown.

    Returns:
        Normalized text ready for chunking.
    """
    text = re.sub(r"\*\*==>.*?<==\*\*", "", text)  # drop pymupdf4llm image placeholders
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"-\n(?=\w)", "", text)   # join words split across a line break
    text = re.sub(r"[ \t]+", " ", text)     # collapse runs of spaces/tabs
    text = re.sub(r"\n{3,}", "\n\n", text)  # cap blank-line runs
    return text.strip()


def _strip_boilerplate(pages: List[str]) -> str:
    """Drop headers/footers that repeat at page edges across most pages.

    Args:
        pages: Per-page extracted text.

    Returns:
        Joined text with repeated top/bottom lines and bare page numbers removed.
    """
    edges: Counter = Counter()
    per_page = []
    for page in pages:
        lines = [ln.strip() for ln in page.splitlines() if ln.strip()]
        per_page.append(lines)
        if lines:
            edges[lines[0]] += 1
            edges[lines[-1]] += 1
    threshold = max(2, int(0.6 * len(pages)))
    boiler = {line for line, count in edges.items() if count >= threshold}

    cleaned = []
    for lines in per_page:
        while lines and (lines[0] in boiler or _PAGE_NUM_RE.match(lines[0])):
            lines = lines[1:]
        while lines and (lines[-1] in boiler or _PAGE_NUM_RE.match(lines[-1])):
            lines = lines[:-1]
        cleaned.append("\n".join(lines))
    return "\n\n".join(cleaned)


def _is_unusable(text: str) -> bool:
    """True if text is too sparse or too garbled to embed (scanned / bad encoding).

    Args:
        text: Normalized extracted text.

    Returns:
        True when the text should be rejected as scanned/image-only or cid-garbage.
    """
    alnum = sum(char.isalnum() for char in text)
    if alnum < _MIN_TEXT_CHARS:
        return True
    cid_chars = sum(len(match) for match in re.findall(r"\(?cid:\d+\)?", text))
    garbage = text.count("�") + cid_chars
    nonspace = sum(not char.isspace() for char in text) or 1
    return garbage / nonspace > 0.3


def extract_and_chunk_pdf(uploaded_file) -> List[str]:
    """Extract layout-aware markdown from a PDF upload and split into chunks.

    Opens the PDF with PyMuPDF, extracts multi-column-aware markdown (native
    ruled tables become markdown grids) via pymupdf4llm, strips repeated
    headers/footers, normalizes the text, and splits it into overlapping chunks.

    Args:
        uploaded_file: Streamlit UploadedFile object (bytes-like).

    Returns:
        List of text chunk strings ready for embedding.

    Raises:
        ValueError: If the PDF is corrupt, password-locked, or has no usable
            selectable text (scanned/image-only or broken font encoding).
    """
    raw_bytes = uploaded_file.read()

    try:
        doc = fitz.open(stream=raw_bytes, filetype="pdf")
    except Exception:
        raise ValueError(
            "This file could not be opened as a PDF — it may be corrupt or not a real PDF."
        )

    if doc.is_encrypted and not doc.authenticate(""):
        doc.close()
        raise ValueError("This PDF is password-protected. Please upload an unlocked copy.")

    page_count = doc.page_count
    pages = [page["text"] for page in pymupdf4llm.to_markdown(doc, page_chunks=True)]
    doc.close()

    text = _strip_boilerplate(pages) if len(pages) >= 3 else "\n\n".join(pages)
    text = _normalize(text)

    if _is_unusable(text):
        raise ValueError(
            f"This PDF has no usable selectable text — it looks scanned, image-only, "
            f"or uses a non-standard font encoding ({page_count} page(s)). "
            f"Upload a text-based PDF (one where you can select and copy the text)."
        )

    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
    return splitter.split_text(text)


def embed_and_store_chunks(chunks: List[str], filename: str, owner: str) -> None:
    """Embed text chunks and persist them to Supabase.

    Args:
        chunks: List of text chunk strings from extract_and_chunk_pdf.
        filename: Original PDF filename used as metadata filter key.
        owner: Current user profile name for strict data isolation.
    """
    from src.services.db import insert_document_chunks

    insert_document_chunks(chunks, filename, owner)
