import os
from typing import List, Optional

from dotenv import load_dotenv
from google import genai
from supabase import Client, create_client

load_dotenv()

_genai = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
_supabase: Optional[Client] = None


def _get_supabase() -> Client:
    global _supabase
    if _supabase is None:
        _supabase = create_client(
            os.environ["SUPABASE_URL"],
            os.environ["SUPABASE_KEY"],
        )
    return _supabase


def _embed(text: str) -> List[float]:
    """Generate an embedding vector for the given text.

    Args:
        text: Input string to embed.

    Returns:
        768-dimensional float vector from Gemini text-embedding-004.
    """
    result = _genai.models.embed_content(
        model="models/text-embedding-004",
        contents=text,
    )
    return result.embeddings[0].values


def insert_document_chunks(chunks: List[str], filename: str, owner: str) -> None:
    """Embed and batch-insert document chunks into Supabase pgvector.

    Args:
        chunks: List of text chunk strings.
        filename: PDF filename tagged in metadata for scoped retrieval.
        owner: User profile name for multi-tenant data isolation.
    """
    supabase = _get_supabase()
    rows = [
        {
            "content": chunk,
            "embedding": _embed(chunk),
            "metadata": {"owner": owner, "filename": filename},
        }
        for chunk in chunks
    ]
    supabase.table("documents").insert(rows).execute()


def document_exists(owner: str, filename: str) -> bool:
    """Check whether any chunk for this owner + filename is already stored.

    Args:
        owner: Active user profile — scopes the check for data isolation.
        filename: PDF filename to look up.

    Returns:
        True if at least one matching row exists in the documents table.
    """
    supabase = _get_supabase()
    response = (
        supabase.table("documents")
        .select("id")
        .contains("metadata", {"owner": owner, "filename": filename})
        .limit(1)
        .execute()
    )
    return bool(response.data)


def similarity_search(
    query: str, owner: str, filename: str, k: int = 4
) -> List[str]:
    """Retrieve top-k semantically similar chunks scoped to owner + filename.

    Args:
        query: User query to embed and search against.
        owner: Active user profile — enforces strict data isolation.
        filename: Active PDF filename — restricts search to that document.
        k: Number of top results to return.

    Returns:
        List of content strings from the matching document chunks.
    """
    supabase = _get_supabase()
    vector = _embed(query)
    response = supabase.rpc(
        "match_documents",
        {
            "query_embedding": vector,
            "match_count": k,
            "filter": {"owner": owner, "filename": filename},
        },
    ).execute()
    return [row["content"] for row in (response.data or [])]
