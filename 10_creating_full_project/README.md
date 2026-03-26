# Запуск проекта

```bash
# Запуск небольшой LLM
uv run python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen3-1.7B \
    --port 8080 \
    --tensor-parallel-size 1 \
    --max-num-seqs 1 \
    --max-num-batched-tokens 4096 \
    --max-model-len 4096 \
    --reasoning-parser deepseek_r1 \
    --trust-remote-code

# с prefix-cahcing
uv run python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen3-1.7B \
    --port 8080 \
    --tensor-parallel-size 1 \
    --max-num-seqs 1 \
    --max-num-batched-tokens 4096 \
    --max-model-len 4096 \
    --reasoning-parser deepseek_r1 \
    --enable-prefix-caching \
    --trust-remote-code

# или с ризонингом
uv run python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen3-1.7B \
    --port 8080 \
    --tensor-parallel-size 1 \
    --max-num-seqs 1 \
    --max-num-batched-tokens 4096 \
    --max-model-len 4096 \
    --reasoning-parser deepseek_r1 \
    --speculative_config '{"model": "Qwen/Qwen3-0.6B", "num_speculative_tokens": 5}' \
    --trust-remote-code

# более новая версия vllm в контейнере
docker run -it --rm --name vllm-container \
  --runtime=nvidia --gpus=all \
  -v ~/.cache/huggingface:/root/.cache/huggingface \
  -p 80:8080 \
  --ipc=host \
  vllm/vllm-openai:v0.18.0 \
  Qwen/Qwen3.5-27B \
  --api-key "aa40eMgqX9S8" \
  --port 8080 \
  --tensor-parallel-size 1 \
  --reasoning-parser qwen3 \
  --max-num-seqs 8 \
  --max-num-batched-tokens 56000 \
  --max-model-len 28000 \
  --gpu-memory-utilization 0.9

# Старт всего проекта
docker compose up -d
```

# Запросы
```bash
# Если в запросе передать `enable_thinking: false`, то весь ответ будет в `reasoning_content`
# По дефолту также `true`

# vllm
curl -X POST http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Qwen/Qwen3-1.7B",
    "messages": [{"role": "user", "content": "Say hello 10 times only"}],
    "max_tokens": 256,
    "temperature": 0.7
  }'

# gateway
curl -X POST http://localhost:8000/api/response -H "Content-Type: application/json" -H "Authorization: Bearer qwe" -d '{
    "conversation_id": "test_id_123",
    "model": "Qwen/Qwen3-1.7B",
    "message": "Say hello 10 times only",
    "max_tokens": 256,
    "enable_thinking": false,
    "temperature": 0.7
  }'

# cli chat (без истории чата)
uv run stream_client.py
```

# Мониторинг
1. Добавить источник метрик `Prometheus` -> `http://prometheus:9090`
2. vLLM id дашборда: 24756
3. Для графика с LLM указать вверху в фильтрах поднятую модель
4. FastAPI id дашборда: 22676
5. На macos для запуска установить и запустить `brew services start node_exporter`
6. Node exporter id дашборда: 1860
