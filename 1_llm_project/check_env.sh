#!/usr/bin/env bash
# Семинар 1.1 — проверка окружения к курсу.
# Ничего не устанавливает: только показывает, что найдено, и к какой лекции это нужно.
# Запуск:  bash check_env.sh

ok=0; miss=0
check() {  # check <команда> <лекция> <обязательно: yes|no> <команда версии...>
  local cmd=$1 lec=$2 req=$3; shift 3
  if command -v "$cmd" >/dev/null 2>&1; then
    printf "  [ok]  %-10s %-8s %s\n" "$cmd" "$lec" "$("$@" 2>&1 | head -n1 | cut -c1-60)"
    ok=$((ok + 1))
  elif [ "$req" = yes ]; then
    printf "  [!!]  %-10s %-8s НЕ НАЙДЕН — нужен обязательно\n" "$cmd" "$lec"
    miss=$((miss + 1))
  else
    printf "  [--]  %-10s %-8s нет (опционально)\n" "$cmd" "$lec"
  fi
}

echo "== Базовые инструменты"
check git     "1.1+"    yes git --version
check curl    "1.1+"    yes curl --version
check python3 "1.1+"    yes python3 --version
check uv      "1.1+"    yes uv --version
echo "== Контейнеры и Kubernetes"
check docker  "1.4+"    yes docker --version
if command -v docker >/dev/null 2>&1; then
  docker compose version >/dev/null 2>&1 \
    && printf "  [ok]  %-10s %-8s %s\n" "compose" "1.4+" "$(docker compose version | head -n1)" \
    || { printf "  [!!]  %-10s %-8s плагин docker compose не найден\n" "compose" "1.4+"; miss=$((miss + 1)); }
  docker info >/dev/null 2>&1 \
    && printf "  [ok]  %-10s %-8s демон запущен\n" "dockerd" "1.4+" \
    || printf "  [--]  %-10s %-8s демон не отвечает — запустите Docker Desktop / dockerd\n" "dockerd" "1.4+"
fi
check kubectl  "1.5"    no  kubectl version --client
check minikube "1.5"    no  minikube version --short
check helm     "1.5"    no  helm version --short
echo "== Локальный запуск LLM (нужен хотя бы один вариант к 2.3)"
check ollama     "1.1"  no  sh -c "echo ollama \$(ollama --version 2>&1 | grep -o '[0-9][0-9.]*' | tail -n1)"
check nvidia-smi "2.1+" no  nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
if [ "$(uname -s)" = Darwin ] && [ "$(uname -m)" = arm64 ]; then
  echo "  [i]   Apple Silicon: vLLM можно запускать через vllm-metal (см. ../README_MLX.md)"
fi

# Python >= 3.10 нужен для first_request.py (uv при необходимости скачает свой)
python3 - <<'EOF' 2>/dev/null || echo "  [!!]  python3 старше 3.10 — используйте uv run (uv сам подтянет нужный Python)"
import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)
EOF

echo
echo "Найдено: $ok, не хватает обязательных: $miss"
[ "$miss" -eq 0 ] && echo "Готово к курсу. Следующий шаг: поднять LLM и запустить first_request.py (см. seminar.md)"
exit "$miss"
