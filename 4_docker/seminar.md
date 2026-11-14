# Семинар 1.4. Docker и Docker Compose: от одного контейнера до балансировщика

В этой практике разбираем Docker на примере каталога `4_1_introduce_docker`:
один nginx в контейнере → несколько контейнеров в общей сети → весь стек через Docker Compose.

```
браузер ──► :80 nginx_balancer ──/llm_page──► nginx_static_1 | nginx_static_2
                    └──/chat──────► nginx_static_3
мониторинг: nginx_exporter, node_exporter ──► Prometheus :9090 ──► Grafana :3000
```

## Что понадобится

- Docker Desktop (macOS) или Docker Engine с плагином Compose (Linux). Проверка: `docker version` и `docker compose version`.
- Каталог `4_docker/4_1_introduce_docker`: `docker-compose.yml`, `nginx_balancer/` (конфиг и главная страница),
  `nginx_container_1..3/index.html`, `prometheus/prometheus.yml`.
- GPU не нужен. Интернет нужен только на подготовке, чтобы скачать образы.
- Свободный порт 80 на ноутбуке (а также 3000, 9090, 9100, 9113 для мониторинга).

## Подготовка

```bash
cd 4_docker/4_1_introduce_docker
open -a Docker                       # Linux: sudo systemctl start docker
docker compose config -q             # проверка файла: пустой вывод = всё в порядке
docker compose pull                  # скачать все образы стека заранее
docker pull curlimages/curl          # маленький образ с curl для шага 3
lsof -nP -iTCP:80 -sTCP:LISTEN       # пусто = порт 80 свободен
```

## Шаг 1. Один контейнер nginx

Запускаем стандартный nginx и публикуем его порт 80 на порт 80 ноутбука.

```bash
docker run -d --rm --name one -p 80:80 nginx:1.30
docker ps
curl -s localhost | grep title
```

Что увидим:

```
CONTAINER ID   IMAGE        COMMAND                  CREATED         STATUS         PORTS                                 NAMES
3f2a...        nginx:1.30   "/docker-entrypoint.…"   5 seconds ago   Up 4 seconds   0.0.0.0:80->80/tcp, [::]:80->80/tcp   one
<title>Welcome to nginx!</title>
```

Что здесь происходит: `-d` — запуск в фоне, `--rm` — контейнер удалится после остановки, `-p 80:80` — слева порт хоста,
справа порт контейнера. Без `-p` страница с ноутбука не откроется: у контейнера своя сеть.

## Шаг 2. Bind mount: подменяем страницу

Подключаем файл с ноутбука внутрь контейнера вместо стандартной страницы.

```bash
docker stop one
docker run -d --rm --name one -p 80:80 \
  -v ./nginx_container_1/index.html:/usr/share/nginx/html/index.html nginx:1.30
curl -s localhost | grep 'class="version"'
docker logs one | tail -2              # в логе видны наши запросы
docker exec one cat /usr/share/nginx/html/index.html | grep 'class="version"'
docker stop one
```

Что увидим:

```
        <div class="version">version_1</div>
...
        <div class="version">version_1</div>
```

Почему так: образ не меняли, файл внутри контейнера подменён файлом с диска. `docker exec` выполняет команду
внутри работающего контейнера. После `docker stop` контейнер удалился (`--rm`), образ остался.

## Шаг 3. Сеть и DNS по имени контейнера

Создаём свою сеть и проверяем, что контейнеры в ней видят друг друга по имени.

```bash
docker network create demo_net
docker run -d --name web --network demo_net nginx:1.30
docker run --rm --network demo_net curlimages/curl -s web | grep title

# в сети bridge по умолчанию имени нет
docker run -d --name web2 nginx:1.30
docker run --rm curlimages/curl -s --max-time 3 web2 || echo "имя web2 не найдено"

docker rm -f web web2 && docker network rm demo_net
```

Что увидим:

```
<title>Welcome to nginx!</title>
имя web2 не найдено
```

Почему так: в сети, созданной через `docker network create`, работает встроенный DNS Docker — имя контейнера
становится адресом. В сети по умолчанию его нет. Compose всегда создаёт свою сеть, поэтому там имена работают сразу.
У `web` порт не опубликован, но второй контейнер в той же сети до него достаёт.

## Шаг 4. Весь стек через Docker Compose

Поднимаем балансировщик, три бэкенда и мониторинг одной командой.

```bash
docker compose up -d
docker compose ps
for i in 1 2 3 4 5 6; do curl -s localhost/llm_page | grep -o 'version_[0-9A-Za-z_]*'; done
curl -s localhost/chat | grep title
```

Что увидим (порядок версий у вас может быть другим):

```
NAME             IMAGE        ...   STATUS                    PORTS
nginx_balancer   nginx:1.30   ...   Up 10 seconds             0.0.0.0:80->80/tcp, [::]:80->80/tcp
nginx_static_1   nginx:1.30   ...   Up 21 seconds (healthy)   80/tcp
nginx_static_2   nginx:1.30   ...   Up 21 seconds (healthy)   80/tcp
nginx_static_3   nginx:1.30   ...   Up 21 seconds (healthy)   80/tcp
...
version_2_NEW
version_1
version_1
version_2_NEW
version_1
version_2_NEW
    <title>LLM Chat Interface</title>
```

