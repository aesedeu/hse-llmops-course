# Упражнения 1.5. Kubernetes

Шесть коротких заданий, на каждое 5–8 минут. Кластер не нужен: команды `kubectl ... --dry-run=client -o yaml`
и `kubectl set ... --local` работают без кластера, остальное решается на бумаге.
Нужен только `kubectl` (macOS: `brew install kubectl`, Linux: пакет `kubectl` из репозитория Kubernetes).

---

## Упражнение 1. Пишем Deployment

Сгенерируйте манифест Deployment для `nginx:1.27-alpine` с тремя репликами и портом 80, затем добавьте ресурсы:
requests — `cpu 100m`, `memory 64Mi`; limits — `cpu 250m`, `memory 128Mi`.

```bash
kubectl create deployment web --image=nginx:1.27-alpine --replicas=3 --port=80 --dry-run=client -o yaml > web.yaml
```

Ресурсы можно дописать руками или командой `kubectl set resources -f web.yaml --local ... -o yaml`.

Ответьте на вопросы:
1. Какая метка у подов и в каких двух местах манифеста она записана?
2. Что будет, если в `template.metadata.labels` поменять `app: web` на `app: website`, а `selector` не трогать?
3. Сколько CPU гарантированно получит каждый под? Что значит `100m`?

<details>
<summary>Решение</summary>

```bash
kubectl create deployment web --image=nginx:1.27-alpine --replicas=3 --port=80 --dry-run=client -o yaml > web.yaml
kubectl set resources -f web.yaml --local \
  --requests=cpu=100m,memory=64Mi --limits=cpu=250m,memory=128Mi -o yaml > web2.yaml
cat web2.yaml
```

Реальный вывод:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  labels:
    app: web
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  strategy: {}
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
      - image: nginx:1.27-alpine
        name: nginx
        ports:
        - containerPort: 80
        resources:
          limits:
            cpu: 250m
            memory: 128Mi
          requests:
            cpu: 100m
            memory: 64Mi
status: {}
```

1. Метка `app: web`. Она записана в `spec.selector.matchLabels` (каких подов считать своими) и в
   `spec.template.metadata.labels` (какую метку ставить новым подам). Ещё одна копия в `metadata.labels` —
   это метка самого Deployment, на подбор подов она не влияет.
2. API-сервер не примет манифест: метки шаблона должны подходить под `selector`. Ошибка будет примерно такой:
   `selector does not match template labels`. Иначе Deployment создавал бы поды, которые сам же не видит.
3. 100m — это 100 миллиядер, то есть 0,1 ядра CPU. Столько scheduler резервирует на ноде под каждый под;
   больше 250m (четверти ядра) контейнер не получит — его притормозят.
</details>

---

## Упражнение 2. Service и метки: найдите ошибки

Сначала сгенерируйте Service, который принимает запросы на порт 80 и отправляет их на порт 8000 подов `chat-api`:

```bash
kubectl create service clusterip chat-api --tcp=80:8000 --dry-run=client -o yaml
```

Теперь коллега прислал два манифеста. Сервис не отвечает: `curl chat-api` из другого пода висит или получает отказ.

```yaml
# deployment (фрагмент)
spec:
  selector:
    matchLabels: { app: chat-api }
  template:
    metadata:
      labels: { app: chat-api }
    spec:
      containers:
      - name: api
        image: myrepo/chat-api:1.0
        ports:
        - containerPort: 8000      # uvicorn слушает 8000
---
apiVersion: v1
kind: Service
metadata:
  name: chat-api
spec:
  selector:
    app: chat_api
  ports:
  - port: 80
    targetPort: 8080
```

Найдите две ошибки. Какой командой проверить первую из них на живом кластере? Какое DNS-имя у сервиса,
если он в namespace `prod`?

<details>
<summary>Решение</summary>

Реальный вывод генератора:

```yaml
apiVersion: v1
kind: Service
metadata:
  labels:
    app: chat-api
  name: chat-api
