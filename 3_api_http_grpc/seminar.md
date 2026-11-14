# Семинар 1.3. HTTP, gRPC и стриминг на практике

В этой практике запускаем три примера из этого каталога и смотрим, как выглядят HTTP, gRPC и стриминг «изнутри»:

- `3_1_http_grpc_comparison` — одна модель отвечает по HTTP (FastAPI) и по gRPC;
- `3_3_http_sse_stream` — сервер отдаёт поток событий по SSE;
- `3_6_vllm_fastapi` — шлюз FastAPI перед LLM-сервером и два чат-клиента к нему.

## Что понадобится

- macOS или Linux, Python-окружение из корня репозитория (`pyproject.toml`: fastapi, grpcio, sse-starlette, openai и др.).
- `curl` (есть в системе) и `grpcurl`: `brew install grpcurl` (Linux: скачать бинарник со страницы релизов grpcurl на GitHub).
- Интернет для шага 5: цены берутся из публичного API Coinbase.
- GPU не нужен. Для шага 7 нужна модель: vLLM с плагином vllm-metal на Mac с Apple Silicon (скрипт
  `8_inference_tools/vllm/run_vllm_mac.sh`, порт 8080, около 20 ГБ памяти).
- Три окна терминала.

## Подготовка

```bash
cd hse-llmops-course
uv sync                         # один раз: создаёт .venv
source .venv/bin/activate       # в каждом окне терминала

# порты 8080, 50051 и 8000 должны быть свободны (пустой вывод — свободно)
lsof -nP -iTCP:8080 -sTCP:LISTEN    # Linux: ss -ltnp | grep 8080
lsof -nP -iTCP:50051 -sTCP:LISTEN
lsof -nP -iTCP:8000 -sTCP:LISTEN
```

Порядок важен: демо 3.1 и шлюз 3.6 используют одни и те же порты. Перед шагом 6 остановите серверы из шагов 1–5.

---

## Шаг 1. HTTP-сервер на FastAPI

Запускаем HTTP-сервер из демо 3.1 и отправляем ему запрос через curl.

```bash
# терминал 1
cd 3_api_http_grpc/3_1_http_grpc_comparison
python http_server.py
```

```text
INFO:     Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)
...
INFO:     Application startup complete.
```

Предупреждение sklearn `InconsistentVersionWarning` при старте можно не замечать: на демо оно не влияет.

```bash
# терминал 2
cd 3_api_http_grpc/3_1_http_grpc_comparison
curl -X POST localhost:8080/classic \
  -H 'Content-Type: application/json' \
  -d '{"a": 1, "b": 2, "c": 3}'
```

```text
{"detail":2.4}
```

Теперь тот же запрос с флагом `-v`, чтобы увидеть сам HTTP:

```bash
curl -v -X POST localhost:8080/classic \
  -H 'Content-Type: application/json' \
  -d '{"a": 1, "b": 2, "c": 3}'
```

```text
> POST /classic HTTP/1.1
> Host: localhost:8080
> User-Agent: curl/8.7.1
> Accept: */*
> Content-Type: application/json
> Content-Length: 24
>
< HTTP/1.1 200 OK
< server: uvicorn
< content-length: 14
< content-type: application/json
<
{"detail":2.4}
```

Строки с `>` — запрос, с `<` — ответ. Видны все три части со слайда: стартовая строка, заголовки, тело после пустой строки. Сейчас в `http_server.py` вместо модели стоит формула `1 + 0.1·a + 0.2·b + 0.3·c`, поэтому ответ 2.4.

## Шаг 2. Swagger UI и ошибка 422

Открываем документацию, которую FastAPI построил сам, и отправляем неверный JSON.

```bash
open http://localhost:8080/docs      # Linux: xdg-open http://localhost:8080/docs

curl -X POST localhost:8080/classic \
  -H 'Content-Type: application/json' \
  -d '{"a": "x"}'
```

```text
{"detail":[{"type":"float_parsing","loc":["body","a"],"msg":"Input should be a valid number, unable to parse string as a number","input":"x"},{"type":"missing","loc":["body","b"],"msg":"Field required","input":{"a":"x"}},{"type":"missing","loc":["body","c"],"msg":"Field required","input":{"a":"x"}}]}
```

Код ответа — 422 Unprocessable Entity (видно с `curl -i`).

В Swagger видно ручку `POST /classic` и схему `IncomeData` с тремя числами; кнопка Try it out отправляет запрос прямо из браузера. Ошибку 422 мы не писали: её вернул Pydantic по типам из класса `IncomeData`, и в функцию такой запрос не попал.

## Шаг 3. Тот же вызов по gRPC

Запускаем gRPC-сервер и вызываем метод `Predict` через grpcurl.

