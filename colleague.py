# colleague.py: the AI colleague: classify -> search -> check -> answer
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langchain.chat_models import init_chat_model
from kb import GraphRAGIndex
from registry import load_registry, retirement_warnings

llm = init_chat_model("anthropic:claude-sonnet-5-5")
kb = GraphRAGIndex("kb")
registry = load_registry()


class State(TypedDict, total=False):
    question: str
    scope: str            # specific | overview
    draft: str            # GraphRAG's answer
    sources: list[dict]   # documents used, with their status
    warnings: list[str]
    answer: str


async def classify(state: State) -> State:
    msg = await llm.ainvoke(
        "Reply with one word. 'overview' if the question asks for themes, trends or a summary "
        "across all documents; otherwise 'specific'.\n\nQuestion: " + state["question"]
    )
    word = msg.text.strip().lower().rstrip(".")
    return {"scope": "overview" if word == "overview" else "specific"}


async def search(state: State) -> State:
    result = await kb.ask(state["question"], state["scope"])
    return {"draft": result.answer, "sources": result.sources}


def check(state: State) -> State:
    warnings = retirement_warnings(state["draft"], registry)
    stale = [s["title"] for s in state["sources"] if s["status"] in ("obsolete", "mixed")]
    if stale:
        warnings.append("Some sources may describe retired systems: " + ", ".join(stale))
    return {"warnings": warnings}


async def answer(state: State) -> State:
    if not state["warnings"]:
        return {"answer": state["draft"]}  # nothing to fix: skip the extra LLM call
    sources = "\n".join(
        f"- {s['title']} (status: {s['status']}, confidence {s['confidence']})"
        for s in state["sources"]
    )
    msg = await llm.ainvoke(
        "Rewrite the draft answer for a colleague. Prefer information from current sources. "
        "If something comes from an obsolete or mixed source, say so and name the replacement "
        "system. State every warning plainly. Do not add facts that are not in the draft.\n\n"
        "Warnings:\n" + "\n".join(state["warnings"]) + "\n\n"
        f"Sources:\n{sources}\n\nDraft:\n{state['draft']}\n\nQuestion: {state['question']}"
    )
    return {"answer": msg.text}


graph = StateGraph(State)
for name, fn in [("classify", classify), ("search", search), ("check", check), ("answer", answer)]:
    graph.add_node(name, fn)
graph.add_edge(START, "classify")
graph.add_edge("classify", "search")
graph.add_edge("search", "check")
graph.add_edge("check", "answer")
graph.add_edge("answer", END)
colleague = graph.compile()
