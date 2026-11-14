# Семинар 1.5. Kubernetes: от пода до автоскейлинга

В этой практике проходим путь от одного пода до автоскейлинга: Service, ReplicaSet, Deployment, пробы и HPA.
Кластер — minikube из трёх нод на ноутбуке.
Все команды выполняются из каталога `5_kubernetes`.

## Что понадобится

- **ПО:** Docker Desktop (на Linux — Docker Engine), `minikube`, `kubectl`, `make`.
  `helm` скрипт поставит сам, если его нет; на семинаре он не нужен.
- **Ресурсы:** кластер просит 3 CPU и 8 ГБ памяти на ноду. В Docker Desktop выделите столько памяти, сколько получится
  (Settings → Resources); если не хватает, см. «Если что-то не работает».
- **Интернет:** нужен для скачивания образов (`aesedeu/nginx-hse-ai:1.0`, `nginx`, `ubuntu:24.04`, `busybox`, `php:8.3-apache`).
- **GPU не нужен.**
- **Файлы:** `Makefile`, `scripts/01_minikube.sh`, `part_1/`, `part_2/`, `part_5_autoscaling/`, `part_6_probes/`.

## Подготовка

```bash
cd 5_kubernetes
MINIKUBE_DRIVER=docker make setup     # ВНИМАНИЕ: удаляет старый кластер minikube и создаёт новый из 3 нод
kubectl get nodes                     # ждём 3 × Ready

# под-«зонд»: из него будем ходить curl'ом внутри кластера
kubectl apply -f part_1/ubuntu_pod.yaml
kubectl wait --for=condition=Ready pod/ubuntu --timeout=120s
kubectl exec ubuntu -- sh -c "apt-get update -qq && apt-get install -y -qq curl"   # в образе ubuntu curl нет
```

`make setup` запускает `scripts/01_minikube.sh`: `minikube start --nodes 3`, затем аддоны `ingress`, `metrics-server`
и `dashboard`. Для семинара важен `metrics-server` — без него не заработает HPA.

Ожидаемый вывод `kubectl get nodes`:

```text
NAME           STATUS   ROLES           AGE   VERSION
minikube       Ready    control-plane   3m    v1.3x.x
minikube-m02   Ready    <none>          2m    v1.3x.x
minikube-m03   Ready    <none>          2m    v1.3x.x
```

Удобно держать открытыми два терминала: в первом команды, во втором `kubectl get ... -w` (наблюдение).

---

## Шаг 1. Поды и их адреса

Запускаем два пода с одинаковой меткой `app: frontend` и обращаемся к ним по IP.

```bash
kubectl apply -f part_1/pod_1.yaml -f part_1/pod_2.yaml
kubectl get pods -o wide
```

Что увидим (IP и ноды у вас будут другие):

```text
NAME        READY   STATUS    RESTARTS   AGE   IP           NODE
hse-pod-1   1/1     Running   0          20s   10.244.1.3   minikube-m02
hse-pod-2   1/1     Running   0          20s   10.244.2.3   minikube-m03
ubuntu      1/1     Running   0          5m    10.244.1.2   minikube-m02
```

Обращаемся к поду по его IP из пода `ubuntu` (подставьте IP из своей таблицы):

```bash
kubectl exec ubuntu -- sh -c "curl -s 10.244.1.3 | grep Pod:"
```

```text
        <!-- <div class="version">Pod: hse-pod-1</div> -->
```

У каждого пода свой IP, и поды видят друг друга напрямую, даже если стоят на разных нодах.
Имя пода попадает в страницу из переменной окружения `POD_NAME` — так мы дальше увидим, какой под ответил.
Но IP пода временный: удалим под — новый получит другой адрес. Поэтому дальше нужен Service.

## Шаг 2. Service — один адрес для группы подов

```bash
kubectl apply -f part_1/service.yaml
kubectl get endpoints hse-service
kubectl exec ubuntu -- sh -c 'for i in 1 2 3 4 5 6; do curl -s hse-service | grep Pod:; done'
```

Что увидим:

