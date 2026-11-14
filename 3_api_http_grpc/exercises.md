# Упражнения к лекции 1.3. HTTP, gRPC и API

Шесть коротких упражнений, всего 30–40 минут. Упражнения 1 и 4 решаются на бумаге или в редакторе, остальные — в терминале.
GPU не нужен. Окружение из корня репозитория:

```bash
cd hse-llmops-course
uv sync
source .venv/bin/activate
```

---

## Упражнение 1. Коды ответа и повторы

Клиент LLM-сервиса получил такие ответы. Для каждого решите: повторять запрос или нет, и если да, то как.

1. `200 OK` на `POST /v1/chat/completions`
2. `422 Unprocessable Entity` — в теле не хватает поля `message`
3. `401 Unauthorized`
4. `429 Too Many Requests` с заголовком `Retry-After: 5`
5. `503 Service Unavailable`
6. Обрыв соединения после того, как в стриме уже пришли первые токены

Дополнительный вопрос: какие из запросов `GET /v1/models`, `POST /v1/chat/completions`, `DELETE /files/42` идемпотентны?

**Что сдать:** таблицу «код → повторять? → почему».

<details>
<summary>Решение</summary>

| Ответ | Повторять? | Почему |
|---|---|---|
| 200 | нет | запрос выполнен |
| 422 | нет | ошибка в самом запросе, повтор даст тот же 422; нужно исправить тело |
| 401 | нет | нет или неверный токен; сначала добавить правильный токен |
| 429 | да, через 5 секунд | сервер перегружен и сам сказал, сколько ждать (`Retry-After`) |
| 503 | да, с паузой, которая растёт: например 1 с, 2 с, 4 с | сервер временно недоступен |
| обрыв посреди стрима | нет, автоматически не повторять | пользователь уже видел часть ответа; повтор — это новая генерация и второй счёт. Лучше показать ошибку и дать пользователю нажать «повторить» |

Идемпотентны `GET /v1/models` и `DELETE /files/42`: повтор даёт тот же результат (второй DELETE ничего не изменит). `POST /v1/chat/completions` не идемпотентен: каждый вызов — новая генерация.
</details>

---

## Упражнение 2. FastAPI и Pydantic: что вернёт сервер

Запустите HTTP-сервер из демо 3.1:

```bash
cd 3_api_http_grpc/3_1_http_grpc_comparison
python http_server.py            # порт 8080
```

Ручка `POST /classic` сейчас считает `1 + 0.1·a + 0.2·b + 0.3·c`. Сначала **на бумаге** предскажите код ответа и тело для каждого запроса, потом проверьте curl'ом:

```bash
H='Content-Type: application/json'
curl -s -w "  [%{http_code}]\n" -X POST localhost:8080/classic -H "$H" -d '{"a": 10, "b": 0, "c": 0}'
curl -s -w "  [%{http_code}]\n" -X POST localhost:8080/classic -H "$H" -d '{"a": 1, "b": 2}'
curl -s -w "  [%{http_code}]\n" -X POST localhost:8080/classic -H "$H" -d '{"a": "1", "b": 2, "c": 3}'
curl -s -w "  [%{http_code}]\n" -X POST localhost:8080/classic -H "$H" -d '[1, 2, 3]'
curl -s -w "  [%{http_code}]\n" localhost:8080/classic
```

**Что сдать:** пять предсказаний и пять реальных ответов. Объясните, почему строка `"1"` в третьем запросе не вызвала ошибку и откуда взялся код в последнем запросе.

<details>
<summary>Решение</summary>

```text
{"detail":2.0}  [200]
{"detail":[{"type":"missing","loc":["body","c"],"msg":"Field required","input":{"a":1,"b":2}}]}  [422]
{"detail":2.4}  [200]
{"detail":[{"type":"model_attributes_type","loc":["body"],"msg":"Input should be a valid dictionary or object to extract fields from","input":[1,2,3]}]}  [422]
{"detail":"Method Not Allowed"}  [405]
```

1. `1 + 0.1·10 = 2.0`.
2. Нет поля `c` — Pydantic вернул 422 и указал, какого поля не хватает (`loc: body → c`).
3. Pydantic по умолчанию работает в мягком режиме: строку `"1"`, которая выглядит как число, он превращает в `1.0`. Поэтому ответ такой же, как для `{"a": 1, "b": 2, "c": 3}`: 2.4. Строку `"x"` он превратить не сможет и вернёт 422.
4. Ожидается объект с полями, а пришёл список — 422.
5. curl без `-X POST` и без `-d` отправляет `GET`, а ручка объявлена как `@app.post`. FastAPI отвечает 405 Method Not Allowed.

