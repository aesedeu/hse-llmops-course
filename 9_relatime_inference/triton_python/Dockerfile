# syntax=docker/dockerfile:1
FROM nvcr.io/nvidia/tritonserver:25.11-py3

WORKDIR /opt/triton_server

RUN --mount=type=cache,target=/root/.cache/pip \
    pip3 install torch torchvision --index-url https://download.pytorch.org/whl/cu130 && \
    pip3 install transformers

CMD tritonserver --model-repository=/models