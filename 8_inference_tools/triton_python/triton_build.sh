#!/bin/sh
docker buildx build \
  --platform linux/amd64 \
  -t aesedeu/triton-inference-custom:v0.1 \
  --progress=plain \
  .