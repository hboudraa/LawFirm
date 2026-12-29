FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_SETTINGS_MODULE=config.settings.prod

# مكتبات Pango لإنشاء PDF العربي (WeasyPrint) + أدوات PostgreSQL 17 الرسمية للنسخ الاحتياطي.
# يجب أن يطابق pg_dump/pg_restore إصدار الخادم (postgres:17)، وإلا يرفض pg_dump العمل.
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl gnupg lsb-release postgresql-common \
        libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b fonts-noto-core \
    && /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y \
    && apt-get install -y --no-install-recommends postgresql-client-17 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements/ requirements/
RUN pip install --no-cache-dir -r requirements/prod.txt
COPY . .

RUN useradd --create-home --uid 1000 app \
    && mkdir -p /app/media_private /app/staticfiles /app/backups && chown -R app:app /app
USER app
EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py collectstatic --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --timeout 180 --access-logfile -"]
