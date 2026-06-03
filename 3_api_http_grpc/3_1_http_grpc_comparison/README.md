# 3.1 HTTP vs gRPC (Unary)

## Что демонстрирует
- Одинаковый ML-инференс через HTTP (FastAPI) и gRPC.
- Базовый нагрузочный запуск для сравнения задержек и throughput.

## Как запустить
```bash
cd 3_api_http_grpc/3_1_http_grpc_comparison

# 1) HTTP
python http_server.py
# в другом терминале
python http_test.py

# 2) gRPC
python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. model.proto
python grpc_server.py
# в другом терминале
python grpc_test.py
```

## Откуда берутся `model_pb2.py` и `model_pb2_grpc.py`
Исходник контракта лежит в `model.proto`.

Команда генерации:
```bash
python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. model.proto
```

Что делает каждый флаг:
- `-I.`: где искать `.proto`-файлы (import path).
- `--python_out=.`: генерирует Python-классы protobuf-сообщений (`model_pb2.py`).
- `--grpc_python_out=.`: генерирует gRPC-клиент/серверный glue-код (`model_pb2_grpc.py`).
- `model.proto`: входной файл контракта.

Что внутри файлов:
- `model_pb2.py`: структуры сообщений (`PredictRequest`, `PredictResponse`) и сериализация.
- `model_pb2_grpc.py`: `ModelServiceStub` (клиент), `ModelServiceServicer` (сервер), регистрация RPC.

Важно:
- Эти файлы автогенерируемые, вручную обычно не редактируются.
- При изменении `model.proto` их нужно пересобрать той же командой.

## Быстрая ручная проверка HTTP
```bash
curl -X POST "http://localhost:8080/classic" \
  -H "Content-Type: application/json" \
  -d '{"a": 1, "b": 2, "c": 3}'
```

## Как это работает
- `http_server.py`: поднимает endpoint `POST /classic`, где признаки идут в JSON.
- `grpc_server.py`: поднимает unary RPC `Predict`, где признаки сериализуются protobuf.
- `http_test.py` и `grpc_test.py`: отправляют много запросов с ограничением параллелизма.

## Что обсудить со студентами
- gRPC обычно выигрывает на межсервисных вызовах по накладным расходам.
- HTTP проще дебажить вручную (curl/Postman) и проще для внешних API.
- В protobuf тип `float` это 32-bit точность; если нужна выше, используйте `double`.

## Почему в этом демо gRPC может быть не быстрее HTTP
- Это Python-vs-Python сравнение, и накладные расходы клиентских библиотек сильно влияют на результат.
- В тесте очень лёгкая бизнес-логика (простое `model.predict`), поэтому выигрыш бинарного protobuf может не успеть проявиться.
- Реальный выигрыш gRPC чаще виден на:
  - более сложных payload;
  - межсервисных вызовах под стабильной высокой нагрузкой;
  - streaming-сценариях и строгих контрактных API.

Итого для курса:
- Правильная мысль не «gRPC всегда быстрее», а «gRPC это другой инженерный trade-off: контрактность, streaming, binary transport и экосистема internal APIs».
