#!/bin/bash

set -e

# ВНИМАНИЕ: существующий кластер minikube будет удалён
minikube stop || true
minikube delete || true

# Запуск Minikube с 3 нодами
echo "Starting Minikube cluster with 3 nodes..."

# Для macOS я использую qemu, так как docker не работает на моем MacBook.
# qemu нужна сеть socket_vmnet (brew install socket_vmnet): со встроенной сетью builtin
# не работают minikube tunnel / minikube service. На Linux/Windows: MINIKUBE_DRIVER=docker make setup
DRIVER="${MINIKUBE_DRIVER:-qemu}"
NETWORK_FLAG=""
if [ "$DRIVER" = "qemu" ]; then
    NETWORK_FLAG="--network socket_vmnet"
fi
minikube start --driver "$DRIVER" $NETWORK_FLAG --nodes 3 --cpus 3 --memory 8G --disk-size 80G

# Включение аддонов
echo "Enabling addons..."
minikube addons enable ingress
minikube addons enable metrics-server
minikube addons enable dashboard

# Настройка Ingress
# echo "Setting up Ingress..."
# ./scripts/setup-ingress.sh || echo "Ingress setup will be done separately"

# Установка Helm (если не установлен)
if ! command -v helm &> /dev/null; then
    echo "Installing Helm..."
    curl https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash
fi

# Добавление Helm репозиториев
echo "Adding Helm repositories..."
# для этого занятия нужен только prometheus-community (Part 4)
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
# остальные — задел на следующие темы; их недоступность не должна ронять setup
helm repo add elastic https://helm.elastic.co || echo "warn: elastic repo недоступен"
helm repo add bitnami https://charts.bitnami.com/bitnami || echo "warn: bitnami repo недоступен"
helm repo add argo https://argoproj.github.io/argo-helm || echo "warn: argo repo недоступен"
helm repo update || echo "warn: часть репозиториев не обновилась"