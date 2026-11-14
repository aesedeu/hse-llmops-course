#!/bin/sh
# Запуск собранного образа Triton (см. triton_build.sh).
# Запускать из каталога triton_python:  bash triton_run_custom.sh
#   есть nvidia-smi → контейнер получает GPU 0;  нет (Mac, ноутбук без NVIDIA) → модели работают на CPU
set -e
cd "$(dirname "$0")"

# отдельная docker-сеть для контейнера triton-0
docker network inspect triton-net >/dev/null 2>&1 || docker network create triton-net

if command -v nvidia-smi >/dev/null 2>&1; then
  GPU_ARGS='--gpus "device=0"'
else
  GPU_ARGS=''
  echo "NVIDIA GPU не найдена — Triton запустится на CPU (KIND_AUTO в config.pbtxt)"
fi

# веса HF (bge-m3, reranker ~2 ГБ каждый) кэшируются на хосте: повторный запуск не качает их заново
HF_CACHE="${HF_HOME:-$HOME/.cache/huggingface}"
mkdir -p "$HF_CACHE"

eval docker run $GPU_ARGS \
	--name triton-0 \
	--network triton-net \
	--shm-size=10gb \
	-p "${HTTP_PORT:-8000}:8000" \
	-p "${GRPC_PORT:-8001}:8001" \
	-p "${METRICS_PORT:-8002}:8002" \
	-v "$(pwd)/models:/models" \
	-v "$HF_CACHE:/root/.cache/huggingface" \
	-d \
	aesedeu/triton-inference-custom:v0.1
# 8000 — HTTP (KServe v2 API), 8001 — gRPC, 8002 — метрики Prometheus
# порт хоста занят?  HTTP_PORT=18000 GRPC_PORT=18001 METRICS_PORT=18002 bash triton_run_custom.sh
# логи:  docker logs -f triton-0   (ждём таблицу моделей со статусом READY)
