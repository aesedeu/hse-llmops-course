import requests
import json

URL = "http://localhost:8000/api/stream"
TOKEN = "qwe"
MODEL = "unsloth/Qwen3.6-35B-A3B-UD-MLX-4bit"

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
                "model": MODEL,
                "message": question,
                "max_tokens": 512,
                "temperature": 0.7,
                "enable_thinking": enable_thinking,
            }

            reasoning_started = False
            answer_started = False

            with requests.post(URL, headers=headers, json=payload, stream=True) as r:
                r.raise_for_status()

                for line in r.iter_lines():
                    if not line:
                        continue

                    if not line.startswith(b"data: "):
                        continue

                    data = json.loads(line[len(b"data: ") :])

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
