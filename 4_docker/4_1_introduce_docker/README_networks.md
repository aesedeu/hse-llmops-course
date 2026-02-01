# 4.1 Introduce docker

## Bridge network (linux only, could be used Parallels or Virtual Box)
```bash
# На ВМ запускаем контейнер
docker run -it --rm -p 80:80 nginx:latest
# чтобы узнать адрес в LAN
ip a 

# На хосте дергаем ВМ
curl 192.168.1.XX
```

## Macvlan network
```bash
# На ВМ (вместо 'eth0' должна быть сеть, соответствующая 192 из 'ip a')
docker network create -d macvlan \
  --subnet=192.168.1.0/24 \
  --gateway=192.168.1.1 \
  -o parent=eth0 macvlan_net

docker run -d --name nginx-macvlan --network macvlan_net --ip 192.168.1.100 nginx

# Чтобы узнать адрес на ВМ
docker inspect nginx-macvlan | grep IPAddress

# Чтобы узнать адрес с хоста
ip neigh | grep 'REACHABLE'

# Теперь можно вызвать НО ТОЛЬКО НЕ С ВМ
curl 192.168.1.100
```

## Host network
```bash
# Запуск контейнера в host-сети (без проброса портов)
docker run --rm --name nginx-host --network host nginx

# Контейнер НЕ получает отдельный IP
docker inspect nginx-host | grep -i networkmode

# Nginx слушает порт 80 НА САМОЙ ВМ
ss -tulpn | grep :80

# IP = IP самой ВМ
ip a | grep 192.168.1

# Можно вызвать:
#  - с ВМ
#  - с хоста (macOS)
#  - с любого устройства в LAN
# НЕ ЗАБЫВАЕМ ЧТО МОЖЕТ БЫТЬ ВКЛЮЧЕН ФАЕРВОЛЛ 'ufw'
curl 192.168.1.X
```

Для сравнения
| Свойство / Направление | bridge        | host               | macvlan     |
| ---------------------- | ------------- | ------------------ | ----------- |
| Host → container       | ✅ (через -p)  | ✅                  | ❌           |
| Container → host       | ✅             | ✅                  | ❌           |
| LAN → container        | ❌             | как хост           | ✅           |
| Container → LAN        | ✅             | как хост           | ✅           |
| Отдельный IP           | ✅ (внутр.)    | ❌                  | ✅           |
| Port mapping           | ✅             | ❌                  | ❌           |
| Use case               | default / NAT | perf / low latency | legacy / L2 |

```markdown
LAN 192.168.1.0/24
+-----------------+        +--------------------+
| macOS / Host    |        | Ubuntu VM          |
| 192.168.1.10    |        | 192.168.1.53       |
+--------+--------+        +---------+----------+
         |                           |
         |        Host network       |
         |-------------------------->|
         |                          [nginx-host]
         |                           IP = 192.168.1.53
         |                           L2 = host
         |                           Port = 80 on VM
         |
         |        Bridge network
         |------------------------\
         |                         \
         |                         [nginx-bridge]
         |                         IP = 172.17.0.2
         |                         Port = 8080 (mapped)
         |                         L2 = NAT inside VM
         |
         |        Macvlan network
         |------------------------\
         |                         \
         |                         [nginx-macvlan]
         |                         IP = 192.168.1.100
         |                         L2 = separate device
         |                         Port = 80
         |
         v
Other LAN devices (192.168.1.X)
- Can reach macvlan container directly
- Can reach host network container
- Cannot reach bridge container directly (needs port mapping)
```



## Containers
```bash
# simple nginx with static
    docker run -it --rm -p 80:80 nginx:latest
docker run -it --rm -p 80:80 -v ./nginx_container_1/index.html:/usr/share/nginx/html/index.html nginx:latest

# nginx as load balancer
docker network create nginx_network
docker run -d --name nginx_static_1 --network nginx_network -v ./nginx_container_1/index.html:/usr/share/nginx/html/index.html nginx:latest
docker run -d --name nginx_static_2 --network nginx_network -v ./nginx_container_2/index.html:/usr/share/nginx/html/index.html nginx:latest
docker run -d --name nginx_balancer --network nginx_network -p 80:80 -v ./nginx_balancer/nginx.conf:/etc/nginx/nginx.conf nginx:latest

# or docker compose
docker compose up -d
```