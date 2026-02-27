"""
agents/researcher.py — Agent 1: The Researcher

Queries the Tavily Search API for each topic/query in the graph state
and accumulates raw source documents for downstream agents.

This node is entered on both the initial pass and any retry triggered
by the Grader's 'Refine' edge.  When retrying, the Grader will have
already written new refined_queries into state["queries"].
"""
from __future__ import annotations

import os
from typing import TYPE_CHECKING

from tavily import TavilyClient

from state import ResearchState

if TYPE_CHECKING:
    pass


# ── Tavily client (lazy-initialised so tests can mock os.environ) ──────────
_tavily: TavilyClient | None = None

def _get_tavily() -> TavilyClient:
    global _tavily
    if _tavily is None:
        api_key = os.environ.get("TAVILY_API_KEY", "")
        if not api_key:
            raise EnvironmentError("TAVILY_API_KEY is not set. Add it to your .env file.")
        _tavily = TavilyClient(api_key=api_key)
    return _tavily


# ── Node function ──────────────────────────────────────────────────────────
def researcher_node(state: ResearchState) -> dict:
    """Fetch source documents from Tavily and update the iteration count."""
    topic = state.get("topic", "")
    queries: list[str] = state.get("queries") or [topic]
    
    # NEW: Track iterations to prevent infinite loops on your resume project
    current_iteration = state.get("iteration", 0)

    print(f"\n{'='*60}")
    print(f"🔍   RESEARCHER (Pass {current_iteration + 1}) — running {len(queries)} queries")
    for q in queries:
        print(f"    • {q}")
    print("=" * 60)

    client = _get_tavily()
    collected: list[dict] = []

    for query in queries:
        try:
            response = client.search(
                query=query,
                search_depth="advanced",
                max_results=5,
                include_answer=False,
            )
            results = response.get("results", [])
            for r in results:
                collected.append({
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "content": r.get("content", ""),
                })
            print(f"    ✅  '{query}' → {len(results)} result(s)")
        except Exception as exc:
            print(f"    ⚠️  '{query}' failed: {exc}")

    print(f"\n    Total source documents collected: {len(collected)}\n")
    
    # Return both the documents AND the incremented iteration
    return {
        "source_documents": collected,
        "iteration": current_iteration + 1 
    }
