# 3.2 gRPC Server Streaming

## Что демонстрирует
- Server-side streaming в gRPC: клиент отправляет 1 запрос и получает поток ответов.
- Пример в реальном времени: сервер стримит цену инструмента.

## Как запустить
```bash
cd 3_api_http_grpc/3_2_grpc_server_stream
python -m grpc_tools.protoc -I./proto --python_out=. --grpc_python_out=. ./proto/price_service.proto
python server.py
# в другом терминале
python client.py
```

## Как это работает
- `proto/price_service.proto`: контракт стрима (`returns (stream PriceResponse)`).
- `server.py`: бесконечный цикл получения цены и `yield` каждого нового значения.
- `client.py`: читает поток `for response in stub.StreamPrices(...)`.

## Что обсудить со студентами
- Server streaming удобен для телеметрии, логов, котировок.
- В отличие от polling по HTTP, канал держится открытым и сервер сам пушит данные.
