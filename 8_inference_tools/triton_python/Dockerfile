# syntax=docker/dockerfile:1
FROM nvcr.io/nvidia/tritonserver:25.11-py3

WORKDIR /opt/triton_server

RUN --mount=type=cache,target=/root/.cache/pip \
    pip3 install torch torchvision --index-url https://download.pytorch.org/whl/cu130 && \
    pip3 install transformers==4.57.3 flagembedding==1.3.5 sentence-transformers==5.2.0

CMD tritonserver --model-repository=/models