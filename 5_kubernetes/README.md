
## 1. Выполняем сборку образа и пуш его в репозиторий
```bash
docker build --tag=aesedeu/nginx-hse-ai:1.0 --file=Dockerfile .
docker push aesedeu/nginx-hse-ai:1.0

# для локального запуска можно выполнить
docker run --rm -p 80:80 aesedeu/nginx-hse-ai:1.0
```

## 2. Создание pod'ов
```bash
cd part_1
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
kubectl apply -f ingress.yaml
```

Создаем replicaset:
```bash
kubectl apply -f replicaset.yaml
```
Видим что сразу создается указанное количество pod.

## 3. Deployment + service
```bash
cd part_2
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml
```
Видим что 


- Запуск minikube
```minikube start --vm-driver=docker --cpus=2 --memory=4G --nodes=4```
- Проверка адреса minikube
```minikube ip```
- Установка аддона
```minikube addons enable ingress```
- Запускаем сущности из директории (под + сервис + ингресс)
```kubectl apply -f .```
- Открываем туннель (для macOS) для Ingress
```minikube tunnel```
- Дописываем в `/etc/hosts`:
```
192.168.49.2            hse-ai.ru
127.0.0.1               hse-ai.ru
```

Переходим в бразуер на адрес и видим nginx

# 3
- Удаляем под и видим что теперь ошибка 503 в браузере
- Поднимаем под и видим что все еще недоступен
- Нам поможет RS, поднимаем его и видим что у нас 4 пода (1 из POD и 3 из RS). Прилетают разные ответы
- Удаляем старый под и видим что он автоматически возвращается
- Теперь применяем деплоймент. Можно удалить RS (перемещаем его и под в `move_after_use`)
- Смотрим ревизию деплоймента `kubectl rollout history deployment/hse-deployment`
- Меняем образ контейнера, видим постепенно обновление контейнеров
- Пробуем выполнить откат (при это файл деплоймента не будет изменен) `kubectl rollout undo deployment hse-deployment`
- Создаем CM и приписываем его в деплоймент (`/etc/config`)
- Создаем секреты. Для конвертации из base64:
```
echo -n 'admin' | base64     # → YWRtaW4=
echo -n 'secret' | base64    # → c2VjcmV0
```
- Прокидываем их в деплоймент

# 4
Можно дополнительно создать еще один деплоймент, приклеить к нему сервис и прокинуть его на ингресс на отдельный путь