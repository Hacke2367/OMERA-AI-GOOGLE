import os
from typing import List, Optional

from dotenv import load_dotenv
from openai import OpenAI
from supabase import Client, create_client

load_dotenv()

_mistral = OpenAI(
    api_key=os.environ["MISTRAL_API"],
    base_url="https://api.mistral.ai/v1",
)
_supabase: Optional[Client] = None

_EMBED_MODEL = "mistral-embed"
_EMBED_BATCH = 64


def _get_supabase() -> Client:
    global _supabase
    if _supabase is None:
        _supabase = create_client(
            os.environ["SUPABASE_URL"],
            os.environ["SUPABASE_KEY"],
        )
    return _supabase


def _embed(text: str) -> List[float]:
    """Generate an embedding vector for a single string.

    Args:
        text: Input string to embed.

    Returns:
        1024-dimensional float vector from Mistral mistral-embed.
    """
    response = _mistral.embeddings.create(model=_EMBED_MODEL, input=text)
    return response.data[0].embedding


def _embed_batch(texts: List[str]) -> List[List[float]]:
    """Embed many strings in batches to respect free-tier rate limits.

    Args:
        texts: List of strings to embed.

    Returns:
        List of 1024-dimensional vectors, aligned to the input order.
    """
    vectors: List[List[float]] = []
    for start in range(0, len(texts), _EMBED_BATCH):
        batch = texts[start : start + _EMBED_BATCH]
        response = _mistral.embeddings.create(model=_EMBED_MODEL, input=batch)
        vectors.extend(item.embedding for item in response.data)
    return vectors


def insert_document_chunks(chunks: List[str], filename: str, owner: str) -> None:
    """Embed and batch-insert document chunks into Supabase pgvector.

    Args:
        chunks: List of text chunk strings.
        filename: PDF filename tagged in metadata for scoped retrieval.
        owner: User profile name for multi-tenant data isolation.
    """
    supabase = _get_supabase()
    embeddings = _embed_batch(chunks)
    rows = [
        {
            "content": chunk,
            "embedding": embedding,
            "metadata": {"owner": owner, "filename": filename},
        }
        for chunk, embedding in zip(chunks, embeddings)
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
