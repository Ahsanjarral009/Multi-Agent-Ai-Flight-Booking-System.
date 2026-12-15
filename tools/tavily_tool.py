import os
from typing import Optional
from langchain_core.tools import tool
from tavily import TavilyClient
from dotenv import load_dotenv

load_dotenv()
client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))


@tool
def search_hotels(destination: str, budget_hint: Optional[str] = None) -> str:
    """Search the web for real, currently-listed hotels in a destination city.

    Args:
        destination: City or area to search hotels in.
        budget_hint: Optional budget descriptor, e.g. "budget", "mid-range", "luxury".
    """
    query = f"best {budget_hint or ''} hotels in {destination}".strip()

    try:
        response = client.search(query=query, max_results=5)
    except Exception as e:
        return f"Hotel search failed: {e}"

    results = []
    for i, r in enumerate(response.get("results", []), 1):
        title = r.get("title", "N/A")
        url = r.get("url", "N/A")
        snippet = r.get("content", "").strip()
        if len(snippet) > 300:
            snippet = snippet[:300].rsplit(".", 1)[0] + "..."
        results.append(f"{i}. **{title}**\nURL: {url}\nSnippet: {snippet}\n")

    return "\n\n".join(results) if results else "No hotel results found."
