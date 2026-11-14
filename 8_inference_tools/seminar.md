# Семинар 2.3. vLLM на Mac и коротко Triton

В этой практике запускаем vLLM на ноутбуке с Apple Silicon: старт сервера, curl-запросы, стриминг, рассуждения,
вызов инструмента, метрики. В конце коротко смотрим на Triton: репозиторий моделей, `config.pbtxt` и средний
размер батча по метрикам. Что понадобится — в таблице ниже.

## Что понадобится

| Что | Зачем |
|---|---|
| Mac на Apple Silicon (M1 и новее), macOS 15+, от 16 ГБ памяти (проверено на M4 Pro 48 ГБ) | vLLM считает на видеоядре Mac через плагин vllm-metal |
| Окружение `~/.venv-vllm-metal` (vLLM 0.32 + vllm-metal) | ставится один раз скриптом `install.sh` |
| Веса `lmstudio-community/Qwen3.5-9B-MLX-4bit`, около 6 ГБ | скачаются при первом запуске; интернет нужен только для этого |
| `vllm/run_vllm_mac.sh`, `vllm/.env.example` | скрипт запуска и шаблон ключа |
| `triton_python/` и Docker Desktop с собранным образом Triton | только для шага 6; если Docker нет — разбираем по файлам и выводу ниже |

Видеокарта NVIDIA не нужна. Шаг с TensorRT требует NVIDIA, на Mac его не запускаем.

### Подготовка

```bash
# 1) один раз: vLLM + vllm-metal в отдельное окружение ~/.venv-vllm-metal
curl -fsSL https://raw.githubusercontent.com/vllm-project/vllm-metal/main/install.sh | bash -s -- --stable

# 2) ключ API
cd 8_inference_tools/vllm
cp .env.example .env
openssl rand -hex 24          # вставьте результат в .env: VLLM_API_KEY=...

# 3) пробный запуск, чтобы заранее скачать веса (~6 ГБ); после старта — Ctrl-C
./run_vllm_mac.sh
```

Закройте Docker Desktop и тяжёлые приложения, если памяти 16–24 ГБ. Для Triton (шаг 6) образ соберите заранее:
`cd 8_inference_tools/triton_python && bash triton_build.sh` — базовый образ около 13 ГБ.

---

## Шаг 1. Запускаем vLLM

Поднимаем сервер с моделью Qwen3.5-9B в 4 битах на порту 8080.

```bash
cd 8_inference_tools/vllm
./run_vllm_mac.sh
# на Mac с 16 ГБ: MAX_MODEL_LEN=8192 MAX_BATCHED_TOKENS=2048 ./run_vllm_mac.sh
```

Что увидим в логе (Mac 48 ГБ):

```
Set Metal wired_limit to 37.4 GB
...
KV cache size: 390,714 tokens
Maximum concurrency for 65,536 tokens per request: 5.96x
```

Во втором терминале проверяем, что сервер готов:

```bash
curl -s -o /dev/null -w "%{http_code}\n" localhost:8080/health
# 200
```

Откройте скрипт и найдите флаги из лекции: `--max-model-len 65536`, `--gpu-memory-utilization 0.5`,
`--max-num-seqs 8`. Строка про KV cache — главная в логе: под кэш помещается 390 714 токенов, это примерно
6 запросов полной длины 65 536 токенов одновременно (390 714 / 65 536 ≈ 5,96). По умолчанию vLLM взял бы 0.92
памяти, и Mac ушёл бы в своп, поэтому в скрипте стоит 0.5.

## Шаг 2. Ключ и первый запрос

Проверяем, что без ключа сервер не отвечает, и задаём первый вопрос.

```bash
cd 8_inference_tools/vllm
set -a; . ./.env; set +a                  # VLLM_API_KEY в окружение
URL=http://localhost:8080

curl -s -o /dev/null -w "%{http_code}\n" $URL/v1/models
curl -s $URL/v1/models -H "Authorization: Bearer $VLLM_API_KEY"

curl -s $URL/v1/chat/completions \
  -H "Authorization: Bearer $VLLM_API_KEY" -H "Content-Type: application/json" \
  -d '{"model": "qwen3.5-9b",
       "messages": [{"role": "user", "content": "Столица Чехии? Одним словом."}]}'
```

