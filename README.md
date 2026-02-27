# FactFlow OS — Multi-Agent Research System

A Python pipeline that chains three AI agents in a **LangGraph** state graph
to research a topic, write a structured Markdown report, and grade it for
hallucinations — with a **Human-in-the-Loop** checkpoint before saving.

```
Researcher (Tavily) → Writer (GPT-4o/Claude) → Grader → 🧑 Human → Report
                ↑____________________________|  (retry loop, max 3×)
```

---

## Quick Start

### 1. Install Dependencies

```powershell
cd "c:\Users\sambh\Documents\FactFlow OS"
pip install -r requirements.txt
```

### 2. Configure Environment

```powershell
Copy-Item .env.example .env
```

Then edit `.env` and fill in your API keys:

| Variable | Required | Description |
|---|---|---|
| `OPENAI_API_KEY` | If using OpenAI | GPT-4o API key |
| `ANTHROPIC_API_KEY` | If using Anthropic | Claude 3.5 Sonnet key |
| `TAVILY_API_KEY` | ✅ Always | Tavily Search API key |
| `LLM_PROVIDER` | No (default: `openai`) | `"openai"` or `"anthropic"` |
| `MAX_ITER` | No (default: `3`) | Max Grader retry iterations |

### 3. Run

```powershell
# Interactive mode
python main.py

# Or pass topic directly
python main.py "latest advances in quantum computing"
```

---

## Architecture

### Agents

| Agent | File | Role |
|---|---|---|
| **Researcher** | `agents/researcher.py` | Queries Tavily, collects source docs |
| **Writer** | `agents/writer.py` | Synthesises docs into cited Markdown |
| **Grader** | `agents/grader.py` | LLM fact-checker; triggers retry if needed |

### State (`state.py`)

```python
class ResearchState(TypedDict):
    topic            : str          # User's research topic
    queries          : list[str]    # Active search queries
    source_documents : list[dict]   # Raw Tavily results
    draft            : str          # Writer's Markdown output
    critique         : str          # Grader's verdict text
    approved         : bool         # True when Grader is satisfied
    iteration        : int          # Loop counter
```

### Graph (`graph.py`)

- **`should_continue(state)`** — conditional edge: `approved=True` → END (HITL),
  `approved=False` → back to `researcher`
- **HITL breakpoint** — `interrupt_before=[END]` with `MemorySaver` checkpointer;
  the CLI resumes with `graph.invoke(None, config)` after human types `OK`

### Output

Final approved reports are saved to `reports/<topic>_<timestamp>.md`.

---

## Project Layout

```
FactFlow OS/
├── agents/
│   ├── __init__.py
│   ├── researcher.py   # Agent 1 — Tavily search
│   ├── writer.py       # Agent 2 — Markdown report writer
│   └── grader.py       # Agent 3 — Hallucination grader
├── utils/
│   ├── __init__.py
│   └── llm.py          # LLM factory (OpenAI / Anthropic)
├── reports/            # Auto-created; final reports saved here
├── graph.py            # LangGraph pipeline definition
├── main.py             # CLI entry point
├── state.py            # ResearchState TypedDict
├── requirements.txt
├── .env.example
└── README.md
```
