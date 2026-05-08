FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Установка зависимостей
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

# Копирование проекта
COPY . .

# Создание папки для БД и статики
RUN mkdir -p /app/db /app/staticfiles /app/media

# Сборка статических файлов
RUN python manage.py collectstatic --noinput

EXPOSE 8000

# Запуск через gunicorn
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]
