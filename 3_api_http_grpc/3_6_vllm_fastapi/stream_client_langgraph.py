import json
import os
from typing import Annotated
from typing_extensions import TypedDict

import requests
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph, add_messages

# адрес шлюза, токен и модель берём из окружения (по умолчанию — локальный шлюз из main.py)
URL = os.getenv("GATEWAY_URL", "http://localhost:8000/api") + "/stream"
TOKEN = os.getenv("AUTH_TOKEN", "qwe")
MODEL = os.getenv("MODEL_NAME")  # None -> шлюз подставит свою модель по умолчанию

HEADERS = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {TOKEN}",
}

BASE_SYSTEM_PROMPT = (
    "Ты полезный ассистент. Учитывай историю переписки ниже при ответе на новое сообщение. "
    "Не пересказывай историю целиком, используй ее только как контекст."
)


class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    enable_thinking: bool


def build_history_prompt(messages: list[BaseMessage]) -> str:
    history_lines: list[str] = []

    for message in messages[:-1]:
        if isinstance(message, SystemMessage):
            continue

        role = "User" if isinstance(message, HumanMessage) else "Assistant"
        history_lines.append(f"{role}: {message.content}")

    if not history_lines:
        return BASE_SYSTEM_PROMPT

    return (
        f"{BASE_SYSTEM_PROMPT}\n\n"
        "История диалога:\n"
        + "\n".join(history_lines)
    )


def chat_node(state: ChatState) -> ChatState:
    writer = get_stream_writer()
    messages = state["messages"]
    last_message = messages[-1]
    enable_thinking = state["enable_thinking"]

    if not isinstance(last_message, HumanMessage):
        raise ValueError("Last message must be HumanMessage")

    payload = {
        "message": last_message.content,
        "prompt": build_history_prompt(messages),
        "max_tokens": 512,
        "temperature": 0.7,
        "enable_thinking": enable_thinking,
    }
    if MODEL:
        payload["model"] = MODEL

    reasoning_parts: list[str] = []
    answer_parts: list[str] = []

    with requests.post(URL, headers=HEADERS, json=payload, stream=True, timeout=None) as response:
        response.raise_for_status()

        for line in response.iter_lines():
            if not line or not line.startswith(b"data: "):
                continue

            raw = line[len(b"data: "):]
            if raw == b"[DONE]":  # конец потока, как в OpenAI API
                break
            data = json.loads(raw)

            if "error" in data:
                raise RuntimeError(data["error"])

            reasoning = data.get("reasoning_content")
            content = data.get("content")

            if reasoning:
                reasoning_parts.append(reasoning)
                writer({"type": "reasoning", "token": reasoning})

            if content:
                answer_parts.append(content)
                writer({"type": "content", "token": content})

    final_answer = "".join(answer_parts).strip()
    final_reasoning = "".join(reasoning_parts).strip()

    if final_reasoning and final_answer:
        assistant_text = f"[Reasoning]\n{final_reasoning}\n\n[Answer]\n{final_answer}"
    elif final_reasoning:
        assistant_text = f"[Reasoning]\n{final_reasoning}"
    else:
        assistant_text = final_answer or "[empty response]"

    return {"messages": [AIMessage(content=assistant_text)]}


def build_graph():
    graph = StateGraph(ChatState)
    graph.add_node("chat", chat_node)
    graph.add_edge(START, "chat")
    graph.add_edge("chat", END)
    return graph.compile(checkpointer=MemorySaver())


def main():
    print("Streaming LangGraph CLI with memory")
    print("Напиши вопрос и нажми Enter")
    print("Память диалога сохраняется в рамках текущего запуска")
    print("Команды: /thinking on, /thinking off, /status")
    print("Для выхода: exit | quit | q | Ctrl+C")

    app = build_graph()
    config = {"configurable": {"thread_id": "cli-chat"}}
    enable_thinking = False

    while True:
        try:
            question = input("\n> ").strip()

            if question.lower() in {"exit", "quit", "q"}:
                print("Выход 👋")
                break

            if not question:
                continue

            if question.lower() == "/thinking on":
                enable_thinking = True
                print("Thinking включен")
                continue

            if question.lower() == "/thinking off":
                enable_thinking = False
                print("Thinking выключен")
                continue

            if question.lower() == "/status":
                print(f"Thinking: {'on' if enable_thinking else 'off'}")
                continue

            reasoning_started = False
            answer_started = False

            for chunk in app.stream(
                {
                    "messages": [HumanMessage(content=question)],
                    "enable_thinking": enable_thinking,
                },
                config=config,
                stream_mode="custom",
            ):
                if chunk["type"] == "reasoning":
                    if not reasoning_started:
                        print("\n\n****** THINKING ******\n")
                        reasoning_started = True
                    print(chunk["token"], end="", flush=True)

                if chunk["type"] == "content":
                    if not answer_started:
                        print("\n\n****** ANSWER ******\n")
                        answer_started = True
                    print(chunk["token"], end="", flush=True)

            print("\n\n--- END ---")

        except KeyboardInterrupt:
            print("\nВыход 👋")
            break


if __name__ == "__main__":
    main()
