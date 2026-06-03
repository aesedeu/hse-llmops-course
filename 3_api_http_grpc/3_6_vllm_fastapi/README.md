# 3.6 FastAPI Gateway поверх vLLM (OpenAI-compatible API)

## Что демонстрирует
- Как поставить API-шлюз между клиентом и LLM-сервером.
- Авторизацию, health/metrics ручки и обычный + streaming ответы.

## Как запустить
```bash
cd 3_api_http_grpc/3_6_vllm_fastapi

# 1) Поднять vLLM OpenAI-compatible endpoint
uv run python -m vllm.entrypoints.openai.api_server \
  --model Qwen/Qwen3-1.7B \
  --port 8080 \
  --tensor-parallel-size 1 \
  --max-num-seqs 1 \
  --max-num-batched-tokens 4096 \
  --max-model-len 4096 \
  --reasoning-parser deepseek_r1 \
  --trust-remote-code

# 2) Поднять gateway
python main.py
```

## Проверка API
```bash
# прямой вызов vLLM
curl -X POST http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer qwe" \
  -d '{
    "model": "unsloth/Qwen3.6-35B-A3B-UD-MLX-4bit",
    "messages": [{"role": "user", "content": "Расскажи принцип суперпозиции в физике"}],
    "max_tokens": 8000,
    "chat_template_kwargs": {"enable_thinking": false},
    "temperature": 0.7
  }'

# вызов через gateway без reasoning (Bearer token по умолчанию: qwe)
curl -X POST http://localhost:8000/api/response \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer qwe" \
  -d '{
    "model": "unsloth/Qwen3.6-35B-A3B-UD-MLX-4bit",
    "message": "Say hello in one sentence",
    "enable_thinking": false
  }'

# вызов через gateway c reasoning
curl -X POST http://localhost:8000/api/response \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer qwe" \
  -d '{
    "model": "unsloth/Qwen3.6-35B-A3B-UD-MLX-4bit",
    "message": "Solve 17 * 23 step by step",
    "enable_thinking": true
  }'
```

## Streaming-режим
```bash
python stream_client.py

# CLI-клиент на LangGraph с памятью диалога и streaming
python stream_client_langgraph.py
```

## Как это работает
- `/api/response`: обычный синхронный ответ модели. Поддерживает `enable_thinking: true/false`.
- `/api/stream`: SSE-поток токенов и reasoning. Тоже поддерживает `enable_thinking: true/false`.
- `/api/models`, `/api/metrics`, `/api/healthcheck`: тех. ручки для мониторинга и диагностики.
