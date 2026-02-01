# 3.1 Демонстрация запуска HTTP и gRPC серверов
```bash
# docker buildx build --progress=plain --file "Dockerfile" --tag "aesedeu/llm_course_3_1:0.1" --output "type=image, push=false" .
# docker run --rm -it -p 8080:8080 aesedeu/llm_course_3_1:0.1

source .venv/bin/activate
python http_server.py
python http_test.py

curl -X POST "http://localhost:8080/classic" -H "Content-Type: application/json" -d '{"a": 1, "b": 2, "c": 3}'
>> {"detail":255.0440492889483}

# Create gRPC protobuf-files
python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. model.proto

python grpc_server.py
python grpc_test.py
```

Не забывайте про тип данных с плавающей точкой!
- float - 32 bits (7 decimals). Можно, если точность не важна, большие батчи
- double - 64 bits (15 decimals)