```text
NAME          ENDPOINTS                     AGE
hse-service   10.244.1.3:80,10.244.2.3:80   5s

        <!-- <div class="version">Pod: hse-pod-2</div> -->
        <!-- <div class="version">Pod: hse-pod-1</div> -->
        <!-- <div class="version">Pod: hse-pod-1</div> -->
        <!-- <div class="version">Pod: hse-pod-2</div> -->
        ...
```

(`kubectl get endpoints` может напечатать предупреждение, что Endpoints устарели в пользу EndpointSlice, — это нормально.)

Открываем сайт со своего ноутбука, без Ingress и `/etc/hosts`:

```bash
kubectl port-forward svc/hse-service 8080:80     # держим открытым, в браузере http://localhost:8080; Ctrl-C — остановить
```

Service нашёл поды по метке `app: frontend` и делит между ними запросы. Обращаемся по имени
`hse-service` — его разрешает DNS кластера (полное имя `hse-service.default.svc.cluster.local`).
`port-forward` — способ заглянуть в сервис с ноутбука; в проде вход снаружи делают через Ingress или Gateway.

## Шаг 3. ReplicaSet — самовосстановление

```bash
kubectl apply -f part_1/replicaset.yaml        # replicas: 4, selector app: frontend
kubectl get pods -l app=frontend --show-labels
```

```text
NAME           READY   STATUS    RESTARTS   AGE   LABELS
hse-pod-1      1/1     Running   0          8m    app=frontend
hse-pod-2      1/1     Running   0          8m    app=frontend
hse-rs-7xkq2   1/1     Running   0          10s   app=frontend
hse-rs-p9mzd   1/1     Running   0          10s   app=frontend
```

Подов четыре, а не шесть: ReplicaSet посчитал своими уже существующие `hse-pod-1/2` (метка совпала)
и создал только два. Теперь удаляем под и смотрим во втором терминале:

```bash
kubectl get pods -l app=frontend -w            # второй терминал
kubectl delete pod hse-pod-1                   # первый терминал
```

```text
hse-pod-1      1/1     Terminating   0          9m
hse-rs-4bn8w   0/1     Pending       0          0s
hse-rs-4bn8w   0/1     ContainerCreating   0    0s
hse-rs-4bn8w   1/1     Running       0          3s
```

Можно ещё масштабировать: `kubectl scale rs hse-rs --replicas=6` → подов станет шесть.

Это и есть декларативная модель. Мы сказали «нужно 4 пода с меткой frontend», контроллер увидел три
и сам создал недостающий. Человек в этом не участвует.

## Шаг 4. Deployment — обновление и откат

```bash
kubectl apply -f part_2/deployment.yaml -f part_2/service.yaml   # 4 пода nginx:latest, метка app: backend
kubectl rollout status deployment/hse-deployment-2
kubectl get rs -l app=backend
```

Меняем образ — начинается выкатка (во втором терминале удобно держать `kubectl get pods -l app=backend -w`):

```bash
kubectl set image deployment/hse-deployment-2 hse-pod-backend=nginx:1.27-alpine
kubectl rollout status deployment/hse-deployment-2
```

```text
Waiting for deployment "hse-deployment-2" rollout to finish: 1 out of 4 new replicas have been updated...
Waiting for deployment "hse-deployment-2" rollout to finish: 2 out of 4 new replicas have been updated...
...
deployment "hse-deployment-2" successfully rolled out
```

```bash
kubectl get rs -l app=backend          # два ReplicaSet: новый с 4 подами, старый с 0
kubectl rollout history deployment/hse-deployment-2
kubectl rollout undo deployment/hse-deployment-2
```

```text
NAME                          DESIRED   CURRENT   READY   AGE
hse-deployment-2-5d8f7c9b6    4         4         4       40s
hse-deployment-2-6b7c4d9f8    0         0         0       3m

REVISION  CHANGE-CAUSE
1         <none>
2         <none>

deployment.apps/hse-deployment-2 rolled back
```

На каждую версию образа Deployment создаёт свой ReplicaSet. Благодаря `maxUnavailable: 0, maxSurge: 1`
в манифесте во время выкатки всегда работают минимум 4 пода, а всего их не больше 5. Откат меняет кластер,
но не файл `deployment.yaml` — в проде правят YAML в git и делают `apply`.

## Шаг 5. Пробы: «готов?» и «жив?»