Что увидим:

```
401
{"object": "list", "data": [{"id": "qwen3.5-9b", ..., "max_model_len": 65536, ...}]}
... "message": {"role": "assistant", "content": "Прага.", "reasoning": null, ...}, "finish_reason": "stop" ...
```

Почему так. Без заголовка `Authorization` — код 401. Имя `qwen3.5-9b` задано флагом `--served-model-name`,
его и пишем в поле `model`. `reasoning: null` — рассуждения по умолчанию выключены, ответ короткий и быстрый.
Это тот же формат, что у OpenAI: любой клиент под OpenAI работает после замены адреса и ключа.

## Шаг 3. Стриминг

Получаем ответ по кусочкам, как в чат-интерфейсе.

```bash
A="Authorization: Bearer $VLLM_API_KEY"
J="Content-Type: application/json"

curl -N -s $URL/v1/chat/completions -H "$A" -H "$J" \
  -d '{"model": "qwen3.5-9b", "stream": true,
       "messages": [{"role": "user", "content": "Три предложения про KV-cache"}]}'
```

Что увидим (служебные поля сокращены):

```
data: {"object":"chat.completion.chunk", ... "choices":[{"index":0,"delta":{"content":"KV"}, ...}]}
data: {"object":"chat.completion.chunk", ... "choices":[{"index":0,"delta":{"content":"-cache"}, ...}]}
...
data: [DONE]
```

Это Server-Sent Events: каждая строка `data:` несёт кусочек ответа в поле `delta.content`,
поток заканчивается строкой `data: [DONE]`. Флаг `-N` выключает буферизацию curl, иначе текст придёт разом.
Пользователь видит первые слова сразу — время до первого токена важнее общего времени ответа.

## Шаг 4. Рассуждения и вызов инструмента

Включаем рассуждения на один запрос, затем просим модель вызвать функцию.

```bash
# рассуждения только для этого запроса
curl -s $URL/v1/chat/completions -H "$A" -H "$J" \
  -d '{"model": "qwen3.5-9b",
       "messages": [{"role": "user", "content": "17 * 23? Проверь себя"}],
       "chat_template_kwargs": {"enable_thinking": true}}'
```

Что увидим: мысли модели в `choices[0].message.reasoning`, итоговый ответ (391) — в `content`.
В проверочном запуске рассуждения заняли 1056 токенов, поэтому ответ идёт заметно дольше.

```bash
# tool calling
curl -s $URL/v1/chat/completions -H "$A" -H "$J" -d '{
  "model": "qwen3.5-9b",
  "messages": [{"role": "user", "content": "Посчитай платёж по кредиту 150000 на 24 месяца"}],
  "tools": [{"type": "function", "function": {
    "name": "loan_payment",
    "description": "Monthly annuity payment",
    "parameters": {"type": "object",
      "properties": {"amount": {"type": "number"}, "months": {"type": "integer"}},
      "required": ["amount", "months"]}}}]}'
```

Что увидим:

```
... "tool_calls": [{"type": "function", "function": {"name": "loan_payment",
      "arguments": "{\"amount\": 150000, \"months\": 24}"}}] ... "finish_reason": "tool_calls" ...
```

Почему так. `enable_thinking` работает только внутри `chat_template_kwargs`, на верхнем уровне тела запроса
он игнорируется. Мысли попадают в отдельное поле благодаря флагу `--reasoning-parser qwen3`. Вызов инструмента
приходит структурой, а не текстом, благодаря `--enable-auto-tool-choice` и `--tool-call-parser qwen3_coder`.
Модель функцию не выполняет: её выполняет ваш код и возвращает результат следующим сообщением.

## Шаг 5. Метрики и открытые эндпоинты

Смотрим, что vLLM отдаёт для мониторинга, и проверяем, какие пути не закрыты ключом.

```bash
curl -s $URL/metrics | grep -E "^vllm:(num_requests_running|num_requests_waiting|kv_cache_usage_perc)"

# тот же инференс без ключа
curl -s $URL/invocations -H "$J" \
  -d '{"model": "qwen3.5-9b", "messages": [{"role": "user", "content": "Столица Чехии? Одним словом."}]}'
```

