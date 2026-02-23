# Запуск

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

### Docker compose
```bash
# Запускаем проект
docker compose up -d
```
- Проходим в бразуер на localhost:80 и видим что при обновлении страницы меняются версии
- При отключении одного и backend-контейнеров nginx исключает его из форвард пути

### Мониторинг
- Создаем в графане коннект до `prometheus`
- Node exporter id дашборда: 1860
- nginx id дашборда: 12767