Откройте в браузере http://localhost — главная страница с кнопками, и http://localhost/llm_page — обновите страницу несколько раз.

Что изменилось: то, что на шаге 3 делали пятью командами, теперь описано в одном файле. Балансировщик стартует
только после того, как бэкенды стали `healthy` (`depends_on: condition: service_healthy`). Наружу опубликован
только порт 80 балансировщика, у бэкендов порт `80/tcp` виден лишь внутри сети. Обе версии страницы встречаются
в ответах; строгого чередования может не быть — у nginx несколько рабочих процессов, и у каждого свой счётчик.

## Шаг 5. Отказ бэкенда и rate limit

Останавливаем один бэкенд, потом отправляем 50 запросов подряд.

```bash
docker compose stop nginx_static_2
for i in 1 2 3 4; do curl -s localhost/llm_page | grep -o 'version_[0-9A-Za-z_]*'; done
docker compose start nginx_static_2

sleep 2
for i in $(seq 1 50); do curl -s -o /dev/null -w "%{http_code}\n" localhost/llm_page; done | sort | uniq -c
```

Что увидим (проверено на локальном nginx с тем же `nginx.conf`; точные числа зависят от скорости цикла). Первый запрос после остановки бэкенда может ответить с задержкой в несколько секунд:

```
version_1
version_1
version_1
version_1
  10 200
  40 429
```

Почему так: nginx не смог соединиться со вторым бэкендом и отправил запрос первому (`max_fails`, `fail_timeout`).
Лимит — 10 запросов в секунду с одного IP плюс запас `burst=5`. Цикл шлёт запросы быстрее, поэтому часть
получает `429 Too Many Requests`. Это защита бэкенда, например LLM, от всплеска нагрузки.

## Шаг 6. Мониторинг и остановка

Смотрим, что Prometheus собирает метрики, и убираем стек. Откройте в браузере:

- http://localhost:9090 → Status → Targets: `nginx` и `node-exporter` в состоянии **UP**.
- http://localhost:3000 (admin / admin) → Connections → Data sources → Prometheus, URL `http://prometheus:9090`.
  Дашборд: Dashboards → Import → ID **12767** (NGINX exporter).

```bash
docker compose down
docker compose ps        # пусто
```

Почему так: Grafana ходит к Prometheus по имени сервиса `prometheus`, а не по `localhost`: localhost внутри
контейнера Grafana — это сама Grafana. `down` удаляет контейнеры и сеть, образы остаются, поэтому следующий
`up` будет быстрым.

## Дополнительно: LLM-стек (4_2_vllm_monitoring)

Для самостоятельного разбора — стек gateway + vLLM + Prometheus + Grafana из каталога
`4_2_vllm_monitoring`. Схема: клиент → gateway на FastAPI (порт 8000) → LLM-сервер (порт 8080); Prometheus (9090)
раз в 5 секунд собирает метрики gateway, Grafana (3000) рисует их на готовом дашборде.

На Mac без NVIDIA LLM-сервер запускают на самом компьютере, а стек — в Docker:

```bash
# 1. LLM-сервер на хосте, порт 8080 (vLLM + vllm-metal на Apple Silicon)
./8_inference_tools/vllm/run_vllm_mac.sh
# 2. стек: gateway, Prometheus, Grafana
cd 4_docker/4_2_vllm_monitoring
cp .env.example .env          # по умолчанию gateway ходит на host.docker.internal:8080 — это хост
docker compose up -d
docker compose ps             # fastapi_app, prometheus, grafana — Up
```

LLM-сервер поднимайте до стека: gateway при старте проверяет `/v1/models`. Если сервер запустили позже,
выполните `docker compose restart fastapi`. На Linux с NVIDIA vLLM можно запустить в том же compose:
`LLM_RAW=http://vllm:8080` в `.env` и `docker compose --profile gpu up -d`.

## Если что-то не работает

| Проблема | Что делать |
|---|---|
| `Cannot connect to the Docker daemon` | Docker Desktop не запущен: `open -a Docker`, подождать до статуса Running. Linux: `sudo systemctl start docker`. |
| `Bind for 0.0.0.0:80 failed: port is already allocated` | Порт занят. Остался контейнер с прошлого шага: `docker ps`, затем `docker rm -f one` (или `web`, `nginx_balancer`). Если занят другой программой — `lsof -nP -iTCP:80 -sTCP:LISTEN`. |
| `Conflict. The container name "/nginx_static_1" is already in use` | Остались контейнеры, запущенные руками: `docker rm -f nginx_static_1 nginx_static_2 nginx_static_3 nginx_balancer`. |
| `nginx_balancer` не стартует, в `docker compose logs nginx_balancer` — `host not found in upstream` | Бэкенды ещё не готовы или упали: `docker compose ps`, дождаться `(healthy)` и выполнить `docker compose up -d` ещё раз. |
| Страница не меняется после правки `index.html` | Браузер показывает кэш: обновить с Shift или проверить через `curl`. Если файл заменили целиком (редактор сохранил новый файл), перезапустить контейнер: `docker compose restart nginx_static_1`. |