Что увидим: три строки метрик вида `vllm:num_requests_running{...} 0.0` (сколько запросов сейчас генерируется,
сколько ждёт в очереди, какая доля KV-cache занята), а второй запрос вернёт ответ модели без всякого ключа.

Пока идёт стриминг из шага 3, `num_requests_running` становится 1. Если `num_requests_waiting`
растёт, а `kv_cache_usage_perc` близок к 1, памяти под кэш не хватает. `--api-key` защищает только пути `/v1`,
`/v2`, `/inference`, `/cohere`. `/invocations`, `/metrics` и `/health` ключ не проверяют. Если к модели не должны
ходить из сети, запускайте `HOST=127.0.0.1 ./run_vllm_mac.sh`.

## Шаг 6. Triton коротко

Смотрим, как Triton описывает модели и как увидеть работу dynamic batching.

```bash
cd 8_inference_tools/triton_python
ls models/*                        # embedder/ reranker/ (python), bert_model/ (onnxruntime)
cat models/bert_model/config.pbtxt
```

Посмотрите в конфиге: `platform: "onnxruntime_onnx"`, `max_batch_size: 512`, блок `dynamic_batching`
(ждать до 50 мс, предпочитать батчи 32, 64, 128) и `kind: KIND_AUTO` — модель встанет на GPU, если он есть, иначе на CPU.

Если Docker запущен и образ собран заранее:

```bash
bash triton_run_custom.sh          # контейнер triton-0, порты 8000 (HTTP), 8001 (gRPC), 8002 (метрики)
docker logs triton-0 2>&1 | grep -E "READY|UNAVAILABLE"
sh test_curl/curl_triton.sh 2>/dev/null | cut -c1-200
curl -s localhost:8002/metrics | grep -E "^nv_inference_(count|exec_count)"
```

Что увидим (проверено на M4 Pro, CPU):

```
| embedder   | 1 | READY
| reranker   | 1 | READY
| bert_model | 1 | UNAVAILABLE: ...        # нет model.onnx — это нормально, его делает ноутбук
{"model_name":"reranker", ... "outputs":[{"name":"scores", ... "data":[0.99..,0.99..]}]}     # score ≈ 0,995
{"model_name":"embedder", ... "outputs":[{"name":"embeddings", ... "shape":[2,1024], ...
```

Под нагрузкой Locust на ONNX-модель Triton на Mac обработал 185 запросов за 19 прогонов модели:
`nv_inference_count / nv_inference_exec_count` = 185 / 19 ≈ 9,7, ошибок 0.

Отношение двух счётчиков — средний размер батча: Triton склеивал почти по десять запросов в один
прогон. У embedder и reranker `max_batch_size: 0`, поэтому они ничего не склеивают — батч там задаёт сам клиент
списком текстов. Если Docker не запущен, разберите конфиг и эти цифры, а запустить Triton можно позже по командам
этого шага. Если будете запускать `app.py` рядом с vLLM, порт 8080 занят: `APP_PORT=8090 python app.py`.

---

## Если что-то не работает

| Проблема | Что делать |
|---|---|
| `Не найдено окружение ~/.venv-vllm-metal` | установить vllm-metal командой из подготовки |
| `задайте VLLM_API_KEY` при запуске или 401 с ключом | проверить `.env`; во втором терминале выполнить `set -a; . ./.env; set +a` в каталоге `vllm/` |
| Mac уходит в своп, генерация замирает, ошибка про KV cache при старте | `MAX_MODEL_LEN=8192 MAX_BATCHED_TOKENS=2048 ./run_vllm_mac.sh`, закрыть Docker; крайний вариант — модель 4B: `MODEL=mlx-community/Qwen3.5-4B-MLX-4bit SERVED_NAME=qwen3.5-4b` |
| Порт 8080 занят (`address already in use`) | `lsof -nP -iTCP:8080 -sTCP:LISTEN`, остановить процесс или запустить с `PORT=8081` |
| Вместо `tool_calls` пришёл текст или мысли смешались с ответом | запускать именно `run_vllm_mac.sh`: нужны `--enable-auto-tool-choice`, `--tool-call-parser qwen3_coder`, `--reasoning-parser qwen3` |
| Triton: порты 8000–8002 заняты | `HTTP_PORT=18000 GRPC_PORT=18001 METRICS_PORT=18002 bash triton_run_custom.sh` и те же порты в curl |
