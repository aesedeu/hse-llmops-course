#!/bin/sh
# Сборка образа Triton с зависимостями python-бэкенда (torch, transformers, FlagEmbedding).
# Запускать из каталога triton_python. Версию базового образа можно поменять: TRITON_VERSION=25.11
#   GPU-сервер (x86_64 + NVIDIA): linux/amd64 + torch под CUDA
#   Mac (Apple Silicon):          linux/arm64 + torch CPU — Triton работает без GPU, для отладки и демо
set -e
cd "$(dirname "$0")"

case "$(uname -m)" in
  arm64|aarch64) DEFAULT_PLATFORM=linux/arm64; DEFAULT_TORCH=https://download.pytorch.org/whl/cpu ;;
  *)             DEFAULT_PLATFORM=linux/amd64; DEFAULT_TORCH=https://download.pytorch.org/whl/cu130 ;;
esac
PLATFORM="${PLATFORM:-$DEFAULT_PLATFORM}"
TORCH_INDEX="${TORCH_INDEX:-$DEFAULT_TORCH}"
echo "platform=$PLATFORM  torch=$TORCH_INDEX"

docker buildx build \
  --platform "$PLATFORM" \
  --build-arg TRITON_VERSION="${TRITON_VERSION:-25.11}" \
  --build-arg TORCH_INDEX="$TORCH_INDEX" \
  -t aesedeu/triton-inference-custom:v0.1 \
  --progress=plain \
  --load \
  .