```bash
kubectl apply -f part_6_probes/
kubectl get pods readiness-demo liveness-demo -w
```

Что увидим (время примерное):

```text
NAME             READY   STATUS    RESTARTS      AGE
readiness-demo   0/1     Running   0             5s     ← nginx ещё «грузит веса», трафика нет
liveness-demo    1/1     Running   0             5s
readiness-demo   1/1     Running   0             24s    ← startupProbe прошла, под готов
liveness-demo    1/1     Running   1 (1s ago)    77s    ← файл удалён, liveness упала 3 раза, контейнер перезапущен
```

```bash
kubectl describe pod readiness-demo | grep -i probe     # в Events видно «Startup probe failed» в первые ~20 с
```

`readiness-demo` первые ~20 секунд `Running`, но `0/1` — пока startupProbe не прошла, под не получает
трафик и его не перезапускают. Так же ведёт себя под с LLM, только загрузка длится минуты.
`liveness-demo` через 30 секунд удаляет проверяемый файл, проба падает три раза подряд, kubelet перезапускает
контейнер, `RESTARTS` растёт. Первый рестарт — примерно через 75 секунд после старта.

## Шаг 6. HPA — автоскейлинг по CPU

```bash
kubectl apply -f part_5_autoscaling/          # Deployment php-apache (requests cpu 200m) + Service + HPA (цель 50%, 1…5 реплик)
kubectl get hpa php-apache -w                  # второй терминал
```

В третьем терминале даём нагрузку:

```bash
kubectl run -it --rm load --image=busybox --restart=Never -- \
  /bin/sh -c "while true; do wget -q -O- http://php-apache; done"
```

Что увидим (числа примерные):

```text
NAME         REFERENCE               TARGETS              MINPODS   MAXPODS   REPLICAS   AGE
php-apache   Deployment/php-apache   cpu: <unknown>/50%   1         5         1          20s
php-apache   Deployment/php-apache   cpu: 0%/50%          1         5         1          60s
php-apache   Deployment/php-apache   cpu: 248%/50%        1         5         1          90s
php-apache   Deployment/php-apache   cpu: 248%/50%        1         5         5          105s
php-apache   Deployment/php-apache   cpu: 61%/50%         1         5         5          2m
```

Первую минуту `TARGETS` — `<unknown>`, metrics-server ещё не собрал данные. Дальше HPA считает
`ceil(реплики × текущая / целевая)`: при 248% от одной реплики выходит ceil(4,96) = 5, это и максимум.
Проценты считаются от `requests`, поэтому без `requests` HPA не работает. Останавливаем нагрузку (Ctrl-C) —
реплики вернутся к одной не сразу, а через 5–7 минут: по умолчанию HPA ждёт 5 минут перед уменьшением.

## Уборка

```bash
kubectl delete -f part_5_autoscaling -f part_6_probes -f part_2 -f part_1 --ignore-not-found
minikube delete          # если кластер больше не нужен
```

---

## Если что-то не работает

1. **`make setup` падает с ошибкой про память или CPU.** Docker Desktop выделил меньше ресурсов, чем просит скрипт.
   Поднимите кластер вручную с меньшими числами:
   `minikube start --driver docker --nodes 3 --cpus 2 --memory 3G && minikube addons enable metrics-server`.
2. **Под в `ImagePullBackOff`.** Нет интернета или Docker Hub ограничил скачивания. `kubectl describe pod <имя>` → Events.
   Можно заранее скачать образ на хост и загрузить в кластер: `docker pull ubuntu:24.04 && minikube image load ubuntu:24.04`.
3. **Под в `Pending`.** Не хватает ресурсов на нодах. `kubectl describe pod <имя>` покажет `Insufficient cpu/memory`;
   удалите лишнее (например, ReplicaSet из шага 3: `kubectl delete -f part_1/replicaset.yaml`).
4. **HPA долго показывает `<unknown>`.** Подождите 1–2 минуты. Если не помогло — проверьте metrics-server:
   `kubectl top pods`; при ошибке включите аддон: `minikube addons enable metrics-server`.
5. **`port-forward` пишет `address already in use`.** Порт 8080 занят — возьмите другой: `kubectl port-forward svc/hse-service 18080:80`.
