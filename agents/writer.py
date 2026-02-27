"""
agents/writer.py — Agent 2: The Writer

Synthesizes the raw source documents collected by the Researcher into a
well-structured Markdown research report with inline citations.

The Writer is intentionally deterministic (temperature=0) so that its
output can be reliably graded by Agent 3.
"""
from __future__ import annotations

import os

from state import ResearchState
from utils.llm import get_llm


# ── Prompt template ────────────────────────────────────────────────────────
_SYSTEM_PROMPT = """\
You are an expert research writer.  Your task is to synthesise the provided
source documents into a clear, well-structured Markdown research report.

Guidelines:
- Begin with a one-paragraph executive summary.
- Use second-level Markdown headings (##) for each major section.
- Every factual claim MUST include an inline citation in the form [Source N]
  where N is the 1-based index of the corresponding source document.
- End with a ## References section listing each source as:
  [Source N]: <title> — <url>
- Do NOT invent facts that are not present in the source documents.
- Do NOT include a top-level heading (the caller will add the title).
"""

_USER_TEMPLATE = """\
Research Topic: {topic}

--- SOURCE DOCUMENTS ---
{sources}
--- END OF SOURCES ---

Write the Markdown report now.
"""


def _format_sources(docs: list[dict]) -> str:
    """Format source documents for the prompt."""
    lines: list[str] = []
    for i, doc in enumerate(docs, start=1):
        lines.append(
            f"[Source {i}]\n"
            f"Title   : {doc.get('title', 'N/A')}\n"
            f"URL     : {doc.get('url', 'N/A')}\n"
            f"Content :\n{doc.get('content', '').strip()}\n"
        )
    return "\n".join(lines)


# ── Node function ──────────────────────────────────────────────────────────
def writer_node(state: ResearchState) -> dict:
    """Produce a structured Markdown draft from the source documents.

    Returns a partial state update:
        {"draft": "<markdown string>"}
    """
    topic = state.get("topic", "Research Report")
    docs: list[dict] = state.get("source_documents", [])
    critique: str = state.get("critique", "")

    print(f"\n{'='*60}")
    print(f"✍️   WRITER — synthesising {len(docs)} source document(s)")
    if critique:
        print(f"    (incorporating critique from previous iteration)")
    print("=" * 60)

    if not docs:
        print("    ⚠️  No source documents available — returning empty draft.")
        return {"draft": ""}

    llm = get_llm(temperature=0)

    # On retry passes include the Grader's critique so the Writer can address it
    critique_section = ""
    if critique:
        critique_section = (
            f"\n\nPrevious critique (address these issues):\n{critique}\n"
        )

    user_msg = _USER_TEMPLATE.format(
        topic=topic,
        sources=_format_sources(docs),
    ) + critique_section

    from langchain_core.messages import HumanMessage, SystemMessage

    response = llm.invoke(
        [SystemMessage(content=_SYSTEM_PROMPT), HumanMessage(content=user_msg)]
    )

    draft: str = response.content.strip()
    # Prepend the report title
    full_draft = f"# {topic}\n\n{draft}"

    print(f"    ✅  Draft written ({len(full_draft)} characters)\n")
    return {"draft": full_draft}