```bash
# терминал 3
cd 3_api_http_grpc/3_1_http_grpc_comparison
python grpc_server.py
```

```text
gRPC server started on port 50051.
```

```bash
# терминал 2
grpcurl -plaintext -proto model.proto \
  -d '{"features": [1.13, 2.13, 3.13]}' \
  localhost:50051 ModelService/Predict
```

```text
{
  "prediction": 276.4495
}
```

В логе gRPC-сервера (терминал 3):

```text
[gRPC] Получен запрос с признаками: [1.1299999952316284, 2.130000114440918, 3.130000114440918]
[gRPC] Ответ: 276.44950733178564
```

Сколько байт занимает этот запрос в protobuf:

```bash
python -c "
import model_pb2
b = model_pb2.PredictRequest(features=[1.13, 2.13, 3.13]).SerializeToString()
print(len(b), b.hex(' '))"
```

```text
14 0a 0c d7 a3 90 3f ec 51 08 40 ec 51 48 40
```

Обычный curl здесь не поможет, gRPC работает по HTTP/2 с бинарными сообщениями, поэтому нужен grpcurl и файл `model.proto`. В логе видно, что `float` в protobuf — 32 бита: 1.13 приходит как 1.1299999952. В 14 байтах нет имён полей: `0a` — номер поля и тип, `0c` — длина (12 байт), дальше три числа по 4 байта. Ответ отличается от HTTP, потому что gRPC-сервер вызывает настоящую модель из `model.joblib`, а HTTP-сервер — формулу.

## Шаг 4. 5000 запросов: HTTP против gRPC

Оба сервера ещё работают. Запускаем нагрузочные скрипты: 5000 запросов, по 200 одновременно.

```bash
# терминал 2
python http_test.py
python grpc_test.py
```

```text
Successful requests: 5000/5000
All requests 5000 completed in 0.34 seconds.

⚡ Выполнено 5000 запросов за 0.64 секунд
📈 Среднее время на запрос: 0.13 мс
```

Цифры с MacBook автора, у вас будут другие.

Почему так: gRPC не выиграл. Модель лёгкая, сообщения крошечные, и время уходит на клиентские библиотеки Python, а не на формат. gRPC выбирают за строгий контракт и стримы, а скорость проявляется на больших сообщениях и высокой нагрузке между сервисами.

После шага остановите оба сервера: Ctrl+C в терминалах 1 и 3.

## Шаг 5. Поток событий по SSE

Запускаем SSE-сервер и читаем поток сначала «сырым» curl, потом Python-клиентом.

```bash
# терминал 1
cd 3_api_http_grpc/3_3_http_sse_stream
python server.py
```

```text
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

```bash
# терминал 2
curl -i -N localhost:8000/stream/BTC-USD
```

```text
HTTP/1.1 200 OK
cache-control: no-store
connection: keep-alive
x-accel-buffering: no
content-type: text/event-stream; charset=utf-8
transfer-encoding: chunked

event: price_update
data: {"symbol": "BTC-USD", "price": 74466.115, "timestamp": "2026-11-11T19:49:48.153324"}

event: price_update
data: {"symbol": "BTC-USD", "price": 74466.115, "timestamp": "2026-11-11T19:49:49.475331"}
```

Остановите curl (Ctrl+C) и запустите клиент:

```bash
cd 3_api_http_grpc/3_3_http_sse_stream
python client.py ETH-USD
```

```text
Connecting to price stream for ETH-USD...
Press Ctrl+C to stop
--------------------------------------------------
Symbol: ETH-USD
Price: $2085.57
Timestamp: 2026-11-11T19:50:02.476139
--------------------------------------------------
```

Это один HTTP-ответ, который не заканчивается. Тип `text/event-stream`, каждое событие — строки `event:` и `data:`, конец события — пустая строка. `-N` выключает буферизацию curl, иначе события придут пачкой. Если подождать 15 секунд без событий, придёт комментарий `: ping` — он держит соединение живым. Ровно так же LLM-сервер отдаёт токены, только вместо цены в `data` лежит кусочек текста.

После шага остановите сервер (Ctrl+C в терминале 1).

## Шаг 6. Шлюз FastAPI над LLM

Запускаем шлюз из демо 3.6 без модели и проверяем, как он обрабатывает ошибки.

Перед запуском порт 8000 (SSE-сервер) и порт 8080 (HTTP-сервер из шага 1) должны быть свободны: шлюз ищет LLM-сервер на `localhost:8080`.

```bash
# терминал 1
cd 3_api_http_grpc/3_6_vllm_fastapi
python main.py
```

```text
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
WARNING: ... LLM server http://localhost:8080 is not available yet: Connection error.
INFO: ... LLM server: http://localhost:8080 | model: ?
INFO:     Application startup complete.
```

```bash
# терминал 2
curl localhost:8000/api/healthcheck

