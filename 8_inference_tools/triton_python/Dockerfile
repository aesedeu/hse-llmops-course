# syntax=docker/dockerfile:1
# Triton Inference Server (с марта 2025 — NVIDIA Dynamo-Triton) + зависимости для python-бэкенда.
# 25.11: Triton 2.63, CUDA 13.0, TensorRT 10.14, Python 3.12.
# Версия образа tritonserver должна совпадать с образом tensorrt в docker-compose.yaml:
# .plan, собранный одной версией TensorRT, не загрузится в другой.
ARG TRITON_VERSION=25.11
FROM nvcr.io/nvidia/tritonserver:${TRITON_VERSION}-py3

WORKDIR /opt/triton_server

# Колёса PyTorch: cu130 — под CUDA 13.0 (как в 25.11; для 26.xx можно cu134);
# cpu — для запуска без NVIDIA (Mac/arm64), triton_build.sh выбирает сам
ARG TORCH_INDEX=https://download.pytorch.org/whl/cu130
RUN --mount=type=cache,target=/root/.cache/pip \
    pip3 install torch torchvision --index-url ${TORCH_INDEX} && \
    pip3 install "numpy<2" "pyarrow<21" transformers==4.57.3 flagembedding==1.3.5 sentence-transformers==5.2.0
# numpy<2 (и совместимый с ним pyarrow<21 для datasets): пакет tritonserver в образе требует numpy 1.x; обновление до 2.x оставляет два dist-info,
# и transformers падает с "Unable to compare versions for numpy"

CMD ["tritonserver", "--model-repository=/models"]
