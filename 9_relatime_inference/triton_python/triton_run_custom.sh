#!/bin/sh
docker run \
	--gpus '"device=0"' \
	--name triton \
	--network triton-net \
	-p 8000 \
	-p 8001 \
	-p 8002 \
	-v ./models:/models \
	-d \
	wb/triton-inference-custom:v0.1
