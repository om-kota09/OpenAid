# OpenAid API. Build from the repository root:
#   docker build -f apps/api/Dockerfile -t openaid-api .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY apps/api/requirements.lock ./
RUN pip install -r requirements.lock
COPY apps/api/ ./
RUN pip install --no-deps . && rm -rf build
# Synthetic demo fixture for staging and demo mode only. Production mode refuses the demo dataset.
COPY data/fixtures/demo.json /app/fixtures/demo.json

RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin openaid
USER openaid

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=4)"]
CMD ["uvicorn", "openaid_api.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
