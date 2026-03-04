#!/bin/sh
docker run \
	--gpus '"device=0"' \
	--name triton-0 \
	--network triton-net \
	--shm_size=10gb \
	-p 8000:8000 \
	-p 8001:8001 \
	-p 8002:8002 \
	-v ./models:/models \
	-d \
	aesedeu/triton-inference-custom:v0.1
