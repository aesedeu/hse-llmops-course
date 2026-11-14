# /// script
# requires-python = ">=3.10"
# dependencies = ["openai>=2.0"]
# ///
"""Семинар 1.1 — первый запрос к LLM через OpenAI-совместимый API.

Один и тот же код работает с любым бэкендом: Ollama, vLLM, SGLang, LiteLLM-gateway
или облачный провайдер. Меняются только переменные окружения:

    OPENAI_BASE_URL   адрес API          (по умолчанию Ollama: http://localhost:11434/v1)
    OPENAI_API_KEY    ключ               (локальным серверам обычно не важен)
    MODEL_NAME        имя модели         (по умолчанию qwen3.5:0.8b)
    PRICE_IN_PER_M    цена 1M входных токенов, $   (для оценки стоимости, по умолчанию 0)
    PRICE_OUT_PER_M   цена 1M выходных токенов, $

Запуск:  uv run first_request.py "Объясни, что такое KV-cache, в двух предложениях"
"""
import os
import sys
import time

from openai import OpenAI

BASE_URL = os.getenv("OPENAI_BASE_URL", "http://localhost:11434/v1")
API_KEY = os.getenv("OPENAI_API_KEY", "not-needed")
MODEL = os.getenv("MODEL_NAME", "qwen3.5:0.8b")
PRICE_IN = float(os.getenv("PRICE_IN_PER_M", "0"))
PRICE_OUT = float(os.getenv("PRICE_OUT_PER_M", "0"))

client = OpenAI(base_url=BASE_URL, api_key=API_KEY, timeout=120)


def cost(usage) -> float:
    """Стоимость запроса в $ по числу токенов (usage приходит от сервера)."""
    return (usage.prompt_tokens * PRICE_IN + usage.completion_tokens * PRICE_OUT) / 1e6


def ask(prompt: str) -> None:
    """Обычный запрос: ждём ответ целиком."""
    t0 = time.perf_counter()
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=512,
        temperature=0.7,
    )
    dt = time.perf_counter() - t0
    u = resp.usage
    # у reasoning-моделей content может быть None, если все max_tokens ушли на рассуждения
    print(resp.choices[0].message.content or f"(пустой ответ, finish_reason={resp.choices[0].finish_reason})")
    print(f"\n[обычный]  latency={dt:.2f} с  токены: вход={u.prompt_tokens} "
          f"выход={u.completion_tokens}  стоимость=${cost(u):.6f}")


def ask_stream(prompt: str) -> None:
    """Стриминг: меряем TTFT (time to first token) и скорость генерации."""
    t0 = time.perf_counter()
    ttft, n_chunks, usage = None, 0, None
    stream = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=512,
        stream=True,
        stream_options={"include_usage": True},  # последний чанк принесёт usage
    )
    for chunk in stream:
        if chunk.usage:
            usage = chunk.usage
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta
        # reasoning-модели (Qwen3.x и др.) сначала «думают»: текст рассуждений
        # приходит в отдельном поле (reasoning / reasoning_content) — тоже токены
        extra = delta.model_extra or {}
        piece = delta.content or extra.get("reasoning") or extra.get("reasoning_content") or ""
        if piece:
            if ttft is None:
                ttft = time.perf_counter() - t0
            n_chunks += 1
            if delta.content:
                print(delta.content, end="", flush=True)
    total = time.perf_counter() - t0
    n_out = usage.completion_tokens if usage else n_chunks  # чанк ≈ токен, если usage нет
    decode = max(total - (ttft or 0), 1e-6)
    print(f"\n\n[стриминг] TTFT={ttft or 0:.2f} с  всего={total:.2f} с  "
          f"выход≈{n_out} ток.  скорость≈{n_out / decode:.1f} ток/с")
    if usage:
        print(f"           стоимость=${cost(usage):.6f}  (вход={usage.prompt_tokens} ток.)")


if __name__ == "__main__":
    prompt = " ".join(sys.argv[1:]) or "Объясни, что такое KV-cache, в двух предложениях"
    print(f"Сервер: {BASE_URL}   модель: {MODEL}")
    print("Доступные модели:", [m.id for m in client.models.list().data][:10], "\n")
    ask(prompt)
    print("\n" + "-" * 60 + "\n")
    ask_stream(prompt)
