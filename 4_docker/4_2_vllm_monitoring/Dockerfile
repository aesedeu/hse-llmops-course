# syntax=docker/dockerfile:1
# Образ gateway (FastAPI). Порядок слоёв: редко меняющееся -> часто меняющееся.
FROM python:3.12-slim-trixie

# uv берём бинарником из официального образа (вместо curl | sh): версия зафиксирована, нет лишних пакетов
COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# 1) только манифесты зависимостей: слой пересобирается лишь при изменении pyproject.toml / uv.lock,
#    а кэш-маунт BuildKit сохраняет скачанные колёса между сборками
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project --no-dev

# 2) непривилегированный пользователь
RUN useradd --create-home --uid 1000 app

# 3) код — меняется чаще всего, поэтому в самом конце (.dockerignore отсекает .venv, кэши, .env)
COPY --chown=app:app . .

USER app
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/healthcheck')" || exit 1

CMD ["python", "main.py"]
