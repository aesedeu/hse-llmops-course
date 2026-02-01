
## Выполняем сборку образа и пуш его в репозиторий
---
```bash
docker build --tag=aesedeu/nginx-hse-ai:1.0 --file=Dockerfile .
docker push aesedeu/nginx-hse-ai:1.0
minikube image load aesedeu/nginx-hse-ai:1.0
minikube image load nginx:alpine

# для локального запуска можно выполнить
docker run --rm -p 80:80 aesedeu/nginx-hse-ai:1.0
```

## Part 1. Создание pod'ов
---
```bash
cd part_1
minikube image load ubuntu:24.04
minikube image ls
kubectl apply -f ubuntu_pod.yaml

kubectl apply -f pod_1.yaml
kubectl apply -f pod_2.yaml
```
Проходим в pod с ubuntu и видим что можем вызывать другие pod в сети и вызывать их по ip через curl. Создаем service:
```bash
kubectl apply -f service.yaml
```
Из pod с ubuntu вызываем через curl service. Теперь поднимаем ingress:
```bash
minikube addons enable ingress
kubectl apply -f ingress.yaml
minikube tunnel
```
Дописываем в `/etc/hosts`:
```
192.168.49.2            hse-ai.ru
127.0.0.1               hse-ai.ru
localhost               hse-ai.ru
```

Видим что можем теперь по адресу в браузере переходить и видеть сайт. Затем:
- Удаляем под и видим что теперь ошибка 503 в браузере
- Поднимаем под и видим что все еще недоступен

Создаем replicaset:
```bash
kubectl apply -f replicaset.yaml
```
- Нам поможет RS, поднимаем его и видим что у нас 6 подов (2 из POD и 4 из RS). Прилетают разные ответы
- Удаляем под и видим что он автоматически возвращается


## Part 2. Deployment + service
---
Удаляем все что было выше.

Теперь применяем деплоймент. Можно удалить RS (перемещаем его и под в `move_after_use`)
```bash
cd part_2
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml
```
- Смотрим ревизию деплоймента `kubectl rollout history deployment/hse-deployment`
- Меняем образ контейнера, видим постепенно обновление контейнеров
- Пробуем выполнить откат (при это файл деплоймента не будет изменен) `kubectl rollout undo deployment hse-deployment`


## Part 3. Configmap + Secrets
---
- Создаем CM и приписываем его в деплоймент (`/etc/config`)
- Создаем секреты. Для конвертации из base64:
```
echo -n 'admin' | base64     # → YWRtaW4=
echo -n 'secret' | base64    # → c2VjcmV0
```
- Прокидываем их в деплоймент