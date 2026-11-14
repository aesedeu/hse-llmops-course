# Упражнения 2.3. Инференс-движки

Шесть заданий по 5–8 минут, всего 35–40 минут. Видеокарта не нужна. Упражнения 1–4 решаются на бумаге,
5 и 6 — в терминале (Python 3 из окружения курса). Если у вас запущен vLLM из семинара, ответы к упражнениям 1 и 2
можно проверить на нём.

Данные из проверенного запуска, на которые опираются задания: vLLM 0.32 + vllm-metal на MacBook M4 Pro 48 ГБ,
модель Qwen3.5-9B MLX 4-bit, порт 8080, имя модели в API `qwen3.5-9b`, `--max-model-len 65536`, `--max-num-seqs 8`.

---

## Упражнение 1. Найдите ошибки в curl-запросе

Студент хочет получить ответ с рассуждениями от vLLM из семинара и запускает:

```bash
curl -s http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model": "Qwen3.5-9B",
       "enable_thinking": true,
       "messages": [{"role": "user", "content": "17 * 23? Проверь себя"}]}'
```

Ответьте:
1. Какие три ошибки в запросе? Что вернёт сервер?
2. Как выглядит исправленный запрос?
3. Студент пишет: «Ключ мешает, буду слать запросы на `/invocations`, там он не нужен». Что не так с этой идеей
   с точки зрения безопасности сервиса и как закрыть дыру?

<details>
<summary>Решение</summary>

1. Ошибки:
   - нет заголовка `Authorization: Bearer $VLLM_API_KEY` — сервер запущен с `--api-key`, ответ **401**;
   - имя модели `Qwen3.5-9B` не совпадает с `--served-model-name qwen3.5-9b` — даже с ключом vLLM вернёт ошибку
     **404**: такой модели нет;
   - `enable_thinking` на верхнем уровне тела игнорируется — его нужно положить в `chat_template_kwargs`.
2. Исправленный запрос:
   ```bash
   set -a; . ./.env; set +a
   curl -s http://localhost:8080/v1/chat/completions \
     -H "Authorization: Bearer $VLLM_API_KEY" -H "Content-Type: application/json" \
     -d '{"model": "qwen3.5-9b",
          "chat_template_kwargs": {"enable_thinking": true},
          "messages": [{"role": "user", "content": "17 * 23? Проверь себя"}]}'
   ```
   Мысли придут в `choices[0].message.reasoning`, ответ 391 — в `content`.
3. `/invocations` — тот же инференс, и `--api-key` его не проверяет (как и `/metrics`, `/health`). Значит, любой,
   кто достучится до порта 8080, пользуется моделью без ключа. Если сеть не нужна, запускать сервер с
   `HOST=127.0.0.1 ./run_vllm_mac.sh`. Если нужна — закрывать порт файрволом или ставить перед vLLM прокси,
   который пропускает только `/v1` и проверяет ключ сам.
</details>

---

## Упражнение 2. Читаем лог и /metrics

При запуске vLLM напечатал:

```
KV cache size: 390,714 tokens
Maximum concurrency for 65,536 tokens per request: 5.96x
```

Под нагрузкой студент снял метрики (два снимка в разное время, метки сокращены):

```
# снимок A
vllm:num_requests_running{model_name="qwen3.5-9b"} 8.0
vllm:num_requests_waiting{model_name="qwen3.5-9b"} 5.0
vllm:kv_cache_usage_perc{model_name="qwen3.5-9b"} 0.31

# снимок B
vllm:num_requests_running{model_name="qwen3.5-9b"} 3.0
vllm:num_requests_waiting{model_name="qwen3.5-9b"} 6.0
vllm:kv_cache_usage_perc{model_name="qwen3.5-9b"} 0.98
```

Ответьте:
1. Откуда берётся 5.96x? Сколько запросов полной длины поместится, если запустить с `MAX_MODEL_LEN=16384`
   (память под кэш та же)?
2. Что происходит в снимке A и какой параметр запуска стоит поменять?
3. Что происходит в снимке B и что делать?

<details>
<summary>Решение</summary>

1. 390 714 / 65 536 ≈ 5,96: столько запросов максимальной длины одновременно помещается в KV-cache.
   При `MAX_MODEL_LEN=16384`: 390 714 / 16 384 ≈ 23,8, то есть 23 запроса полной длины.
   Короткие запросы занимают меньше блоков, поэтому реально одновременно их может быть больше —
   до лимита `--max-num-seqs`.
2. Снимок A: выполняется 8 запросов — ровно `--max-num-seqs 8`, ещё 5 ждут в очереди, а кэш занят только на 31%.
   Упираемся не в память, а в лимит одновременных запросов. Можно поднять `MAX_NUM_SEQS` (например, до 16) —
   память позволяет.
3. Снимок B: кэш заполнен на 98%, выполняется всего 3 запроса, 6 ждут. Упираемся в память: несколько длинных
   запросов съели почти весь KV-cache. Варианты: уменьшить `MAX_MODEL_LEN`, взять модель меньше или поднять
   долю памяти `GPU_MEM_UTIL`, если Mac не уходит в своп. Поднимать `MAX_NUM_SEQS` здесь бесполезно.
