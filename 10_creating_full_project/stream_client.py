import requests
import json

URL = "http://localhost:8000/api/stream"
TOKEN = "qwe"

headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {TOKEN}",
}


def main():
    print("Streaming LLM CLI")
    conversation_id = "test-cli"
    enable_thinking = bool(int(input("enable_thinking (1/0): ")))
    print(f"Reasoning mode: {enable_thinking}")

    # Получение имени модели

    MODEL_NAME = requests.get(
        "http://localhost:8000/models",
        timeout=10,
    ).json()['data'][0]['id']
    print(f"Model: {MODEL_NAME}")

    print("Напиши вопрос и нажми Enter")
    print("Для выхода: exit | quit | q | Ctrl+C")

    while True:
        try:
            question = input("\n> ").strip()

            if question.lower() in {"exit", "quit", "q"}:
                print("Выход 👋")
                break

            if not question:
                continue

            payload = {
                "conversation_id": conversation_id,
                "model": MODEL_NAME,
                "message": question,
                "max_tokens": 512,
                "enable_thinking": enable_thinking,
                "temperature": 0.7,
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

                    if reasoning and not enable_thinking:
                        if not reasoning_started:
                            print(f"\n\n****** ANSWER ({MODEL_NAME}) ******\n")
                            reasoning_started = True
                        print(reasoning, end="", flush=True)
                    elif reasoning and enable_thinking:
                        if not reasoning_started:
                            print(f"\n\n****** REASONING ({MODEL_NAME}) ******\n")
                            reasoning_started = True
                        print(reasoning, end="", flush=True)

                    if content:
                        if not answer_started:
                            print(f"\n\n****** ANSWER ({MODEL_NAME}) ******\n")
                            answer_started = True
                        print(content, end="", flush=True)

            print("\n\n--- END ---")

        except KeyboardInterrupt:
            print("\nВыход 👋")
            break


if __name__ == "__main__":
    main()
