# 3.4 Bidirectional gRPC Streaming

## Что демонстрирует
- Двунаправленный поток в gRPC: и клиент, и сервер могут отправлять сообщения параллельно.
- Пример: чат-комната.

## Как запустить
```bash
cd 3_api_http_grpc/3_4_grpc_bidirectional_stream
python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. chat.proto
python server.py

# терминал 1
python client.py
# терминал 2
python client.py
```

## Как это работает
- `rpc Chat(stream ChatMessage) returns (stream ChatMessage)` описывает bidi stream.
- Клиентский поток отправляет введённые сообщения.
- Сервер ретранслирует сообщения всем подключённым клиентам.

## Что обсудить со студентами
- Это паттерн для чатов, совместного редактирования, online-игр.
- Важно управлять отключениями, backpressure и потокобезопасностью.
