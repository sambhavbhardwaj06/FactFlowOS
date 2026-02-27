"""
state.py — Shared TypedDict for the Multi-Agent Research Graph.

All nodes read from and write to ResearchState.  LangGraph merges each
node's returned dict into the running state automatically.
"""
from __future__ import annotations

from typing import TypedDict


class ResearchState(TypedDict):
    """Single source of truth flowing through the LangGraph pipeline.

    Fields
    ------
    topic           : The original research topic supplied by the user.
    queries         : Search queries issued to Tavily.  The Researcher
                      populates this on the first pass; the Grader may
                      add refined queries when it triggers a retry.
    source_documents: Raw Tavily results – a list of dicts each with
                      keys 'title', 'url', and 'content'.
    draft           : Structured Markdown report produced by the Writer.
    critique        : Grader's textual verdict explaining any issues.
    approved        : True once the Grader is satisfied with the draft.
    iteration       : Loop counter used to cap Researcher→Writer→Grader
                      retries and prevent infinite cycles.
    """

    topic: str
    queries: list[str]
    source_documents: list[dict]
    draft: str
    critique: str
    approved: bool
    iteration: int