spec:
  ports:
  - name: 80-8000
    port: 80
    protocol: TCP
    targetPort: 8000
  selector:
    app: chat-api
  type: ClusterIP
status:
  loadBalancer: {}
```

Ошибки в присланном Service:
1. `selector: app: chat_api` — подчёркивание вместо дефиса. Ни один под не подходит, у Service нет адресов подов.
   Проверка: `kubectl get endpointslices -l kubernetes.io/service-name=chat-api` (или `kubectl get endpoints chat-api`) —
   список адресов пустой.
2. `targetPort: 8080`, а приложение слушает 8000. Даже после исправления метки запросы придут на закрытый порт
   и получат `connection refused`. Нужно `targetPort: 8000`.

Исправленный Service — как в выводе генератора: `selector: app: chat-api`, `port: 80`, `targetPort: 8000`.

DNS-имя: `chat-api.prod.svc.cluster.local`. Из подов того же namespace `prod` хватает короткого `chat-api`.
</details>

---

## Упражнение 3. Secret — это не шифрование

Создайте манифест секрета с токеном Hugging Face (значение тестовое) и посмотрите, что в нём лежит:

```bash
kubectl create secret generic hf-token --from-literal=token=hf_test123 --dry-run=client -o yaml
```

1. Раскодируйте значение поля `token` одной командой.
2. Можно ли хранить такой манифест в публичном git-репозитории?
3. Напишите фрагмент контейнера, который передаёт этот секрет в переменную окружения `HF_TOKEN`.

<details>
<summary>Решение</summary>

Реальный вывод:

```yaml
apiVersion: v1
data:
  token: aGZfdGVzdDEyMw==
kind: Secret
metadata:
  name: hf-token
```

1. ```bash
   echo aGZfdGVzdDEyMw== | base64 -d      # → hf_test123
   ```
   В обратную сторону: `echo -n hf_test123 | base64` → `aGZfdGVzdDEyMw==`. Флаг `-n` нужен, чтобы не закодировать
   перевод строки.
2. Нет. base64 — это кодировка, а не шифрование: любой раскодирует значение одной командой.
   Секреты создают в кластере отдельно и ограничивают к ним доступ, а в git кладут только манифесты без значений.
3. ```yaml
   containers:
   - name: vllm
     image: vllm/vllm-openai
     env:
     - name: HF_TOKEN
       valueFrom:
         secretKeyRef:
           name: hf-token      # имя Secret
           key: token          # ключ внутри data
   ```
</details>

---

## Упражнение 4. Rolling update: сколько подов во время обновления

В Deployment `replicas: 6` и стратегия:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 2
    maxUnavailable: 1
```

1. Сколько подов максимум может существовать во время обновления? Сколько минимум должно быть готово?
2. То же для семинарского `part_2/deployment.yaml`: `replicas: 4`, `maxSurge: 1`, `maxUnavailable: 0`.
3. Напишите команды: сменить образ контейнера `app` на `myrepo/app:2.0`, дождаться конца выкатки, откатиться.
4. Что станет со старым ReplicaSet после обновления?

<details>
<summary>Решение</summary>

1. Максимум `6 + 2 = 8` подов (maxSurge — сколько можно поднять сверх replicas).
   Минимум готовых `6 − 1 = 5` (maxUnavailable — сколько можно потерять).
2. Максимум `4 + 1 = 5`, минимум готовых `4 − 0 = 4`. Сервис ни на секунду не теряет ёмкость,
   но обновление идёт по одному поду.
3. ```bash
   kubectl set image deployment/<имя> app=myrepo/app:2.0
   kubectl rollout status deployment/<имя>
   kubectl rollout undo deployment/<имя>
   ```
   `app` в `set image` — имя контейнера, а не Deployment.
4. Старый ReplicaSet не удаляется: его уменьшают до 0 подов и хранят. Поэтому `rollout undo` работает быстро —
   Kubernetes просто снова увеличивает старый ReplicaSet. История видна в `kubectl rollout history`.
</details>

---

## Упражнение 5. HPA: считаем реплики

