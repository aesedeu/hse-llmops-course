# Протоколы сетевого взаимодействия, модель OSI + TCP/IP

## Зачем ML инженеру знать сети?
В LLMOps сеть участвует в каждом шаге:
- REST / gRPC API для инференса
- Streaming токенов
- Взаимодействие микросервисов (FastAPI ↔ vLLM ↔ Triton)
- Kubernetes, Ingress, Service, LoadBalancer
- Мониторинг и логирование

**❗ 80% продакшн-проблем LLM — это сеть, таймауты и лимиты**

## Модель TCP/IP
| Уровень        | Примеры                      |
| -------------- | ---------------------------- |
| Application    | HTTP, HTTPS, gRPC, WebSocket |
| Transport      | TCP, UDP                     |
| Internet       | IP                           |
| Network Access | Ethernet, Wi-Fi              |

**📌 LLM-инженер в основном работает с Application + Transport**

## Network access level

Проверка устройств в сети
```bash
arp -a
>>  
? (169.254.169.254) at (incomplete) on en0 [ethernet]
? (192.168.96.30) at 2e:7a:d7:a9:4e:31 on en0 ifscope [ethernet]
? (192.168.96.101) at (incomplete) on en0 ifscope [ethernet]
? (192.168.96.105) at (incomplete) on en0 ifscope [ethernet]
? (192.168.96.120) at (incomplete) on en0 ifscope [ethernet]
? (192.168.96.145) at (incomplete) on en0 ifscope [ethernet]
? (192.168.96.164) at (incomplete) on en0 ifscope [ethernet]
? (192.168.97.16) at (incomplete) on en0 ifscope [ethernet]
? (192.168.97.58) at 82:14:5e:a4:97:74 on en0 ifscope [ethernet]
? (192.168.97.93) at (incomplete) on en0 ifscope [ethernet]
```

Когда Network Access реально виноват:
| Симптом             | Возможная причина |
| ------------------- | ----------------- |
| Random timeouts     | Link flapping     |
| Медленный gRPC      | MTU mismatch      |
| Пакеты теряются     | Dropped frames    |
| Под не видит сервис | ARP / CNI         |


## 2. Internet layer
```bash
nslookup hse.ru
>>
Server:		192.168.111.254
Address:	192.168.111.254#53

Non-authoritative answer:
Name:	hse.ru
Address: 178.248.234.104
```

Трассировка пути:
```bash
traceroute theverge.com
>>
traceroute: Warning: theverge.com has multiple addresses; using 151.101.193.91
traceroute to theverge.com (151.101.193.91), 64 hops max, 40 byte packets
 1  192.168.111.254 (192.168.111.254)  5.180 ms  5.305 ms  3.109 ms
 2  10.158.230.223 (10.158.230.223)  4.644 ms  5.554 ms  5.978 ms
```

Пингование адреса
```bash
ping -c 10 localhost
>>
PING localhost (127.0.0.1): 56 data bytes
64 bytes from 127.0.0.1: icmp_seq=0 ttl=64 time=0.144 ms
64 bytes from 127.0.0.1: icmp_seq=1 ttl=64 time=0.299 ms
64 bytes from 127.0.0.1: icmp_seq=2 ttl=64 time=0.356 ms
64 bytes from 127.0.0.1: icmp_seq=3 ttl=64 time=0.469 ms
```

Типичные проблемы
| Симптом            | Причина                   |
| ------------------ | ------------------------- |
| Timeout            | TCP backlog / лимиты      |
| 502                | Ingress ↔ backend         |
| Медленный стриминг | HTTP вместо gRPC          |
| Разрывы            | keep-alive / idle timeout |

## 3. Transport Layer: TCP и UDP
TCP — основной транспорт для LLM. Характеристики:
- Надёжный
- Гарантия доставки
- Контроль порядка пакетов
- Контроль перегрузки

Используется в:
- HTTP / HTTPS
- gRPC
- WebSocket
- SSE

Проверка доступности порта
```bash
nc -vz localhost 80 # tcp
nc -vzu localhost 80 # udp
telnet localhost 80
```

## 4. Application Layer
### 4.1 HTTP / HTTPS
Где используется:
- REST API инференса
- OpenAI-совместимые эндпоинты
- Health-checks

```bash
curl http://localhost:8000/health
>> {"status": "ok"}

curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-2",
    "messages": [{"role": "user", "content": "Hello"}]
  }'
```

### 4.2 Streaming поверх HTTP
Применим для SSE.
```bash
curl -N http://localhost:8000/stream
```
`N` - отключение буфферизации


### 4.3 gRPC
https://github.com/fullstorydev/grpcurl

```bash
grpcurl -plaintext localhost:50051 list
>> llm.InferenceService

grpcurl -plaintext \
  -d '{"prompt":"Hello"}' \
  localhost:50051 llm.InferenceService/Generate
```

### 4.4 Websocket
Где используется:
- streaming токенов
- чат-интерфейсы
- realtime UI
```bash
wscat -c ws://localhost:8000/ws
```

## Пример схемы LLM инференса
```bash
Client
 ↓ HTTP/gRPC
Ingress
 ↓ TCP
FastAPI
 ↓ gRPC
vLLM
 ↓ CUDA
GPU
```