# без токена
curl -X POST localhost:8000/api/response \
  -H "Content-Type: application/json" -d '{"message": "hi"}'

# пустое сообщение
curl -X POST localhost:8000/api/response -H "Authorization: Bearer qwe" \
  -H "Content-Type: application/json" -d '{"message": ""}'

# LLM-сервер не запущен
curl -i -X POST localhost:8000/api/response -H "Authorization: Bearer qwe" \
  -H "Content-Type: application/json" -d '{"message": "hi"}'
```

```text
{"health":"ready"}
{"detail":"Missing token"}
{"detail":[{"type":"string_too_short","loc":["body","message"],"msg":"String should have at least 1 character","input":"","ctx":{"min_length":1}}]}
HTTP/1.1 502 Bad Gateway
...
{"detail":"LLM server http://localhost:8080 is unavailable"}
```

Swagger шлюза: `open http://localhost:8000/api/docs` (Linux: `xdg-open`).

Шлюз сам проверяет токен (401) и данные (422), до модели такие запросы не доходят. Когда модель недоступна, клиент сразу получает понятный 502, а не ждёт таймаута. Ответ 502 приходит через секунду с лишним: клиент OpenAI внутри шлюза дважды повторяет запрос (`max_retries=2`).

В конце остановите шлюз (Ctrl+C).

## Шаг 7. Шлюз с настоящей моделью и чат-клиенты

Теперь подключаем к шлюзу настоящую модель и общаемся с ней через два консольных клиента из `3_6_vllm_fastapi`.
Клиенты ходят не в модель напрямую, а в шлюз. Шлюз проверяет токен клиента и пересылает запрос в LLM-сервер:

```text
stream_client.py ──► шлюз main.py :8000 (/api/stream, токен qwe) ──► vLLM :8080 (OpenAI API, свой ключ) ──► Qwen3.5-9B
```

Нужны три терминала: модель, шлюз, клиент. Модель — Qwen3.5-9B в 4 битах на Mac с Apple Silicon через vLLM и
плагин vllm-metal. Как один раз установить vllm-metal, написано в начале скрипта `8_inference_tools/vllm/run_vllm_mac.sh`.
Веса (около 6 ГБ) скачиваются при первом запуске в кэш Hugging Face `~/.cache/huggingface/hub`.

**Терминал 1 — модель.** У vLLM свой API-ключ, он лежит в `8_inference_tools/vllm/.env`:

```bash
cd hse-llmops-course
cp 8_inference_tools/vllm/.env.example 8_inference_tools/vllm/.env   # один раз; впишите VLLM_API_KEY
./8_inference_tools/vllm/run_vllm_mac.sh
```

Модель готова, когда в логе появилась строка про KV-cache, а `curl localhost:8080/health` отвечает без ошибки
(загрузка с диска занимает около минуты):

```text
(EngineCore pid=19123) INFO ... CPU KV cache size: 390,714 tokens, Maximum concurrency for 65,536 tokens per request: 5.96x
```

**Терминал 2 — шлюз.** В этой цепочке два разных ключа: `AUTH_TOKEN` (по умолчанию `qwe`) — его шлюз ждёт от своих
клиентов, `LLM_API_KEY` — с ним шлюз сам ходит в vLLM. `LLM_API_KEY` должен совпадать с `VLLM_API_KEY` из `.env`:

```bash
cd 3_api_http_grpc/3_6_vllm_fastapi
LLM_API_KEY=$(grep '^VLLM_API_KEY=' ../../8_inference_tools/vllm/.env | cut -d= -f2 | cut -d' ' -f1) python main.py
```

```text
INFO: ... [main.py] - LLM server: http://localhost:8080 | model: qwen3.5-9b
INFO:     Application startup complete.
```

Имя модели указывать не нужно: при старте шлюз спрашивает `GET /v1/models` и берёт первую модель из списка.
Если забыть `LLM_API_KEY`, шлюз пойдёт в vLLM с ключом по умолчанию `qwe` и получит отказ:

```text
WARNING: ... LLM server http://localhost:8080 is not available yet: Error code: 401 - {'error': 'Unauthorized'}
INFO: ... LLM server: http://localhost:8080 | model: ?
```

Проверка стрима через шлюз (в любом свободном терминале):

```bash
curl -N -X POST localhost:8000/api/stream \
  -H "Authorization: Bearer qwe" -H "Content-Type: application/json" \
  -d '{"message": "Привет"}'
```

```text
data: {"content": "", "reasoning_content": null, "finish_reason": null}
data: {"content": "Пр", "reasoning_content": null, "finish_reason": null}
...
data: [DONE]
```

