#!/bin/sh
docker run \
	--gpus '"device=0"' \
	--name nginx-balancer \
	--network triton-net \
	-p 80:80 \
	-v ./nginx.conf:/etc/nginx/nginx.conf \
	-d \
	nginx:1.25
