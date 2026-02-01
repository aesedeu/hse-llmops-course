# Протоколы сетевого взаимодействия, модель OSI + TCP/IP

## Зачем ML инженеру знать сети?
В LLMOps сеть участвует в каждом шаге:
- REST / gRPC API для инференса
- Streaming токенов
- Взаимодействие микросервисов (FastAPI ↔ vLLM ↔ Triton)
- Kubernetes, Ingress, Service, LoadBalancer
- Мониторинг и логирование

**❗ 50% продакшн-проблем LLM — это сеть, таймауты и лимиты**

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

### Как рассчитать количество устройств в сети по маске
```markdown
/24
Биты: 11111111.11111111.11111111.00000000
       ← 24 бита сети → ← 8 бит хостов →

Всего адресов: 2^8 = 256
Используемых хостов: 256 - 2 = 254

Пример: 192.168.1.0/24
  Сетевой:     192.168.1.0
  Хосты:       192.168.1.1 — 192.168.1.254
  Широковещ.:  192.168.1.255

/16
Биты: 11111111.11111111.00000000.00000000
       ← 16 бит сети → ← 16 бит хостов →

Всего адресов: 2^16 = 65 536
Используемых хостов: 65 536 - 2 = 65 534

Пример: 10.0.0.0/16
  Хосты: 10.0.0.1 — 10.0.255.254

/8
Биты: 11111111.00000000.00000000.00000000
       ← 8 бит сети → ← 24 бита хостов →

Всего адресов: 2^24 = 16 777 216
Используемых хостов: 16 777 214

Пример: 10.0.0.0/8 (частная сеть по RFC 1918)
  Хосты: 10.0.0.1 — 10.255.255.254

/19
Биты: 11111111.11111111.11100000.00000000
       ← 19 бит сети → ← 13 бит хостов →

Всего адресов: 2^13 = 8 192
Используемых хостов: 8 192 - 2 = 8 190

Пример: 172.16.32.0/19
  Хосты: 172.16.32.1 — 172.16.63.254

пример расчета для /19:
IP: 172.16.32.0/19

Бинарный вид:
172 = 10101100
16  = 00010000
32  = 00100000  ← третий октет
0   = 00000000

Полный адрес:
10101100.00010000.00100000.00000000
↑───────── 19 бит сети ────────↑↑──── 13 бит хостов ────↑
         (8+8+3)                    (5+8)

ipcalc 192.168.1.0/24
>>>
ipcalc 192.168.1.0/19                                                                                                                                           ✔  19:01:42
Address:   192.168.1.0          11000000.10101000.000 00001.00000000
Netmask:   255.255.224.0 = 19   11111111.11111111.111 00000.00000000
Wildcard:  0.0.31.255           00000000.00000000.000 11111.11111111
=>
Network:   192.168.0.0/19       11000000.10101000.000 00000.00000000
HostMin:   192.168.0.1          11000000.10101000.000 00000.00000001
HostMax:   192.168.31.254       11000000.10101000.000 11111.11111110
Broadcast: 192.168.31.255       11000000.10101000.000 11111.11111111
Hosts/Net: 8190                  Class C, Private Internet
```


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
dig hse.ru any +trace

traceroute -T -4 theverge.com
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

# Практика
```bash
# 1. Свои сетевые интерфейсы и адреса
ip addr show          # или ifconfig (устаревшее)
# → найти свой локальный IP (обычно 192.168.x.x или 10.x.x.x)

# 2. Сетевые настройки: шлюз и DNS
ip route show         # шлюз по умолчанию (default via ...)
cat /etc/resolv.conf  # DNS-серверы

# 3. Таблица ARP: кто в локальной сети
arp -a                # или ip neigh show
fping -g 10.8.0.0/24 2>/dev/null | grep alive
telnet 10.8.0.2 62078

# 4. Проверка доступности хоста (ICMP)
ping -c 4 8.8.8.8     # 4 пакета к Google DNS
# → RTT, потеря пакетов

# 5. Кто «гасит» пакеты? (маршрутизация)
traceroute 8.8.8.8    # Linux
# или
traceroute -I 8.8.8.8 # macOS (использует ICMP вместо UDP)

# 6. Проверка фильтрации портов (если пинг проходит, а веб — нет)
nc -zv 8.8.8.8 53     # проверка открыт ли порт 53 (DNS) через TCP

# 7. DNS-запросы «вручную»
nslookup ya.ru        # простой запрос
dig ya.ru             # подробный вывод (показать секции: QUESTION, ANSWER, AUTHORITY)
dig ya.ru +trace      # как рекурсивно ищется ответ от корня

# 8. HTTP «без браузера»
curl -v https://ya.ru 2>&1 | head -30  # -v = verbose, покажет TCP handshake + TLS + заголовки

# 9. Проверка сертификата (безопасность прикладного уровня)
openssl s_client -connect ya.ru:443 -servername ya.ru 2>&1 | grep -A 10 "Certificate chain"
```