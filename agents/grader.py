"""
agents/grader.py — Agent 3: The Hallucination Grader

Acts as a critic that compares the Writer's draft against the Researcher's
raw source documents.  It determines whether:

  1. Every factual claim in the draft is supported by a source document.
  2. All sources are properly cited with [Source N] notation.
  3. No extra information was hallucinated.

If the draft is satisfactory → sets approved=True.
If the draft has problems    → sets approved=False, provides a critique,
                               and suggests refined search queries so the
                               Researcher can fill the gaps.
"""
from __future__ import annotations

import json
import re

from state import ResearchState
from utils.llm import get_llm


# ── Prompt ─────────────────────────────────────────────────────────────────
_SYSTEM_PROMPT = """\
You are a rigorous fact-checker and hallucination grader for AI-generated
research reports.

Your job:
1. Read the DRAFT report.
2. Read the SOURCE DOCUMENTS that were used to write it.
3. Verify that every factual claim in the draft has a supporting source.
4. Check that inline citations ([Source N]) are accurate.
5. Identify any hallucinated or unsupported content.

Respond ONLY with valid JSON matching this exact schema (no markdown fences):
{
  "approved": <true|false>,
  "critique": "<concise explanation of issues found, or 'Report is accurate and well-cited.' if approved>",
  "refined_queries": ["<query 1>", "<query 2>"]
}

Rules:
- If approved=true,  refined_queries should be [].
- If approved=false, provide 1–3 refined search queries that would help the
  Researcher gather the missing or corrected information.
- Be strict. Even a single unsupported claim means approved=false.
"""

_USER_TEMPLATE = """\
--- SOURCE DOCUMENTS ---
{sources}
--- END OF SOURCES ---

--- DRAFT REPORT ---
{draft}
--- END OF DRAFT ---

Grade this report now.
"""


def _format_sources(docs: list[dict]) -> str:
    lines: list[str] = []
    for i, doc in enumerate(docs, start=1):
        lines.append(
            f"[Source {i}]\n"
            f"Title: {doc.get('title', 'N/A')}\n"
            f"URL  : {doc.get('url', 'N/A')}\n"
            f"Content:\n{doc.get('content', '').strip()}\n"
        )
    return "\n".join(lines)


def _parse_grader_response(raw: str) -> dict:
    """Robustly extract JSON from the LLM response."""
    # Strip markdown code fences if present
    clean = re.sub(r"```(?:json)?", "", raw).strip().rstrip("`").strip()
    try:
        return json.loads(clean)
    except json.JSONDecodeError:
        # Fallback: search for first {...} block
        match = re.search(r"\{.*\}", clean, re.DOTALL)
        if match:
            return json.loads(match.group())
        raise ValueError(f"Cannot parse Grader JSON from: {raw!r}")


# ── Node function ──────────────────────────────────────────────────────────
def grader_node(state: ResearchState) -> dict:
    """Grade the Writer's draft for hallucinations and citation accuracy.

    Returns a partial state update:
        {
            "approved"        : bool,
            "critique"        : str,
            "queries"         : list[str],   # refined queries if not approved
            "iteration"       : int,         # incremented
        }
    """
    draft: str = state.get("draft", "")
    docs: list[dict] = state.get("source_documents", [])
    iteration: int = state.get("iteration", 0)
    max_iter: int = int(__import__("os").environ.get("MAX_ITER", 3))

    print(f"\n{'='*60}")
    print(f"🧑‍⚖️  GRADER — evaluating draft (iteration {iteration + 1}/{max_iter})")
    print("=" * 60)

    # Hard-stop: if we've hit the retry cap, force-approve
    if iteration >= max_iter:
        print(
            f"    ⚠️  Max iterations ({max_iter}) reached — force-approving draft.\n"
        )
        return {
            "approved": True,
            "critique": f"Max iterations ({max_iter}) reached; draft accepted as-is.",
            "queries": [],
            "iteration": iteration + 1,
        }

    if not draft:
        print("    ❌  Draft is empty — requesting a new research pass.\n")
        return {
            "approved": False,
            "critique": "The draft is empty. Please research and write the report.",
            "queries": [state.get("topic", "")],
            "iteration": iteration + 1,
        }

    llm = get_llm(temperature=0)

    from langchain_core.messages import HumanMessage, SystemMessage

    user_msg = _USER_TEMPLATE.format(
        sources=_format_sources(docs),
        draft=draft,
    )

    response = llm.invoke(
        [SystemMessage(content=_SYSTEM_PROMPT), HumanMessage(content=user_msg)]
    )

    try:
        verdict = _parse_grader_response(response.content)
    except (ValueError, json.JSONDecodeError) as exc:
        print(f"    ⚠️  Failed to parse grader response: {exc}")
        # Treat parse failure as disapproval to trigger a retry
        verdict = {
            "approved": False,
            "critique": "Grader failed to parse LLM response. Retrying.",
            "refined_queries": [state.get("topic", "")],
        }

    approved: bool = bool(verdict.get("approved", False))
    critique: str = verdict.get("critique", "")
    refined: list[str] = verdict.get("refined_queries", [])

    if approved:
        print("    ✅  Draft APPROVED by Grader.")
        print(f"    📝  Verdict: {critique}\n")
    else:
        print("    ❌  Draft REJECTED by Grader.")
        print(f"    📝  Critique: {critique}")
        if refined:
            print(f"    🔄  Refined queries: {refined}\n")

    return {
        "approved": approved,
        "critique": critique,
        "queries": refined if not approved else [],
        "iteration": iteration + 1,
    }