</details>

---

## Упражнение 3. Выберите движок

Для каждого сценария выберите движок (или пару движков) и коротко объясните почему.

1. Разработчик хочет пообщаться с моделью на своём MacBook, без настройки и терминала.
2. Команда делает прототип сервиса на Mac; через месяц он поедет на сервер с видеокартами NVIDIA, а клиентский
   код менять не хочется.
3. Ассистент для поиска по документам: эмбеддер bge-m3 и реранкер должны отвечать быстро под нагрузкой.
4. Агентная система на одной H100: много запросов с одинаковым длинным системным промптом и описанием инструментов.
5. Офлайн-приложение на ноутбуках сотрудников без видеокарты (только CPU).
6. Парк только из карт NVIDIA, команда готова потратить время на сборку движка ради максимальной скорости.

<details>
<summary>Решение</summary>

1. **LM Studio** (графический интерфейс) или **Ollama** — минимум настройки, модели в GGUF или MLX.
2. **vLLM + vllm-metal** — тот же OpenAI-совместимый API и те же флаги, что у vLLM на GPU; на сервере меняется только
   адрес.
3. **Triton** — сервер для моделей, которые не LLM: python- или ONNX-бэкенд, dynamic batching, метрики.
   LLM при этом можно держать в vLLM.
4. **SGLang** или **vLLM** с prefix caching: общий префикс считается один раз. SGLang особенно силён на общих
   префиксах. Модель на H100 — в FP8.
5. **llama.cpp** или **Ollama** с моделью в GGUF (Q4_K_M) — работают на CPU. На ноутбуках Intel можно рассмотреть
   OpenVINO.
6. **TensorRT-LLM** — максимум скорости, но только NVIDIA и больше работы с настройкой.

Засчитывается любой обоснованный ответ из той же строки слайда «Как выбрать движок».
</details>

---

## Упражнение 4. Сколько памяти займут веса

Считаем только веса, без KV-cache. 1 ГБ = 10⁹ байт.

1. Сколько весят модели на 8 и 70 млрд параметров в BF16 (16 бит), INT8 и 4 битах?
2. У 4-битных форматов с группами (MLX, GGUF K-кванты) на каждый вес добавляется примерно 0,5 бита на масштабы групп.
   Сколько тогда весит 70B в 4 битах? Поместится ли она на видеокарту 48 ГБ? А на 24 ГБ?
3. Qwen3.5-9B в BF16 весит 19,3 ГБ. Сколько у неё параметров? Её 4-битная версия весит около 6 ГБ. Сколько это бит
   на вес и почему не 4?

Можно посчитать в Python:

```python
def weights_gb(params_b, bits):
    return params_b * 1e9 * bits / 8 / 1e9

for name, p in [("8B", 8), ("70B", 70)]:
    for label, bits in [("BF16", 16), ("INT8", 8), ("4 бита", 4), ("4 бита + масштабы", 4.5)]:
        print(f"{name:>4} {label:<18} {weights_gb(p, bits):6.1f} ГБ")
```

<details>
<summary>Решение</summary>

Вывод скрипта:

```
  8B BF16                 16.0 ГБ
  8B INT8                  8.0 ГБ
  8B 4 бита                4.0 ГБ
  8B 4 бита + масштабы     4.5 ГБ
 70B BF16                140.0 ГБ
 70B INT8                 70.0 ГБ
 70B 4 бита               35.0 ГБ
 70B 4 бита + масштабы    39.4 ГБ
```

1. Формула: параметры × бит на вес / 8. 8B: 16 / 8 / 4 ГБ. 70B: 140 / 70 / 35 ГБ.
2. 70 × 4,5 / 8 ≈ 39,4 ГБ. На карту 48 ГБ веса помещаются, но под KV-cache остаётся меньше 9 ГБ — короткий контекст
   и мало одновременных запросов. На 24 ГБ не поместится даже без кэша.
3. 19,3 ГБ / 2 байта ≈ 9,65 млрд параметров. 6 ГБ × 8 / 9,65 млрд ≈ 5,0 бит на вес. Больше четырёх, потому что у каждой
   группы весов хранится масштаб, а часть слоёв (например, эмбеддинги) остаётся в более высокой точности.
</details>

---

## Упражнение 5. config.pbtxt с dynamic batching

Есть ONNX-модель классификатора намерений `intent_classifier`: входы `input_ids` и `attention_mask`
(INT64, любая длина), выход `logits` (FP32, 5 классов). Её конфиг сейчас такой:

```
name: "intent_classifier"
platform: "onnxruntime_onnx"
max_batch_size: 0
input [
  { name: "input_ids"       data_type: TYPE_INT64  dims: [ -1, -1 ] },
  { name: "attention_mask"  data_type: TYPE_INT64  dims: [ -1, -1 ] }
]
output [
  { name: "logits"  data_type: TYPE_FP32  dims: [ -1, 5 ] }
]
instance_group [ { count: 1  kind: KIND_GPU } ]
```

