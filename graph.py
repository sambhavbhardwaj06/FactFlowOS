"""
graph.py — LangGraph Multi-Agent Research Pipeline

Graph topology
──────────────
    [START]
       │
       ▼
  [researcher] ◀─────────────────────────┐
       │                                 │
       ▼                                 │  (retry loop, max MAX_ITER×)
   [writer]                              │
       │                                 │
       ▼                                 │
   [grader] ── should_continue() ─── "researcher"
       │
       │ (approved=True)
       ▼
 [human_review]  ← HITL interrupt_before breakpoint
       │
       │ (human types OK → graph.invoke(None, config))
       ▼
    [END]

Human-in-the-loop
─────────────────
LangGraph 1.0.x requires interrupt_before to reference a real node name.
We introduce a lightweight pass-through node called 'human_review' that
simply returns {} (no state mutation).  The graph is compiled with
interrupt_before=["human_review"], so execution pauses BEFORE that node
runs.  The CLI in main.py reads the current state, shows the draft, then
resumes with graph.invoke(None, config) after the user approves.
"""
from __future__ import annotations

import os

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from agents.grader import grader_node
from agents.researcher import researcher_node
from agents.writer import writer_node
from state import ResearchState


# ── Conditional edge ─────────────────────────────────────────────────────────
def should_continue(state: ResearchState) -> str:
    """Routing function called after the Grader node.

    Returns
    -------
    "human_review" → draft approved; forward to the HITL checkpoint node.
    "researcher"   → draft rejected; loop back for more research.
    """
    approved: bool = state.get("approved", False)
    iteration: int = state.get("iteration", 0)
    max_iter: int = int(os.environ.get("MAX_ITER", 3))

    if approved or iteration >= max_iter:
        return "human_review"
    return "researcher"


# ── HITL pass-through node ────────────────────────────────────────────────────
def human_review_node(state: ResearchState) -> dict:
    """No-op node that acts as the interrupt target.

    LangGraph pauses BEFORE this node executes when interrupt_before is set.
    When the user resumes (graph.invoke(None, config)) this function runs
    and simply passes state through unchanged.
    """
    print("\n    ▶️  Human approved — finalising report…\n")
    return {}


# ── Graph builder ─────────────────────────────────────────────────────────────
def build_graph():
    """Construct and compile the multi-agent research graph.

    Returns the compiled graph with:
    - MemorySaver checkpointer (enables HITL interrupt & state replay)
    - interrupt_before=["human_review"] — pauses for human approval
    """
    builder = StateGraph(ResearchState)

    # ── Register nodes ───────────────────────────────────────────────────────
    builder.add_node("researcher", researcher_node)
    builder.add_node("writer", writer_node)
    builder.add_node("grader", grader_node)
    builder.add_node("human_review", human_review_node)

    # ── Edges ────────────────────────────────────────────────────────────────
    builder.add_edge(START, "researcher")
    builder.add_edge("researcher", "writer")
    builder.add_edge("writer", "grader")

    # Conditional edge: approved → human_review | rejected → researcher
    builder.add_conditional_edges(
        "grader",
        should_continue,
        {"human_review": "human_review", "researcher": "researcher"},
    )

    # After human approves, graph ends
    builder.add_edge("human_review", END)

    # ── Compile with HITL interrupt ──────────────────────────────────────────
    checkpointer = MemorySaver()
    graph = builder.compile(
        checkpointer=checkpointer,
        interrupt_before=["human_review"],   # pause here; CLI resumes with invoke(None)
    )
    return graph
