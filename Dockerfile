FROM node:24-bookworm-slim AS assets
WORKDIR /build
COPY package.json package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY frontend ./frontend
COPY vite.config.ts tsconfig.json ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.11.6 AS uv
FROM python:3.13.18-slim AS runtime
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PATH="/app/.venv/bin:$PATH" \
    DJANGO_DEBUG=0 PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY manage.py ./
COPY ortida ./ortida
COPY templates ./templates
COPY locale ./locale
COPY tools/compile_catalogs.py ./tools/compile_catalogs.py
COPY --from=assets /build/static/build ./static/build
RUN python tools/compile_catalogs.py && DJANGO_DEBUG=1 python manage.py collectstatic --noinput \
    && useradd --uid 10001 --create-home ortida \
    && mkdir -p /app/media/private && chown -R ortida:ortida /app/media
USER ortida
EXPOSE 8000
CMD ["sh", "-c", "exec gunicorn ortida.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 2 --timeout 60 --access-logfile - --access-logformat '%(m)s %(s)s %(D)s' --error-logfile -"]
