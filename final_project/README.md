# Folio

Локальный чат с PDF для одного пользователя. React и Tailwind CSS работают через Nginx. FastAPI запускает LangGraph, который обращается к LiteLLM через OpenAI SDK. Отдельная PostgreSQL 16 хранит диалоги, источники и очередь задач. Документы видны только в своём чате. Авторизации в WebUI нет.

## Запуск

1. При первой установке на другой машине скопируйте `.env.example` в `.env`. В текущем проекте файл уже создан. Задайте случайные пароли для PostgreSQL и Grafana и отдельный мастер-ключ LiteLLM с префиксом sk-. Для генерации каждого секрета используйте `openssl rand -hex 32`. Не публикуйте .env. Для существующих томов сохраняйте исходные пароли и соль LiteLLM.
2. Убедитесь, что SSH-туннель ведёт на порт vLLM. На этом Mac oMLX занял IPv4-порт 8080, SSH слушает IPv6 [::1]:8080. Проверка — `curl -g 'http://[::1]:8080/metrics' | head`.
3. Для доступа контейнеров через IPv4 запущен локальный TCP-переходник. После выхода из macOS запустите его из корня проекта в новой сессии командой ниже. Остановить можно через `launchctl remove local.chat.vllm-bridge`.

```sh
launchctl submit -l local.chat.vllm-bridge -- "$(which python3)" "$PWD/monitoring/bridge.py"
curl -fsS http://127.0.0.1:18080/metrics | head
docker compose up -d --build
```

Можно обойтись без переходника, открыв SSH-туннель сразу на 127.0.0.1:18080 вместо 8080. Если IPv4-порт 8080 свободен и SSH его слушает, можно заменить 18080 на 8080 в настройках модели и monitoring/prometheus.yml, затем перезапустить Prometheus.

4. В [LiteLLM](http://localhost:4000/ui/) войдите как admin с LITELLM_MASTER_KEY. Добавьте OpenAI-совместимую модель vLLM с базовым URL `http://host.docker.internal:18080/v1` и ключом сервера vLLM. Для чата создайте отдельный виртуальный ключ с доступом к модели.
5. Заполните LITELLM_MODEL именем модели из LiteLLM и LITELLM_API_KEY виртуальным ключом в .env. Примените через `docker compose up -d --no-deps --force-recreate backend`. При смене переменных обычный restart не обновляет окружение.
6. Откройте [Folio](http://localhost:3000). Приложите PDF, дождитесь статуса «Готово» и задайте вопрос. Ссылки под ответом открывают страницы исходного файла. На удалённую модель передаются история и найденные фрагменты.

## Сервисы

- [FastAPI](http://localhost:8000/docs) описывает API. SSE-поток читается POST-запросом к /api/chats/{id}/stream. В каждом событии поле data содержит JSON. Для остановки передайте идентификатор run_started в POST /api/runs/{id}/cancel.
- [Prometheus](http://localhost:9090/targets) собирает vLLM каждые 15 секунд и хранит данные 15 дней. Проверочный запрос — `up{job="vllm"}`.
- [Grafana](http://localhost:3001) использует admin и GRAFANA_ADMIN_PASSWORD из .env. При первом запуске пароль сохраняется в томе. Источник данных добавляется вручную с URL `http://prometheus:9090`.
- PostgreSQL чатов доступна на localhost:5433, пользователь и база chat. Миграции Alembic применяются на старте backend. PostgreSQL LiteLLM на 5432 независима.
- В текущем Compose порты LiteLLM, его PostgreSQL и Qdrant опубликованы на всех интерфейсах. Для работы в недоверенной сети ограничьте их до loopback. Остальные опубликованные порты локальные.

## Индексация и диагностика

Один экземпляр pdf-worker извлекает текст через PyMuPDF, делит страницы на фрагменты до 400 токенов с перекрытием 60. Локальный intfloat/multilingual-e5-small в ONNX INT8 создаёт 384-мерные векторы. Веса кешируются в .models. При первом запуске на чистой машине понадобится доступ к Hugging Face. Поиск использует косинусную близость в Qdrant, по умолчанию шесть фрагментов. Ограничения одного файла составляют 50 МБ, 1500 страниц и 6 млн символов. Сканы без текста требуют предварительного OCR. Для повторной обработки после ошибки удалите PDF из чата и добавьте заново.

Используйте один процесс backend и один worker. Одновременные генерации разрешены в разных чатах. История сохраняется в базе, модели передаются последние 100 сообщений в пределах 100 тыс. символов. Повтор ответа заменяет последний ответ. Временный поток рассуждений не сохраняется.

```sh
docker compose ps
docker compose logs --tail 60 backend pdf-worker embeddings litellm
curl -fsS localhost:4000/health/readiness
docker compose exec -T backend python -m tests.smoke
docker compose cp spain.pdf backend:/tmp/folio-test.pdf
docker compose exec -T backend python -m tests.smoke /tmp/folio-test.pdf

# load test
python3 load_test.py --users 30 --words 10000
```

Тест создаёт и удаляет собственный чат, использует тестовый OpenAI-сервер внутри процесса и реальную PostgreSQL. Вариант с PDF также проверяет индексацию, Qdrant и возврат страницы 2. Для остановки без удаления данных используйте `docker compose stop`. Не удаляйте volumes, если нужны история и настройки.
