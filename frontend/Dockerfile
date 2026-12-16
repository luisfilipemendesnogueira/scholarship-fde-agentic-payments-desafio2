# syntax=docker/dockerfile:1
FROM node:24.22.3-bookworm-slim AS dependencies
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

FROM dependencies AS development
COPY --chown=node:node frontend/ ./
RUN chown node:node /app
USER node
EXPOSE 8080
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "8080"]

FROM dependencies AS build
COPY frontend/ ./
ARG VITE_COGNITO_CLIENT_ID=geb355b9p04bpn3je207muk8r
ARG VITE_COGNITO_REGION=us-east-1
ENV VITE_BUYER_API_URL=/api
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.28-alpine AS production
COPY --from=build /app/dist /usr/share/nginx/html
COPY docker/frontend.conf.template /etc/nginx/templates/default.conf.template
ENV BUYER_API_HOST=c92i8asi3a.execute-api.us-east-1.amazonaws.com \
    SELLER_API_HOST=iesmv4v8hj.execute-api.us-east-1.amazonaws.com \
    NGINX_ENVSUBST_FILTER="BUYER_API_HOST|SELLER_API_HOST"
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s \
    CMD wget -q -O /dev/null http://127.0.0.1:8080/healthz || exit 1