Остановите сервер (Ctrl+C), он понадобится свободным в упражнении 5.
</details>

---

## Упражнение 3. Сколько байт в protobuf

Контракт из `3_1_http_grpc_comparison/model.proto`:

```proto
message PredictRequest  { repeated float features = 1; }
message PredictResponse { float prediction = 1; }
```

В protobuf список чисел `features` кодируется так: 1 байт — номер поля и тип, 1 байт — длина данных, дальше по 4 байта на каждое `float`.

1. Посчитайте на бумаге размер `PredictRequest(features=[1, 2, 3, 4, 5])`.
2. Сколько байт займёт тот же список в компактном JSON `{"features":[1,2,3,4,5]}`?
3. Сколько байт займёт `PredictRequest(features=[])`? Почему?
4. Сервер вернул `PredictResponse(prediction=2.4)`. Какое число увидит клиент на Python?

Проверьте ответы:

```bash
cd 3_api_http_grpc/3_1_http_grpc_comparison
python -c "
import model_pb2
for f in ([1, 2, 3, 4, 5], []):
    b = model_pb2.PredictRequest(features=f).SerializeToString()
    print(f, len(b), b.hex(' '))
print(model_pb2.PredictResponse(prediction=2.4).prediction)"
```

**Что сдать:** четыре ответа с расчётом.

<details>
<summary>Решение</summary>

```text
[1, 2, 3, 4, 5] 22 0a 14 00 00 80 3f 00 00 00 40 00 00 40 40 00 00 80 40 00 00 a0 40
[] 0
2.4000000953674316
```

1. `1 + 1 + 5·4 = 22` байта. `0a` — поле 1, тип «данные с длиной»; `14` — это 20 в шестнадцатеричной записи, длина данных; дальше пять чисел по 4 байта.
2. `{"features":[1,2,3,4,5]}` — 24 символа, 24 байта. Здесь JSON почти не проигрывает, потому что числа короткие. Для чисел вроде 1.13 или 0.123456 текст становится длиннее, а protobuf так и тратит 4 байта на число.
3. 0 байт. Пустые и нулевые значения по умолчанию protobuf не передаёт: нет данных — нет байтов.
4. `2.4000000953674316`. `float` в protobuf — 32 бита, число 2.4 в нём хранится приблизительно. Нужна точность — используйте `double`.
</details>

---

## Упражнение 4. Разобрать SSE-поток токенов

LLM-сервер в режиме `stream: true` прислал такой поток. Сохраните его в файл `stream.txt` (в конце — пустая строка):

```text
data: {"choices":[{"index":0,"delta":{"role":"assistant","content":""}}]}

data: {"choices":[{"index":0,"delta":{"content":"При"}}]}

: ping

data: {"choices":[{"index":0,"delta":{"content":"вет!"}}]}

data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}

data: [DONE]

```

1. Какой текст увидит пользователь? Чему равен `finish_reason`?
2. Что такое строка `: ping` и что с ней делать клиенту?
3. Что случится, если вызывать `json.loads` для каждой строки, которая начинается с `data: `?
4. Напишите `parse_sse.py`, который читает `stream.txt` и печатает итоговый текст и `finish_reason`.

**Что сдать:** ответы на вопросы 1–3 и код.

<details>
<summary>Решение</summary>

1. «Привет!»: пустая строка + «При» + «вет!». `finish_reason` = `stop`, модель закончила сама.
2. Это комментарий SSE: строка начинается с двоеточия. Сервер шлёт его, чтобы прокси не закрыл долгое соединение. Клиент его пропускает.
3. На последней строке будет `json.decoder.JSONDecodeError`: `[DONE]` — не JSON, а знак конца потока. Его надо проверять до разбора.

```python
import json

text = ""
finish = None
with open("stream.txt", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line.startswith("data: "):
            continue                  # пустые строки и комментарии ": ping"
        payload = line[len("data: "):]
        if payload == "[DONE]":
            break                     # конец потока, это не JSON
        choice = json.loads(payload)["choices"][0]
        text += choice["delta"].get("content") or ""
        finish = choice.get("finish_reason") or finish

print("Ответ:", text)
print("finish_reason:", finish)
```

```text
Ответ: Привет!
finish_reason: stop
```
</details>

---

## Упражнение 5. Шлюз 3.6 без модели

Запустите шлюз из демо 3.6. LLM-сервер запускать не нужно. Порты 8000 и 8080 должны быть свободны.

```bash
cd 3_api_http_grpc/3_6_vllm_fastapi
python main.py
```

