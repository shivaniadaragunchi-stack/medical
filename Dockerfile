FROM node:22-alpine AS frontend-builder

WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
ARG VITE_API_BASE_URL=/api/v1
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    nginx \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /etc/nginx/sites-enabled/default /etc/nginx/conf.d/default.conf

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/backend/requirements.txt

COPY backend/ /app/backend/
COPY --from=frontend-builder /frontend/dist /usr/share/nginx/html
COPY deploy/nginx-cloudrun.conf.template /etc/nginx/templates/cloudrun.conf.template
COPY deploy/cloudrun-start.sh /app/cloudrun-start.sh

RUN sed -i 's/\r$//' /app/cloudrun-start.sh && chmod +x /app/cloudrun-start.sh

EXPOSE 8080

CMD ["/app/cloudrun-start.sh"]
