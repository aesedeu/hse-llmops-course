.PHONY: help setup update_hosts clean

# Переменные
DOCKERHUB_USERNAME ?= aesedeu
K8S_NAMESPACE ?= default

help: ## Показать список целей
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-14s %s\n", $$1, $$2}'

setup: ## Поднять Minikube (3 ноды), аддоны и helm-репозитории
	@echo "Setting up Minikube"
	@./scripts/01_minikube.sh

update_hosts: ## Прописать *.hse-ai.ru на IP minikube в /etc/hosts (нужен sudo)
	@echo "Updating /etc/hosts..."
	@./scripts/02_update_hosts.sh

clean: ## Удалить кластер minikube целиком
	minikube delete
