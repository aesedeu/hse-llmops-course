"""Entry graph: router -> (self | rag). One whole answer.

Memory: an in-memory checkpointer (MemorySaver) keyed by session_id, so a
conversation is remembered while the process runs (lost on restart).

Every routing decision and the model's reasoning are logged to the file logger,
so they accumulate inside the container.
"""

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from typing_extensions import Annotated, TypedDict

from app.llm_factory import make_llm
from app.logging_setup import get_logger
from app.qdrant_agent import answer_with_qdrant_agent
from app.routing_schema import RouteDecision

log = get_logger("agent.decisions")


class ChatState(TypedDict):
    messages: Annotated[list, add_messages]
    route: str
    # route_reason: str
    sources: list[dict]


def build_graph(checkpointer=None):
    router_llm = make_llm(temperature=0.0).with_structured_output(RouteDecision)
    chat_llm = make_llm(temperature=0.3)

    def router_node(state: ChatState):
        decision = router_llm.invoke(
            [
                SystemMessage(
                    content=(
                        "You are a head routing agent. Choose exactly one target for the message:\n"
                        "- self: greetings, small talk, general questions you can answer directly.\n"
                        "- rag: anything that should be looked up in a knowledge base of documents.\n"
                        "If in doubt, choose self."
                    )
                ),
                *state["messages"],
            ]
        )
        log.info("ROUTER -> %s", decision.target)
        # return {"route": decision.target, "route_reason": decision.reason}
        return {"route": decision.target}

    def self_node(state: ChatState):
        log.info("SELF: answering directly")
        prompt = "You are a friendly assistant. Answer briefly in the user's language."
        response = chat_llm.invoke([SystemMessage(content=prompt), *state["messages"]])
        return {"messages": [response], "sources": []}

    def rag_node(state: ChatState):
        last_user = next(
            (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), None
        )
        question = last_user.content if last_user else ""
        log.info("RAG: delegating to Qdrant agent | query=%r", question)
        answer, sources = answer_with_qdrant_agent(question)
        log.info("RAG: done | sources=%d", len(sources))
        return {"messages": [AIMessage(content=answer)], "sources": sources}

    def route_after_router(state: ChatState):
        return state["route"]

    graph = StateGraph(ChatState)
    graph.add_node("router", router_node)
    graph.add_node("self", self_node)
    graph.add_node("rag", rag_node)
    graph.add_edge(START, "router")
    graph.add_conditional_edges("router", route_after_router, {"self": "self", "rag": "rag"})
    graph.add_edge("self", END)
    graph.add_edge("rag", END)
    return graph.compile(checkpointer=checkpointer)
