#!/bin/bash
# Своя модель на ноутбуке (Apple Silicon): vLLM + плагин vllm-metal (считает на GPU Mac через MLX).
# Запускать НА MAC, в отдельном терминале — сервер работает, пока открыт терминал (Ctrl-C — остановить).
#
# Один раз: окружение vllm-metal (https://github.com/vllm-project/vllm-metal) — создаст ~/.venv-vllm-metal
#   curl -fsSL https://raw.githubusercontent.com/vllm-project/vllm-metal/main/install.sh | bash -s -- --stable
#   (без "-s -- --stable" ставится свежая dev-сборка; нужен macOS 15+, Apple Silicon, Python 3.12)
#
# Ключ API: переменная окружения VLLM_API_KEY или файл .env рядом со скриптом (шаблон — .env.example).
# Любой параметр ниже можно переопределить переменной окружения, например для Mac с 16 ГБ памяти:
#   MAX_MODEL_LEN=8192 MAX_BATCHED_TOKENS=2048 ./run_vllm_mac.sh
set -eo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

_key_from_env="${VLLM_API_KEY:-}"                    # ключ из окружения важнее, чем из .env
if [ -f "$SCRIPT_DIR/.env" ]; then set -a; . "$SCRIPT_DIR/.env"; set +a; fi
VLLM_API_KEY="${_key_from_env:-${VLLM_API_KEY:-}}"
: "${VLLM_API_KEY:?задайте VLLM_API_KEY: export VLLM_API_KEY=... или впишите в $SCRIPT_DIR/.env (см. .env.example)}"

VENV="${VLLM_METAL_VENV:-$HOME/.venv-vllm-metal}"    # куда install.sh поставил vLLM + vllm-metal
if [ ! -f "$VENV/bin/activate" ]; then
  echo "Не найдено окружение $VENV — сначала установите vllm-metal (команда в шапке скрипта)" >&2
  exit 1
fi
source "$VENV/bin/activate"
export VLLM_METAL_BACKEND=mlx                        # считать на MLX (GPU Mac через Metal) — это и так по умолчанию
export HF_HUB_CACHE="${HF_HUB_CACHE:-$HOME/.cache/huggingface/hub}"   # где лежат веса (скачаются при первом запуске, ~6 ГБ)

MODEL="${MODEL:-lmstudio-community/Qwen3.5-9B-MLX-4bit}"   # Qwen3.5 9B, 4-битная квантизация под MLX
SERVED_NAME="${SERVED_NAME:-qwen3.5-9b}"
HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-8080}"

args=(
  --served-model-name "$SERVED_NAME"                 # имя модели в API — его указываем в клиентах ("model": "qwen3.5-9b")
  --host "$HOST"                                     # 0.0.0.0 — слушать все интерфейсы: придут из Docker-контейнеров и с других машин сети;
                                                     #   только для себя — HOST=127.0.0.1
  --port "$PORT"                                     # порт API (OpenAI-совместимый: /v1/chat/completions, /v1/models)
  --api-key "$VLLM_API_KEY"                          # без ключа /v1/* отвечает 401. НО /invocations (тот же инференс),
                                                     #   /metrics и /health ключ не проверяют → если сеть не нужна, HOST=127.0.0.1
  --max-model-len "${MAX_MODEL_LEN:-65536}"          # максимум токенов в одном запросе (промпт + ответ); меньше — меньше памяти под KV-кэш
  --gpu-memory-utilization "${GPU_MEM_UTIL:-0.5}"    # доля лимита Metal под vLLM (веса + KV-кэш). Лимит ≈ 80% RAM:
                                                     #   на Mac 48 ГБ ≈ 40 ГБ × 0.5 ≈ 20 ГБ → ~13,5 ГБ под KV ≈ 390K токенов (см. лог)
                                                     #   По умолчанию 0.92 — vLLM займёт почти всю память Mac, и рядом с Docker/IDE начнётся своп
  --max-num-seqs "${MAX_NUM_SEQS:-8}"                # сколько запросов модель обрабатывает одновременно (размер батча на decode)
  --max-num-batched-tokens "${MAX_BATCHED_TOKENS:-8192}"   # сколько токенов максимум в одном шаге батча (ограничивает пики памяти)
  --enable-chunked-prefill                           # длинный промпт считать кусками, не блокируя генерацию у других запросов (в V1 и так включено)
  --enable-prefix-caching                            # переиспользовать KV-кэш общего начала промптов (системный промпт агента + история);
                                                     #   для Qwen3.5 на Metal помечено как экспериментальное
  --language-model-only                              # Qwen3.5 мультимодальная — картинки нам не нужны, не грузим vision-часть
  --reasoning-parser qwen3                           # «мысли» модели (<think>…</think>) отдавать отдельно — в поле reasoning
  --default-chat-template-kwargs '{"enable_thinking": false}'   # по умолчанию НЕ думать: агентам важна скорость
                                                     #   (включить на один запрос: "chat_template_kwargs": {"enable_thinking": true})
  --enable-auto-tool-choice                          # модель сама решает, вызывать ли инструмент (tool_choice: auto) — без этого агенты не работают
  --tool-call-parser qwen3_coder                     # как вытаскивать вызовы инструментов из текста модели (формат Qwen3.5)
  --uvicorn-log-level warning                        # не печатать каждую строку веб-сервера
)
echo "🚀 vLLM: $MODEL → http://$HOST:$PORT (модель в API: $SERVED_NAME)"
exec vllm serve "$MODEL" "${args[@]}"
