#!/bin/sh
docker run \
	--gpus '"device=MIG-8e5a324d-ffb7-5211-a72c-5b68f1e39ce7"' \
	--name triton-0 \
	--network triton-net \
	-p 8000 \
	-p 8001 \
	-p 8002 \
	-v ./models:/models \
	-d \
	wb/triton-inference-custom:v0.1
