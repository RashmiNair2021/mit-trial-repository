# syntax=docker/dockerfile:1
# StartupConnect API / worker image (CPU only; no GPU required)
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
# Optional: behind a TLS-intercepting proxy, pass its CA as a build secret
#   docker build --secret id=extra_ca,src=/path/to/ca.crt ...
# The secret is only mounted for this step and is not stored in the image.
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -f /run/secrets/extra_ca ]; then export PIP_CERT=/run/secrets/extra_ca; fi; \
    pip install -r requirements.txt
COPY . .
# Strip Windows line endings (CRLF) in case the repository was checked out on Windows
RUN sed -i 's/\r$//' /app/docker-entrypoint.sh
RUN useradd --create-home --uid 10001 sc && mkdir -p /data/storage && chown -R sc /app /data
USER sc
ENV SC_STORAGE_DIR=/data/storage
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/api/meta/health', timeout=4).status == 200 else 1)"
ENTRYPOINT ["sh", "/app/docker-entrypoint.sh"]
CMD ["api"]
