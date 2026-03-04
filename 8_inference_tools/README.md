# vLLM

```bash
# Запуск небольшой LLM
uv run python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen3-1.7B \
    --port 8080 \
    --tensor-parallel-size 1 \
    --max-num-seqs 1 \
    --max-num-batched-tokens 4096 \
    --max-model-len 4096 \
    --reasoning-parser deepseek_r1 \
    --trust-remote-code

# С ризонингом
uv run python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen3-1.7B \
    --port 8080 \
    --tensor-parallel-size 1 \
    --max-num-seqs 1 \
    --max-num-batched-tokens 4096 \
    --max-model-len 4096 \
    --reasoning-parser deepseek_r1 \
    --speculative_config '{"model": "Qwen/Qwen3-0.6B", "num_speculative_tokens": 5}' \
    --trust-remote-code

# vllm
curl -X POST http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Qwen/Qwen3-1.7B",
    "messages": [{"role": "user", "content": "Hello"}],
    "max_tokens": 256,
    "temperature": 0.7,
    "enable_thinking": false
  }'

curl -X POST http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Qwen/Qwen3-1.7B",
    "messages": [{"role": "user", "content": "Hello"}],
    "max_tokens": 256,
    "extra_body": {"chat_template_kwargs": {"enable_thinking": false}},
    "temperature": 0.7
  }'
```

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

## BERT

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
- переносим .plan-модель в models

# Мониторинг
- Перенаправляем порты 3000 и 9090
- Создаем подключение к прометеусу
- Создаем дашборд для triton 23813 + тот что в проекте
- нагрузка
```bash
uv run locust -f locustfile.py --host=http://localhost:8000

dynamic_batching {
  max_queue_delay_microseconds: 50000
  preferred_batch_size: [32, 64, 128]
}
```