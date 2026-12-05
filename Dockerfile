FROM node:22-alpine AS frontend-build
WORKDIR /frontend
COPY apps/frontend/package*.json ./
RUN npm ci
COPY apps/frontend/ ./
ARG VITE_API_BASE_URL=http://127.0.0.1:8100
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

FROM nginx:alpine AS frontend
COPY --from=frontend-build /frontend/dist/ /usr/share/nginx/html/
EXPOSE 80

FROM python:3.12-slim AS backend
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY apps/ ./apps/
COPY rag/ ./rag/
EXPOSE 8000 8100
CMD ["uvicorn", "apps.copilot.main:app", "--host", "0.0.0.0", "--port", "8100"]
