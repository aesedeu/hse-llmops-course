"""RAG agent over Qdrant: single tool (search), relevance gate, sources.

Lightweight variant: no streaming. Decisions are logged via the file logger so
they accumulate inside the container.
"""

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field
from typing_extensions import Annotated, TypedDict

from app.config import RELEVANCE_THRESHOLD, SEARCH_TOP_K
from app.embeddings import embed_query
from app.llm_factory import make_llm
from app.logging_setup import get_logger
from app.qdrant_store import list_documents, search

log = get_logger("agent.decisions")

NO_RELEVANT = "NO_RELEVANT_RESULTS"
NO_DOCS_REPLY = (
    "В базе знаний пока нет загруженных документов. "
    "Загрузите файл через POST /ingest, и я смогу искать по нему."
)
QDRANT_DOWN_REPLY = "База знаний недоступна: Qdrant не отвечает."


def format_sources(sources: list[dict]) -> str:
    if not sources:
        return ""
    return "\n".join(
        f"  - {s['source']} (стр. {s['page']}, score={s['score']})" for s in sources
    )


class QdrantAgentState(TypedDict):
    messages: Annotated[list, add_messages]
    sources: list[dict]


class SearchInput(BaseModel):
    query: str = Field(description="Natural-language query to search the knowledge base for.")


@tool(args_schema=SearchInput)
def search_knowledge_base(query: str) -> str:
    """Search the Qdrant knowledge base and return the most relevant chunks."""
    raise NotImplementedError  # real work happens in the tool node


def _run_search(query: str) -> tuple[str, list[dict]]:
    log.info("RAG search: query=%r", query)
    hits = search(embed_query(query), top_k=SEARCH_TOP_K)
    relevant = [h for h in hits if h.score >= RELEVANCE_THRESHOLD]
    best = hits[0].score if hits else 0.0
    log.info(
        "RAG retrieved: %d hit(s), best=%.3f, %d above threshold %.2f",
        len(hits), best, len(relevant), RELEVANCE_THRESHOLD,
    )
    if not relevant:
        return f"{NO_RELEVANT}\nBest similarity {best:.3f} < threshold {RELEVANCE_THRESHOLD}.", []

    sources: list[dict] = []
    blocks: list[str] = []
    for rank, hit in enumerate(relevant, start=1):
        payload = hit.payload or {}
        sources.append(
            {"source": payload.get("source", "unknown"), "page": payload.get("page", "?"),
             "score": round(hit.score, 3)}
        )
        blocks.append(
            f"[chunk {rank}] source={payload.get('source')} page={payload.get('page')} "
            f"score={hit.score:.3f}\n{payload.get('text', '')}"
        )
    return "\n\n".join(blocks), sources


def build_qdrant_agent(available_docs: list[str]):
    docs_line = ", ".join(available_docs)
    llm_with_tools = make_llm(temperature=0.0).bind_tools([search_knowledge_base])

    prompt = (
        "You are a retrieval agent answering strictly from a Qdrant knowledge base.\n"
        f"Documents available to search: {docs_line}.\n"
        "Always call search_knowledge_base before answering a content question. "
        "Answer only from the retrieved chunks; do not use outside knowledge. "
        f"If the tool returns {NO_RELEVANT}, tell the user the knowledge base has no "
        "relevant information and do not invent an answer. Answer in the user's language."
    )

    def assistant_node(state: QdrantAgentState):
        return {"messages": [llm_with_tools.invoke([SystemMessage(content=prompt), *state["messages"]])]}

    def tools_node(state: QdrantAgentState):
        last = state["messages"][-1]
        if not isinstance(last, AIMessage):
            return {}
        new_messages: list[ToolMessage] = []
        collected: list[dict] = []
        for call in last.tool_calls:
            if call["name"] == "search_knowledge_base":
                text, sources = _run_search(call["args"]["query"])
                collected.extend(sources)
                new_messages.append(ToolMessage(content=text, tool_call_id=call["id"]))
            else:
                new_messages.append(
                    ToolMessage(content=f"Unsupported tool: {call['name']}", tool_call_id=call["id"])
                )
        return {"messages": new_messages, "sources": collected}

    def route_after_assistant(state: QdrantAgentState):
        last = state["messages"][-1]
        return "tools" if isinstance(last, AIMessage) and last.tool_calls else "end"

    graph = StateGraph(QdrantAgentState)
    graph.add_node("rag_assistant", assistant_node)
    graph.add_node("tools", tools_node)
    graph.set_entry_point("rag_assistant")
    graph.add_conditional_edges("rag_assistant", route_after_assistant, {"tools": "tools", "end": END})
    graph.add_edge("tools", "rag_assistant")
    return graph.compile()


def answer_with_qdrant_agent(question: str) -> tuple[str, list[dict]]:
    """Run the RAG agent. Returns (answer_text, sources_used)."""
    try:
        available = list_documents()
    except Exception as exc:
        log.warning("knowledge base unavailable: %s", str(exc)[:150])
        return QDRANT_DOWN_REPLY, []
    if not available:
        log.info("knowledge base empty — no documents ingested")
        return NO_DOCS_REPLY, []

    log.info("RAG over documents: %s", ", ".join(available))
    agent = build_qdrant_agent(available)
    result = agent.invoke({"messages": [HumanMessage(content=question)], "sources": []})
    answer = result["messages"][-1].content

    seen = set()
    unique: list[dict] = []
    for s in result.get("sources", []):
        key = (s["source"], s["page"])
        if key not in seen:
            seen.add(key)
            unique.append(s)
    return answer, unique
