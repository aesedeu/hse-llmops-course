# Подготовка GPU ВМ
```bash
sudo apt-get update
curl -sSL https://get.docker.com | sh
sudo usermod -aG docker $USER
sudo chmod 666 /var/run/docker.sock

sudo apt update
sudo apt install -y nvidia-container-toolkit
sudo systemctl restart docker

echo '{
  "default-runtime": "nvidia",
  "runtimes": {
    "nvidia": {
      "path": "nvidia-container-runtime",
      "runtimeArgs": []
    }
  }
}' | sudo tee /etc/docker/daemon.json > /dev/null
sudo systemctl restart docker

# проверки
docker info | grep -i runtime
docker run --gpus all nvidia/cuda:12.2.0-base-ubuntu22.04 nvidia-smi

# остановить сервисы (опционально)
sudo systemctl stop nvsm

# запустить MIG (опционально)
sudo nvidia-smi -i 0 -mig 1
sudo nvidia-smi mig -cgi 19,19,19,19,19,19,19 -C

curl -LsSf https://astral.sh/uv/install.sh | sh
source $HOME/.local/bin/env

uv sync
```

# Triton

```bash
bash triton_build.sh
# bash nginx_run.sh
bash triton_run_custom.sh
```

- Дергаем curl'ом

# API

Зпускаем `app.py`

# python backend

Предустановленные модели лежат в `./models`

# onnx backend

1. Создаем модель в блокноте
2. Конвертируем ее в onnx
3. Кладем в ./models/bert_model/1

# tensorrt backend

- Создаем дополнительные модели в блокноте, помещаем их в models
- Останавливаем тритон, запускаем проект docker compose
- заходим в tensorrt:
```bash
docker exec -it trtexec_container bash

trtexec \
  --onnx=model.onnx \
  --saveEngine=model.plan \
  --minShapes=input_ids:1x8,attention_mask:1x8,token_type_ids:1x8 \
  --optShapes=input_ids:8x128,attention_mask:8x128,token_type_ids:8x128 \
  --maxShapes=input_ids:16x512,attention_mask:16x512,token_type_ids:16x512 \
  --fp16 \
  --useSpinWait \
  --outputIOFormats=fp16:chw \
  --inputIOFormats=fp16:chw

trtexec --loadEngine=model.plan --dumpLayerInfo
```
- переносим .plan-модель в models (директория ./bert_model_trt)

# Мониторинг
- Перенаправляем порты 3000 и 9090
- Создаем подключение к прометеусу
- Создаем дашборд для triton 23813 + тот что в проекте
- нагрузка
```bash
uv run locust -f locustfile.py --host=http://localhost:8000
```