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

# vllm
curl -X POST http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Qwen/Qwen3-1.7B",
    "messages": [{"role": "user", "content": "Hello"}],
    "max_tokens": 256,
    "temperature": 0.7
  }'

# gateway
curl -X POST http://localhost:8000/api/response -H "Content-Type: application/json" -H "Authorization: Bearer qwe" -d '{
    "model": "Qwen/Qwen3-1.7B",
    "message": "Say hello in one sentence",
    "max_tokens": 256,
    "temperature": 0.7
  }'

# cli chat (без истории чата)
python stream_client.py
```