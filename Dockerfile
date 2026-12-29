# Etapa 1: compilar el panel web
FROM node:22-alpine AS panel
WORKDIR /panel
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Etapa 2: API
FROM python:3.12-slim
RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=panel /panel/dist ./frontend/dist
# Versión desplegada, visible en la pantalla "Sistema".
ARG GIT_COMMIT=""
ENV NEXLOG_COMMIT=$GIT_COMMIT
# Sin privilegios de root
RUN useradd --system --uid 10001 nexlog
USER nexlog
EXPOSE 8000
# Los servicios de hosting indican el puerto en PORT.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
