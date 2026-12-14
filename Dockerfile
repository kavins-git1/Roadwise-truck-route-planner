FROM node:22-alpine AS frontend
WORKDIR /app
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY manage.py .
COPY server/ server/
COPY --from=frontend /app/dist frontend/dist
RUN python manage.py collectstatic --noinput && useradd --system --user-group roadwise
USER roadwise
EXPOSE 8000
CMD ["sh", "-c", "gunicorn server.wsgi:application --bind 0.0.0.0:${PORT:-8000} --worker-class gthread --threads 4 --timeout 110"]