Напишите три запроса к `POST localhost:8000/api/response`, которые вернут коды **401**, **422** и **502**. Токен шлюза по умолчанию — `qwe` (`AUTH_TOKEN` в `core/config.py`).

Ответьте на вопросы:

1. Почему 401 и 422 приходят мгновенно, а 502 — только через секунду с лишним? Подсказка: посмотрите, как создаётся `llm = AsyncOpenAI(...)` в `main.py`.
2. Что написано в логе шлюза при старте про модель и почему?

**Что сдать:** три команды, их вывод и ответы на вопросы.

<details>
<summary>Решение</summary>

```bash
H='Content-Type: application/json'
# 401: нет заголовка Authorization
curl -s -w "  [%{http_code}]\n" -X POST localhost:8000/api/response -H "$H" -d '{"message": "hi"}'
# 422: пустое сообщение, в GenerationRequest стоит Field(min_length=1)
curl -s -w "  [%{http_code}]\n" -X POST localhost:8000/api/response -H "$H" \
  -H "Authorization: Bearer qwe" -d '{"message": ""}'
# 502: токен и тело правильные, но LLM-сервера на :8080 нет
curl -s -w "  [%{http_code}] %{time_total} c\n" -X POST localhost:8000/api/response -H "$H" \
  -H "Authorization: Bearer qwe" -d '{"message": "hi"}'
```

```text
{"detail":"Missing token"}  [401]
{"detail":[{"type":"string_too_short","loc":["body","message"],"msg":"String should have at least 1 character","input":"","ctx":{"min_length":1}}]}  [422]
{"detail":"LLM server http://localhost:8080 is unavailable"}  [502] 1.361046 c
```

С токеном `Bearer wrong` будет `{"detail":"Invalid token"}`, тоже 401.

1. 401 и 422 шлюз возвращает сам, до обращения к модели. Для 502 он пытается достучаться до LLM-сервера, а клиент создан с `max_retries=2`: SDK делает ещё две попытки с паузами и только потом сдаётся. Шлюз превращает эту ошибку соединения в 502.
2. `LLM server http://localhost:8080 is not available yet: Connection error.` и `model: ?`. При старте шлюз спрашивает `GET /v1/models`, чтобы узнать имя модели, а сервера нет, поэтому имя модели неизвестно.
</details>

---

## Упражнение 6. Блокирующий вызов в async def

Создайте в любой папке файл `slow.py`:

```python
import asyncio
import time

from fastapi import FastAPI

app = FastAPI()


@app.get("/bad")
async def bad():
    time.sleep(3)          # синхронный сон внутри async def
    return {"ok": "bad"}


@app.get("/good")
async def good():
    await asyncio.sleep(3)  # асинхронный сон
    return {"ok": "good"}


@app.get("/sync")
def sync():
    time.sleep(3)          # обычный def
    return {"ok": "sync"}


@app.get("/health")
async def health():
    return {"health": "ready"}
```

`time.sleep(3)` изображает долгий вызов синхронного клиента к LLM.

Сначала **предскажите**, сколько будет ждать `/health`, если в этот момент выполняется `/bad`, `/good` или `/sync`. Потом проверьте:

```bash
uvicorn slow:app --port 8001

# во втором терминале
for ep in bad good sync; do
  echo "== $ep"
  curl -s -o /dev/null localhost:8001/$ep &
  sleep 0.5
  curl -s -w "  health за %{time_total} с\n" localhost:8001/health
  wait
done
```

**Что сдать:** предсказание, реальный вывод и объяснение. Как исправить `/bad`, если библиотека бывает только синхронной?

<details>
<summary>Решение</summary>

```text
== bad
{"health":"ready"}  health за 2.495624 с
== good
{"health":"ready"}  health за 0.001202 с
== sync
{"health":"ready"}  health за 0.001708 с
```

- `/bad`: все `async def` обслуживает один цикл событий. `time.sleep` его блокирует, и `/health` ждёт, пока закончится сон: около 2,5 секунды (3 секунды минус наши 0,5).
- `/good`: `await asyncio.sleep` отдаёт управление циклу событий, `/health` отвечает сразу.
- `/sync`: функция объявлена через обычный `def`, FastAPI запускает её в отдельном потоке, цикл событий свободен.

Два одновременных запроса к `/bad` выполнятся за 6 секунд (один за другим), два запроса к `/good` — за 3 секунды.

Исправление: заменить синхронную библиотеку асинхронной (`AsyncOpenAI`, `httpx.AsyncClient`) и писать `await`, как в шлюзе 3.6. Если асинхронной версии нет — объявить ручку через обычный `def`, как `/sync`.
</details>
