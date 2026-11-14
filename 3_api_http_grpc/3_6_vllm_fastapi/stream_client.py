import json
import os

import requests

# адрес шлюза, токен и модель берём из окружения (по умолчанию — локальный шлюз из main.py)
URL = os.getenv("GATEWAY_URL", "http://localhost:8000/api") + "/stream"
TOKEN = os.getenv("AUTH_TOKEN", "qwe")
MODEL = os.getenv("MODEL_NAME")  # None -> шлюз подставит свою модель по умолчанию

headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {TOKEN}",
}


def main():
    print("Streaming LLM CLI")
    print("Напиши вопрос и нажми Enter")
    print("Команды: /thinking on, /thinking off, /status")
    print("Для выхода: exit | quit | q | Ctrl+C")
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

            payload = {
                "message": question,
                "max_tokens": 512,
                "temperature": 0.7,
                "enable_thinking": enable_thinking,
            }
            if MODEL:
                payload["model"] = MODEL

            reasoning_started = False
            answer_started = False

            with requests.post(URL, headers=headers, json=payload, stream=True) as r:
                r.raise_for_status()

                for line in r.iter_lines():
                    if not line:
                        continue

                    if not line.startswith(b"data: "):
                        continue

                    raw = line[len(b"data: ") :]
                    if raw == b"[DONE]":  # конец потока, как в OpenAI API
                        break
                    data = json.loads(raw)

                    if "error" in data:
                        print("\n[ERROR]", data["error"])
                        break

                    reasoning = data.get("reasoning_content")
                    content = data.get("content")

                    if reasoning:
                        if not reasoning_started:
                            print("\n\n****** THINKING ******\n")
                            reasoning_started = True
                        print(reasoning, end="", flush=True)

                    if content:
                        if not answer_started:
                            print("\n\n****** ANSWER ******\n")
                            answer_started = True
                        print(content, end="", flush=True)

            print("\n\n--- END ---")

        except KeyboardInterrupt:
            print("\nВыход 👋")
            break


if __name__ == "__main__":
    main()
