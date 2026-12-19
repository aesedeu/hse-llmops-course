# LLMOps в ВШЭ · Осень 2026

Материалы курса о том, как запустить языковую модель, подключить её к приложению и измерить скорость ответа. На семинарах вы проследите путь запроса от Python-клиента до GPU, развернёте сервис в Docker и Kubernetes и разберёте, почему пользователю иногда приходится долго ждать первый токен.

## Первый запрос с ноутбука

Для [первого семинара](1_llm_project/seminar.md) понадобятся macOS или Linux, [Ollama](https://ollama.com/) и [uv](https://docs.astral.sh/uv/). Отдельная видеокарта не нужна. Запустите приложение Ollama или выполните `ollama serve` в отдельном терминале.

Из корня репозитория выполните команды ниже. При первом запуске понадобится интернет для загрузки модели (около 1 ГБ) и зависимостей.

```bash
cd 1_llm_project
bash check_env.sh
ollama pull qwen3.5:0.8b
uv run first_request.py "Объясни в двух предложениях, что такое KV-кеш"
```

Скрипт отправит один и тот же вопрос дважды. Сначала он дождётся полного ответа, затем выведет текст по мере генерации. Сравните общее время запроса с **TTFT** — временем до первого токена. Повторите запуск, чтобы увидеть, как загрузка модели в память влияет на первый запрос.

Если хотите сначала посмотреть, как устроена потоковая передача без загрузки модели, запустите из корня репозитория учебный сервер. Он отдаёт заранее подготовленную фразу по частям. Достаточно Python 3 и `curl`.

```bash
python3 2_osi_tcp_ip/sse_server.py
```

В другом терминале выполните `curl -N http://127.0.0.1:8000/stream`. Каждая часть ответа появится отдельной строкой с префиксом `data:`. Остановите сервер сочетанием Ctrl+C.

## Материалы курса

Начните с [вводного вебинара](0_webinar/llm_tools_0_webinar.pptx). В таблице ссылки на темы ведут к инструкциям семинаров, а номера занятий — к слайдам.

| Лекция | Семинар | Практика |
| --- | --- | --- |
| [1](1_llm_project/llm_tools_1.pptx) | [Первый запрос к LLM](1_llm_project/seminar.md) | [Сравнить время ответа и стоимость запросов](1_llm_project/exercises.md) |
| [2](2_osi_tcp_ip/llm_tools_2.pptx) | [Сеть и потоковая передача](2_osi_tcp_ip/seminar.md) | [Измерить время DNS-запроса и оценить задержку ответа](2_osi_tcp_ip/exercises.md) |
| [3](3_api_http_grpc/llm_tools_3.pptx) | [HTTP, gRPC и FastAPI](3_api_http_grpc/seminar.md) | [Сравнить протоколы и разобрать стриминг](3_api_http_grpc/exercises.md) |
| [4](4_docker/llm_tools_4.pptx) | [Docker и Docker Compose](4_docker/seminar.md) | [Найти ошибки в Dockerfile и конфигурации Compose](4_docker/exercises.md) |
| [5](5_kubernetes/llm_tools_5.pptx) | [Kubernetes и minikube](5_kubernetes/seminar.md) | [Написать Deployment и рассчитать число реплик](5_kubernetes/exercises.md) |
| [6](6_llmops_gpu_utilization/llm_tools_6.pptx) | [Загрузка GPU](6_llmops_gpu_utilization/seminar.md) | [Выяснить, когда скорость ограничивает память](6_llmops_gpu_utilization/exercises.md) |
| [7](7_effective_llm_inference/llm_tools_7.pptx) | [Распределённый инференс](7_effective_llm_inference/seminar.md) | [Рассчитать объём памяти для весов и KV-кеша](7_effective_llm_inference/exercises.md) |
| [8](8_inference_tools/llm_tools_8.pptx) | [Скорость генерации](8_inference_tools/seminar.md) | [Разобрать метрики и настроить динамический батчинг](8_inference_tools/exercises.md) |

У каждого семинара свои требования к окружению. Для первого запроса `uv` установит зависимости из самого скрипта. Общее окружение из [pyproject.toml](pyproject.toml) требует Python 3.12 или новее. Основные опыты [седьмого семинара](7_effective_llm_inference/seminar.ipynb) можно провести на CPU. Для запуска vLLM на Apple Silicon есть [отдельная инструкция](README_MLX.md).

## Приложения

- [Telegram-бот](9_telegram_llm/README.md) отправляет запросы в vLLM. Перед запуском [bot.py](9_telegram_llm/bot.py) задайте токен бота в переменной окружения `TG_TOKEN`.
- [Итоговый проект Folio](final_project/README.md) — локальный чат с PDF. Загрузите документ, задайте вопрос и откройте страницы, на которые ссылается ответ. В инструкции описаны запуск через Docker Compose, подключение модели через LiteLLM и мониторинг в Prometheus и Grafana.
