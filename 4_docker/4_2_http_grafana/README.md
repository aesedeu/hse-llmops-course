# 4.2 HTTP + Prometheus + Grafana in Docker
```bash
# Сборка образа
docker buildx build --progress=plain --file "Dockerfile" --tag "aesedeu/llm_course_3_1:0.1" --output "type=image, push=false" .

# Запуск контейнера
docker run --rm -it -p 8080:8080 aesedeu/llm_course_3_1:0.1

# Пример запроса
curl -X POST "http://localhost:8080/classic" -H "Content-Type: application/json" -d '{"a": 1, "b": 2, "c": 3}'
>> {"detail":255.0440492889483}
```