HPA с целью 60% CPU, `minReplicas: 1`, `maxReplicas: 8`. Формула:
`желаемые реплики = ceil(текущие реплики × текущая загрузка / целевая)`.

Посчитайте, сколько реплик поставит HPA:
- a) 2 реплики, средняя загрузка 150%;
- b) 5 реплик, загрузка 20%;
- c) 3 реплики, загрузка 200%.

Затем ответьте: у пода `requests.cpu: 200m`, а потребляет он 300m. Какую загрузку в процентах увидит HPA?
И напишите манифест такого HPA для Deployment `web`.

<details>
<summary>Решение</summary>

- a) 2 × 150 / 60 = 5,0 → **5 реплик**.
- b) 5 × 20 / 60 = 1,67 → ceil → **2 реплики**. Уменьшать HPA будет не сразу, а после окна стабилизации
  (по умолчанию 5 минут).
- c) 3 × 200 / 60 = 10 → но `maxReplicas: 8` → **8 реплик**.

Загрузка считается от `requests`: 300m / 200m = **150%**. Поэтому без `requests` HPA по CPU не работает.

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: web
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web
  minReplicas: 1
  maxReplicas: 8
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 60
```

Это тот же манифест, что `part_5_autoscaling/hpa.yaml`, только с другими числами.
</details>

---

## Упражнение 6. Пробы для LLM и разбор статусов

**Часть 1.** Сервер модели грузит веса до 6 минут, потом отвечает `200` на `GET /health` порта 8000.
Подберите `startupProbe` с `periodSeconds: 10`. Какой `failureThreshold` нужен? Что будет, если оставить только
`livenessProbe` с `periodSeconds: 10` и `failureThreshold: 3`?

**Часть 2.** Что случилось с каждым подом и какой командой это проверить?

```text
NAME                     READY   STATUS             RESTARTS      AGE
api-7d9c8b6f5d-2xkqp     0/1     Pending            0             4m
api-7d9c8b6f5d-8hj2l     0/1     ImagePullBackOff   0             3m
worker-5f6b7c8d9-qq4zn   0/1     CrashLoopBackOff   5 (40s ago)   6m
vllm-6c7d8e9f0-abcde     0/1     Running            0             2m
```

<details>
<summary>Решение</summary>

**Часть 1.** Время на старт = `periodSeconds × failureThreshold`. Нужно не меньше 360 секунд: 360 / 10 = 36.
Берём с запасом, например 40 (400 секунд):

```yaml
startupProbe:
  httpGet: { path: /health, port: 8000 }
  periodSeconds: 10
  failureThreshold: 40
readinessProbe:
  httpGet: { path: /health, port: 8000 }
  periodSeconds: 5
livenessProbe:
  httpGet: { path: /health, port: 8000 }
  periodSeconds: 10
```

Только с `livenessProbe` (10 × 3 = 30 секунд) kubelet решит, что процесс завис, и перезапустит контейнер,
не дождавшись загрузки весов. Загрузка начнётся заново, и под уйдёт в `CrashLoopBackOff`.

**Часть 2.**
- `Pending` — scheduler не нашёл ноду: не хватает CPU, памяти или GPU, либо не подошли метки ноды.
  Смотрим `kubectl describe pod api-7d9c8b6f5d-2xkqp`, раздел Events (`Insufficient cpu` и т. п.).
- `ImagePullBackOff` — образ не скачался: опечатка в имени или теге, нет доступа к registry.
  Тоже `kubectl describe pod ...` → Events.
- `CrashLoopBackOff` — контейнер стартует и падает, kubelet перезапускает его со всё большей паузой.
  Причину ищем в логах прошлого запуска: `kubectl logs worker-5f6b7c8d9-qq4zn --previous`.
- `Running`, но `0/1` — процесс запущен, но проба ещё не прошла (startup или readiness), трафик на под не идёт.
  Для vLLM это нормально первые минуты, пока грузятся веса. `kubectl describe pod ...` покажет `Startup probe failed`
  или `Readiness probe failed`.
</details>
