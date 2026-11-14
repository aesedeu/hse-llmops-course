docker run --rm -it --name vllm-container \
    --runtime=nvidia --gpus=all \
    -v ~/.cache/huggingface:/root/.cache/huggingface \
    -p 80:8080 \
    --ipc=host \
    vllm/vllm-openai:v0.20.2 \
    cyankiwi/Qwen3.6-35B-A3B-AWQ-4bit \
    --api-key qwe \
    --reasoning-parser qwen3 \
    --port 8080 \
    --tensor-parallel-size 1 \
    --max-num-seqs 16 \
    --max-num-batched-tokens 192000 \
    --max-model-len 84000 \
    --gpu-memory-utilization 0.9 \
    --enable-prefix-caching \
    --language-model-only \
    --trust-remote-code
