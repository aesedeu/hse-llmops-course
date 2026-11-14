# full_project_short — облегчённый агентный RAG

Лёгкая версия пайплайна из 5-й директории: один API-контейнер с агентом на
LangGraph (self + RAG), Qdrant с загрузкой файлов и LiteLLM (+ Postgres) к
локальной модели. Без Langfuse, мониторинга и отдельного сервиса эмбеддингов.

- **Память агента** — in-memory (`MemorySaver`) по `session_id`: диалог
  помнится, пока работает процесс (теряется при рестарте контейнера).
- **LiteLLM с Postgres** — spend logs, виртуальные ключи, модели в БД, admin UI.

```text
клиент ─▶ api (FastAPI + LangGraph :8000)
              ├─ router (structured output) ─▶ self  (прямой ответ LLM)
              │                              └─ rag   (поиск в Qdrant + ответ)
              ├─ litellm :4000 ─▶ host vLLM (MLX) :8080
              └─ qdrant :6333   (эмбеддинги e5 считаются в самом api)
```

- **Агент**: роутер решает `self` или `rag`; RAG — single-tool агент над Qdrant
  с relevance-gate и источниками.
- **Эмбеддинги**: локальные (sentence-transformers) прямо в api-контейнере.
- **Логи решений**: каждый выбор роутера и шаги RAG пишутся в файл **внутри
  контейнера** (`/app/logs/agent.log`) — см. ниже.

## Запуск

> На хосте нужно запустить vLLM (MLX) на `:8080` с моделью из
> [litellm/config.yaml](litellm/config.yaml). LiteLLM проксирует на него.

```bash
cd full_project_short
cp .env.example .env
docker compose up -d --build
# первый старт качает embedding-модель (~e5-base) в hf_cache
```

## API

| Метод | Путь | Назначение |
|-------|------|-----------|
| POST | `/chat` | `{"message": "...", "session_id": "..."}` → `{answer, route, sources, session_id}` (omit `session_id` for a new chat) |
| POST | `/ingest` | загрузка файла (PDF/txt) в Qdrant (multipart `file`) |
| GET | `/documents` | список загруженных документов |
| GET | `/health` | проверка |
| GET | `/docs` | Swagger UI |

Примеры:

```bash
# загрузить документ
curl -F "file=@/путь/к.pdf" http://localhost:8000/ingest

# вопрос для self
curl -s http://localhost:8000/chat -H 'content-type: application/json' \
  -d '{"message":"Меня зовут Петя","session_id":"demo"}'

# спросить (уйдёт в RAG, если вопрос про документы)
curl -s http://localhost:8000/chat -H 'content-type: application/json' \
  -d '{"message":"Что сказано в документе про короля Испании?","session_id":"demo"}' # последующие вопросы с тем же session_id помнят контекст (пока жив процесс)

curl -s http://localhost:8000/chat -H 'content-type: application/json' \
  -d '{"message":"Что я тебя спрашивал?","session_id":"demo"}'
```

## Логи решений модели

Маршрутизация и шаги RAG логируются в файл **внутри контейнера** api
(`/app/logs/agent.log`, том `agent_logs`). Посмотреть:

```bash
docker compose exec api cat /app/logs/agent.log
# или вживую:
docker compose exec api tail -f /app/logs/agent.log
```

Пример строк:

```text
... | INFO  | agent.decisions | ROUTER -> rag | reason: вопрос про документ
... | INFO  | agent.decisions | RAG search: query='...'
... | INFO  | agent.decisions | RAG retrieved: 5 hit(s), best=0.871, 3 above threshold 0.80
```

(Они также дублируются в `docker compose logs api`.)

## Структура

- [docker-compose.yml](docker-compose.yml) — `api`, `qdrant`, `litellm`, `postgres-litellm`
- [api/](api/) — FastAPI + LangGraph
  - `app/main.py` — эндпоинты (`/chat`, `/ingest`, `/documents`, `/health`)
  - `app/agent.py` — граф router → self/rag (+ логирование решений)
  - `app/qdrant_agent.py` — RAG-агент (1 инструмент, relevance-gate)
  - `app/ingest.py` — чанкование + загрузка файла в Qdrant
  - `app/embeddings.py` — локальные эмбеддинги e5
  - `app/logging_setup.py` — логи решений в файл внутри контейнера
  - `app/{qdrant_store,routing_schema,llm_factory,config}.py`
- [litellm/config.yaml](litellm/config.yaml) — модель → host vLLM
