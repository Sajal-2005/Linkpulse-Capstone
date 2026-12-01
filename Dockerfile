# syntax=docker/dockerfile:1.7
# LinkPulse multi-stage image: base -> test -> runtime.
ARG PYTHON_VERSION=3.12

FROM python:${PYTHON_VERSION}-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
RUN groupadd --system --gid 10001 linkpulse \
 && useradd --system --uid 10001 --gid linkpulse --no-create-home linkpulse
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

FROM base AS test
RUN pip install --no-cache-dir pytest==8.4.2 bandit==1.8.6 ruff==0.14.3
COPY pytest.ini ./
COPY app ./app
COPY migrations ./migrations
COPY tests ./tests
USER 10001
CMD ["python", "-m", "pytest", "-q"]

FROM base AS runtime
ARG APP_VERSION=1.0.0
ARG GIT_SHA=local
ARG BUILD_DATE=unknown
ENV APP_VERSION=${APP_VERSION} \
    GIT_SHA=${GIT_SHA} \
    BUILD_DATE=${BUILD_DATE} \
    PORT=8090
COPY --chown=10001:10001 app ./app
COPY --chown=10001:10001 migrations ./migrations
COPY --chown=10001:10001 wsgi.py ./
USER 10001
EXPOSE 8090
HEALTHCHECK --interval=15s --timeout=3s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8090/health/live', timeout=2).status == 200 else 1)"
CMD ["gunicorn", "wsgi:app", \
     "--bind", "0.0.0.0:8090", \
     "--workers", "1", \
     "--threads", "8", \
     "--timeout", "30", \
     "--graceful-timeout", "20", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
