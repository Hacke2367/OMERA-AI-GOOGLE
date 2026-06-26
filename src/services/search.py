from duckduckgo_search import DDGS


def search_web(query: str, max_results: int = 10) -> list[dict]:
    """Search the web via DuckDuckGo and return standardized results.

    Args:
        query: The search query string.
        max_results: Maximum number of results to return.

    Returns:
        List of dicts with keys: 'title', 'href', 'body'.
        Returns empty list on any network or parse error.
    """
    try:
        with DDGS() as ddgs:
            return list(ddgs.text(query, max_results=max_results))
    except Exception:
        return []
