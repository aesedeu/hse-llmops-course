FROM node:22-alpine AS build
WORKDIR /ui
COPY package*.json .
RUN npm ci --no-fund --no-audit
COPY . .
RUN npm run build
FROM nginx:1.31
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /ui/dist /usr/share/nginx/html
