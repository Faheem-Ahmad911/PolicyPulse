# PolicyPulse web: builds the React UI and serves it with NGINX, which also proxies
# /api to the api-gateway replicas (config mounted from nginx/nginx.conf by compose).

# ---- 1. Build the static UI ----
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# Production builds always use the real API on the same origin (never the mock)
ENV VITE_USE_MOCK=false \
    VITE_API_BASE=
RUN npm run build

# ---- 2. Serve it ----
FROM nginx:1.27.3-alpine
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
