# Запуск vllm на Apple Silicon

- DOCS: https://docs.vllm.ai/projects/vllm-metal/en/latest/supported_models/#text-only-language-models
- GH: https://github.com/vllm-project/vllm-metal

```bash
curl -fsSL https://raw.githubusercontent.com/vllm-project/vllm-metal/main/install.sh | bash
```

Создается отдельное виртулаьное окружение. Активируем его
```bash
source ~/.venv-vllm-metal/bin/activate
```

Запускаем vllm
```bash
export VLLM_METAL_USE_MLX=1
export VLLM_METAL_BLOCK_SIZE=16
export HF_HUB_CACHE=/Volumes/aweeu_t7/hf_cache/hub

# Qwen/Qwen3-1.7B
python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen3-1.7B \
    --served-model-name Qwen/Qwen3-1.7B \
    --port 8080 \
    --tensor-parallel-size 1 \
    --max-num-seqs 1 \
    --max-num-batched-tokens 4096 \
    --max-model-len 4096 \
    --reasoning-parser deepseek_r1 \
    --trust-remote-code

# Qwen/Qwen3-8B
python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen3-8B \
    --served-model-name Qwen/Qwen3-8B \
    --port 8080 \
    --api-key qwe \
    --tensor-parallel-size 1 \
    --max-num-seqs 1 \
    --max-num-batched-tokens 16000 \
    --max-model-len 16000 \
    --reasoning-parser deepseek_r1 \
    --trust-remote-code


# Qwen/Qwen3.6-35B-A3B-FP8
python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen3.6-35B-A3B-FP8 \
    --served-model-name Qwen/Qwen3.6-35B-A3B-FP8 \
    --port 8080 \
    --api-key qwe \
    --tensor-parallel-size 1 \
    --max-num-seqs 8 \
    --max-model-len 32000 \
    --enable-auto-tool-choice \
    --tool-call-parser qwen3_coder \
    --reasoning-parser qwen3 \
    --language-model-only

# unsloth/Qwen3.6-35B-A3B-UD-MLX-4bit (macOS only)
python -m vllm.entrypoints.openai.api_server \
    --model unsloth/Qwen3.6-35B-A3B-UD-MLX-4bit \
    --served-model-name unsloth/Qwen3.6-35B-A3B-UD-MLX-4bit \
    --port 8080 \
    --api-key qwe \
    --tensor-parallel-size 1 \
    --max-num-seqs 8 \
    --max-model-len 204800 \
    --max-num-batched-tokens 8192 \
    --disable-custom-all-reduce \
    --enable-auto-tool-choice \
    --tool-call-parser qwen3_coder \
    --enable-auto-tool-choice \
    --reasoning-parser qwen3 \
    --enable-prefix-caching \
    --enable-chunked-prefill \
    --language-model-only
```

# Архитектура vLLM + MLX
```markdown
┌─────────────────────────────────────────────────────────────┐
│                          vLLM Core                          │
│          Engine, Scheduler, API Server, Tokenizers          │
└─────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                   vllm_metal Plugin Layer                   │
│ ┌─────────────────┐ ┌────────────────┐ ┌──────────────────┐ │
│ │ MetalPlatform   │ │ MetalWorker    │ │ MetalModelRunner │ │
│ │ (Platform)      │ │ (Worker)       │ │ (ModelRunner)    │ │
│ └─────────────────┘ └────────────────┘ └──────────────────┘ │
└─────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                   Unified Compute Backend                   │
│ ┌───────────────────────────┐ ┌───────────────────────────┐ │
│ │   MLX Backend             │ │   PyTorch Backend         │ │
│ │   (Primary)               │ │   (Model Loading/Interop) │ │
│ │                           │ │                           │ │
│ │ • SDPA Attention          │ │ • HuggingFace Loading     │ │
│ │ • RMSNorm                 │ │ • Weight Conversion       │ │
│ │ • RoPE                    │ │ • Tensor Bridge           │ │
│ │ • Cache Ops               │ │                           │ │
│ └───────────────────────────┘ └───────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                       Metal GPU Layer                       │
│          Apple Silicon Unified Memory Architecture          │
└─────────────────────────────────────────────────────────────┘
```

# Запросы в модели
---
## Напрямую в vllm
---
```bash
# Если в запросе передать `enable_thinking: false`, то весь ответ будет в `reasoning_content`
# По дефолту также `true`

# vllm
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
```

## Вызов через gateway
---
```bash
# no reasoning
curl --location 'http://localhost:4000/chat/completions' \
    --header 'Authorization: Bearer sk-1234' \
    --header 'Content-Type: application/json' \
    --data '{
    "model": "unsloth/Qwen3.6-35B-A3B-UD-MLX-4bit",
    "messages": [
        {
        "role": "user",
        "content": "Расскажи принцип суперпозиции в физике"
        }
    ],
    "chat_template_kwargs": {"enable_thinking": false}
}'

# reasoning
curl --location 'http://localhost:4000/chat/completions' \
    --header 'Authorization: Bearer sk-1234' \
    --header 'Content-Type: application/json' \
    --data '{
    "model": "unsloth/Qwen3.6-35B-A3B-UD-MLX-4bit",
    "messages": [
        {
        "role": "user",
        "content": "Расскажи принцип суперпозиции в физике"
        }
    ],
    "chat_template_kwargs": {"enable_thinking": true},
    "reasoning_effort": "low"
}'
```

# Claude Code

vLLM:
```bash
export ANTHROPIC_BASE_URL=http://localhost:8080
export ANTHROPIC_API_KEY=qwe
export ANTHROPIC_AUTH_TOKEN=qwe
export ANTHROPIC_DEFAULT_OPUS_MODEL=unsloth/Qwen3.6-35B-A3B-UD-MLX-4bit
export ANTHROPIC_DEFAULT_SONNET_MODEL=unsloth/Qwen3.6-35B-A3B-UD-MLX-4bit
export ANTHROPIC_DEFAULT_HAIKU_MODEL=unsloth/Qwen3.6-35B-A3B-UD-MLX-4bit

claude --model unsloth/Qwen3.6-35B-A3B-UD-MLX-4bit
```

litellm gateway:
```bash
export ANTHROPIC_BASE_URL=http://localhost:4000
export ANTHROPIC_API_KEY=sk-1234
export ANTHROPIC_AUTH_TOKEN=sk-1234
export ANTHROPIC_DEFAULT_OPUS_MODEL=cyankiwi/Qwen3.6-35B-A3B-AWQ-4bit
export ANTHROPIC_DEFAULT_SONNET_MODEL=cyankiwi/Qwen3.6-35B-A3B-AWQ-4bit
export ANTHROPIC_DEFAULT_HAIKU_MODEL=cyankiwi/Qwen3.6-35B-A3B-AWQ-4bit

claude --model cyankiwi/Qwen3.6-35B-A3B-AWQ-4bit
```