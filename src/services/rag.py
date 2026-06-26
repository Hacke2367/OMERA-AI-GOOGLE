import io
from typing import List

import pypdf
from langchain_text_splitters import RecursiveCharacterTextSplitter


def extract_and_chunk_pdf(uploaded_file) -> List[str]:
    """Extract text from a PDF upload and split into overlapping chunks.

    Args:
        uploaded_file: Streamlit UploadedFile object (bytes-like).

    Returns:
        List of text chunk strings ready for embedding.

    Raises:
        ValueError: If the PDF contains no extractable text (scanned/image-only).
    """
    raw_bytes = uploaded_file.read()
    reader = pypdf.PdfReader(io.BytesIO(raw_bytes))

    full_text = "".join(page.extract_text() or "" for page in reader.pages)

    if not full_text.strip():
        raise ValueError("No readable text found in PDF.")

    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
    return splitter.split_text(full_text)


def embed_and_store_chunks(chunks: List[str], filename: str, owner: str) -> None:
    """Embed text chunks and persist them to Supabase.

    Args:
        chunks: List of text chunk strings from extract_and_chunk_pdf.
        filename: Original PDF filename used as metadata filter key.
        owner: Current user profile name for strict data isolation.
    """
    from src.services.db import insert_document_chunks

    insert_document_chunks(chunks, filename, owner)
