# Backend image: Django API + pipeline workers.
FROM python:3.11-slim

# libgomp1 = OpenMP runtime required by LightGBM (the Decider).
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgomp1 build-essential curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV DJANGO_SETTINGS_MODULE=config.settings \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    PYTHONIOENCODING=utf-8

EXPOSE 8011

# Apply migrations then serve. --fake-initial lets the schema that ships in the
# seed dump coexist with Django's migration state (no-op on a fresh DB).
CMD ["sh", "-c", "python manage.py migrate --fake-initial && python manage.py runserver 0.0.0.0:8011"]
