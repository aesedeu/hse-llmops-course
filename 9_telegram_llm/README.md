# Как запустить проект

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
    "extra_body": {"chat_template_kwargs": {"enable_thinking": true}},
    "temperature": 0.7
  }'

uv run bot.py
```