Задание:
1. Перепишите конфиг так, чтобы Triton склеивал запросы в батчи до 64, ждал не дольше 10 мс,
   предпочитал батчи 16 и 32 и запускался и на GPU, и на CPU (например, на Mac).
2. После нагрузочного теста в метриках `nv_inference_count 185`, `nv_inference_exec_count 19`. Какой средний
   размер батча? Что значило бы `nv_inference_count 185`, `nv_inference_exec_count 185`?

Проверить синтаксис можно парсером из `tritonclient` (есть в окружении курса):

```python
# check_config.py — запуск: uv run python check_config.py config.pbtxt
import sys
from google.protobuf import text_format
from tritonclient.grpc import model_config_pb2

cfg = text_format.Parse(open(sys.argv[1]).read(), model_config_pb2.ModelConfig())
db = cfg.dynamic_batching
print("model:", cfg.name, "| max_batch_size:", cfg.max_batch_size)
print("dynamic_batching:", cfg.HasField("dynamic_batching"),
      "| delay_us:", db.max_queue_delay_microseconds,
      "| preferred:", list(db.preferred_batch_size))
if cfg.HasField("dynamic_batching") and cfg.max_batch_size == 0:
    print("ОШИБКА: при max_batch_size: 0 батчинг не работает")
if any(b > cfg.max_batch_size for b in db.preferred_batch_size):
    print("ОШИБКА: preferred_batch_size больше max_batch_size")
```

<details>
<summary>Решение</summary>

```
name: "intent_classifier"
platform: "onnxruntime_onnx"
max_batch_size: 64

input [
  {
    name: "input_ids"
    data_type: TYPE_INT64
    dims: [ -1 ]
  },
  {
    name: "attention_mask"
    data_type: TYPE_INT64
    dims: [ -1 ]
  }
]

output [
  {
    name: "logits"
    data_type: TYPE_FP32
    dims: [ 5 ]
  }
]

dynamic_batching {
  max_queue_delay_microseconds: 10000
  preferred_batch_size: [ 16, 32 ]
}

instance_group [
  {
    count: 1
    kind: KIND_AUTO
  }
]
```

Что поменялось:
- `max_batch_size: 64` — без этого (при 0) Triton ничего не склеивает;
- из `dims` убрано первое измерение: при `max_batch_size > 0` батч Triton добавляет сам, `dims` описывают один пример;
- 10 мс = 10 000 микросекунд;
- `KIND_AUTO` — GPU, если есть, иначе CPU.

Проверка парсером:

```
model: intent_classifier | max_batch_size: 64
dynamic_batching: True | delay_us: 10000 | preferred: [16, 32]
```

Средний батч: 185 / 19 ≈ 9,7 запроса за прогон модели (именно такие цифры получились на семинаре с `bert_model`).
Если `nv_inference_exec_count` равен `nv_inference_count`, каждый запрос шёл отдельным прогоном: батчинг не
срабатывает. Причины: мала нагрузка (запросы не пересекаются), слишком маленькая задержка в очереди
или `max_batch_size: 0`.
</details>

---

## Упражнение 6. Соберите ответ из стрима

vLLM отдаёт стриминг в формате Server-Sent Events. Сохраните в файл `stream.txt` такой фрагмент
(служебные поля сокращены):

```
data: {"object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {"role": "assistant", "content": ""}, "finish_reason": null}]}

data: {"object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {"content": "KV-cache"}, "finish_reason": null}]}

data: {"object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {"content": " хранит"}, "finish_reason": null}]}

data: {"object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {"content": " ключи и значения"}, "finish_reason": null}]}

data: {"object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {"content": " прошлых токенов."}, "finish_reason": null}]}

data: {"object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}

data: [DONE]
```

Напишите скрипт `read_stream.py`, который читает файл, собирает текст ответа из `delta.content`,
останавливается на `data: [DONE]` и печатает число чанков, `finish_reason` и ответ.
Если vLLM запущен, тот же скрипт можно применить к настоящему стриму:
`curl -N -s ... "stream": true ... > stream.txt`.

<details>
<summary>Решение</summary>

```python
import json
import sys

text = []
chunks = 0
finish = None
for line in open(sys.argv[1], encoding="utf-8"):
    line = line.strip()
    if not line.startswith("data: "):
        continue                      # пустые строки-разделители
    payload = line[len("data: "):]
    if payload == "[DONE]":
        break                         # конец стрима
    chunk = json.loads(payload)
    chunks += 1
    choice = chunk["choices"][0]
    text.append(choice["delta"].get("content") or "")
    finish = choice["finish_reason"] or finish

print("чанков:", chunks)
print("finish_reason:", finish)
print("ответ:", "".join(text))
```

Запуск и вывод:

```
$ python3 read_stream.py stream.txt
чанков: 6
finish_reason: stop
ответ: KV-cache хранит ключи и значения прошлых токенов.
```

`[DONE]` — не JSON, поэтому его проверяем до `json.loads`. В последнем чанке `delta` пустой, зато в нём
`finish_reason`. Если ответ оборвался по `max_tokens`, там будет `length`.
</details>