**Терминал 3 — клиент `stream_client.py`.** Простой чат: каждый вопрос отправляется отдельно, без истории.
Рассуждения модели печатаются в блоке THINKING, ответ — в блоке ANSWER. Команды: `/thinking on`, `/thinking off`,
`/status`, выход — `q` или Ctrl+C.

```bash
cd 3_api_http_grpc/3_6_vllm_fastapi
python stream_client.py
```

```text
> Меня зовут Евгений. Ответь одним словом.
****** ANSWER ******
Привет, Евгений!
--- END ---
> Как меня зовут? Ответь одним коротким предложением.
****** ANSWER ******
Я не знаю вашего имени, так как у меня нет доступа к вашей личной информации.
--- END ---
```

Модель не помнит прошлый вопрос: каждый запрос к `/api/stream` содержит только одно сообщение. Это обычное
поведение LLM API — память диалога хранит не модель, а приложение.

С `/thinking on` клиент передаёт `enable_thinking: true`, и перед ответом появляется блок рассуждений:

```text
> /thinking on
Thinking включен
> Сколько будет 17*3? Ответь числом.
****** THINKING ******
Thinking Process:
1.  **Analyze the Request:** ...
```

Отмена генерации: задайте длинный вопрос (например, «Расскажи подробно про HTTP/2») и нажмите Ctrl+C посреди ответа.
В логе шлюза появится `client disconnected -> cancel generation`: шлюз закрывает соединение с vLLM, и модель перестаёт
генерировать — место в батче и KV-cache освобождается.

**Тот же терминал — клиент `stream_client_langgraph.py`.** Тот же чат, но с памятью диалога. Реплики хранятся в графе
LangGraph (одна вершина `chat`, память `MemorySaver`). Перед каждым вопросом клиент собирает историю переписки в поле
`prompt`, шлюз кладёт её в системное сообщение, и модель видит весь разговор.

```bash
python stream_client_langgraph.py
```

```text
> Меня зовут Евгений. Ответь одним словом.
****** ANSWER ******
Привет.
--- END ---
> Как меня зовут? Ответь одним коротким предложением.
****** ANSWER ******
Вас зовут Евгений.
--- END ---
```

Те же два вопроса — и теперь модель отвечает правильно. Память живёт, пока работает клиент: после выхода она теряется.
Цена памяти — длина промпта: с каждой репликой история растёт, и время до первого токена (TTFT) увеличивается.

Оба клиента берут настройки из переменных окружения: `GATEWAY_URL` (по умолчанию `http://localhost:8000/api`),
`AUTH_TOKEN` (`qwe`) и `MODEL_NAME` (если не задано, шлюз подставит свою модель).

В конце остановите клиент (`q`), шлюз и vLLM (Ctrl+C в их терминалах).

---

## Если что-то не работает

| Проблема | Что делать |
|---|---|
| `address already in use` при запуске сервера | Порт занят. Найдите процесс: `lsof -nP -iTCP:8000 -sTCP:LISTEN` и остановите его. SSE-сервер и шлюз можно перенести: `PORT=8001 python server.py` (клиенту — `SSE_URL=http://localhost:8001`), `PORT=8001 python main.py`. |
| Шлюз 3.6 на `/api/response` отвечает `{"detail":"Error code: 404 - {'detail': 'Not Found'}"}` вместо 502 | На порту 8080 работает HTTP-сервер из шага 1, и шлюз принимает его за LLM. Остановите его. |
| `ModuleNotFoundError: No module named 'fastapi'` (или `grpc`, `sse_starlette`) | Не активировано окружение: `source .venv/bin/activate` из корня репозитория, при необходимости `uv sync`. |
| SSE-поток пустой, в логе сервера `Error fetching price` | Нет интернета или Coinbase недоступен. Сервер пропускает такие секунды; если события так и не пришли, через 15 секунд всё равно придёт `: ping` — формат потока можно посмотреть на нём. |
| Клиент печатает `[ERROR]`, в логе шлюза `Error code: 401 - {'error': 'Unauthorized'}` и `model: ?` | Шлюз ходит в vLLM с неверным ключом. Перезапустите шлюз с `LLM_API_KEY`, равным `VLLM_API_KEY` из `8_inference_tools/vllm/.env` (шаг 7). |
| Клиент: `401 Client Error: Unauthorized` | Не совпал токен шлюза: клиент шлёт `AUTH_TOKEN` (по умолчанию `qwe`), шлюз ждёт `AUTH_TOKEN` из своих настроек. |
| `grpcurl: command not found` | `brew install grpcurl`. Без него вызовите gRPC из Python: `python grpc_test.py` или код со слайда «Protobuf». |
