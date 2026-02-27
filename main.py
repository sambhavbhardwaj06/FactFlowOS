"""
main.py — CLI Entry Point for the Multi-Agent Research System

Usage
─────
    python main.py
    python main.py "quantum computing breakthroughs 2024"

Flow
────
1. Load environment variables from .env
2. Accept research topic (CLI arg or interactive prompt)
3. Run the compiled LangGraph graph, streaming node events
4. When the HITL breakpoint fires, show the draft and ask for approval
5. On 'OK' → resume graph → save final report to reports/<topic>.md
6. On anything else → abort gracefully
"""
from __future__ import annotations

import os
import sys
import re
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

# Load .env before any other imports that need env vars
load_dotenv()

from graph import build_graph  # noqa: E402  (must be after load_dotenv)
from state import ResearchState  # noqa: E402


# ── Constants ────────────────────────────────────────────────────────────────
REPORTS_DIR = Path(__file__).parent / "reports"
BANNER = """
╔══════════════════════════════════════════════════════════╗
║         FactFlow OS — Multi-Agent Research System        ║
║   Researcher → Writer → Grader  |  Human-in-the-Loop    ║
╚══════════════════════════════════════════════════════════╝
"""


# ── Helpers ──────────────────────────────────────────────────────────────────
def _safe_filename(topic: str) -> str:
    """Convert a topic string to a safe filename."""
    slug = re.sub(r"[^\w\s-]", "", topic).strip().lower()
    slug = re.sub(r"[\s_-]+", "_", slug)
    return slug[:80] or "report"


def _save_report(topic: str, draft: str) -> Path:
    """Write the final report to reports/<slug>_<timestamp>.md."""
    REPORTS_DIR.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{_safe_filename(topic)}_{timestamp}.md"
    path = REPORTS_DIR / filename
    path.write_text(draft, encoding="utf-8")
    return path


def _print_separator(label: str = "", char: str = "─", width: int = 62) -> None:
    if label:
        pad = (width - len(label) - 2) // 2
        print(f"\n{'─' * pad} {label} {'─' * pad}")
    else:
        print(char * width)


# ── Main ──────────────────────────────────────────────────────────────────────
def main() -> None:
    print(BANNER)

    # ── Get research topic ──────────────────────────────────────────────────
    if len(sys.argv) > 1:
        topic = " ".join(sys.argv[1:]).strip()
        print(f"📌  Research topic (from args): {topic}")
    else:
        topic = input("📌  Enter research topic: ").strip()

    if not topic:
        print("❌  No topic provided. Exiting.")
        sys.exit(1)

    # ── Build graph ─────────────────────────────────────────────────────────
    graph = build_graph()

    # Thread config: a unique thread_id lets MemorySaver replay state for HITL
    thread_id = f"research_{_safe_filename(topic)}_{int(datetime.now().timestamp())}"
    config = {"configurable": {"thread_id": thread_id}}

    # ── Initial state ────────────────────────────────────────────────────────
    initial_state: ResearchState = {
        "topic": topic,
        "queries": [topic],
        "source_documents": [],
        "draft": "",
        "critique": "",
        "approved": False,
        "iteration": 0,
    }

    # ── Phase 1: Run until the HITL breakpoint ───────────────────────────────
    print(f"\n🚀  Starting pipeline for: \"{topic}\"\n")
    _print_separator()

    try:
        for event in graph.stream(initial_state, config, stream_mode="updates"):
            # Each event maps node_name → partial state update
            for node_name, update in event.items():
                if node_name == "__end__":
                    continue
                # Light status line (detailed output already printed by nodes)
                keys = list(update.keys()) if isinstance(update, dict) else []
                if keys:
                    print(f"    ↳  [{node_name}] updated: {', '.join(keys)}")
    except Exception as exc:
        print(f"\n❌  Pipeline error: {exc}")
        raise

    # ── Phase 2: HITL — show draft and ask for approval ──────────────────────
    current_state = graph.get_state(config)
    final_values: ResearchState = current_state.values  # type: ignore[assignment]

    draft: str = final_values.get("draft", "")
    critique: str = final_values.get("critique", "")
    iteration: int = final_values.get("iteration", 0)

    _print_separator("HUMAN REVIEW")
    print(f"\n📋  Iterations completed : {iteration}")
    print(f"✅  Grader verdict       : {'APPROVED' if final_values.get('approved') else 'FORCE-APPROVED (max iter)'}")
    if critique:
        print(f"📝  Final critique       : {critique}")

    _print_separator("DRAFT PREVIEW")
    # Show first 50 lines of the draft for review
    draft_lines = draft.splitlines()
    preview_lines = draft_lines[:50]
    print("\n" + "\n".join(preview_lines))
    if len(draft_lines) > 50:
        print(f"\n... [{len(draft_lines) - 50} more lines — full report will be saved to file]")

    _print_separator()
    print('\n⚠️   HUMAN-IN-THE-LOOP CHECKPOINT')
    print('    Type  OK  to approve and save the final report.')
    print('    Type anything else to abort.\n')

    human_input = input("    Your decision: ").strip()

    if human_input.upper() != "OK":
        print("\n🛑  Run aborted by user. No report saved.")
        sys.exit(0)

    # ── Phase 3: Resume graph past the breakpoint ─────────────────────────────
    print("\n▶️   Resuming graph…")
    for event in graph.stream(None, config, stream_mode="updates"):
        for node_name, _ in event.items():
            if node_name != "__end__":
                print(f"    ↳  [{node_name}] finalising…")

    # ── Phase 4: Save report ──────────────────────────────────────────────────
    report_path = _save_report(topic, draft)

    _print_separator("COMPLETE")
    print(f"\n🎉  Research complete!")
    print(f"📄  Report saved to: {report_path}\n")


if __name__ == "__main__":
    main()
