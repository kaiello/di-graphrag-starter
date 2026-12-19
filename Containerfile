# Python 3.12-slim-bookworm (linux/amd64)
FROM docker.io/library/python@sha256:782412e85d0f0984994c290652577d4018aff08145c85b262bb63dc0c7522254

WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: -r requirements.txt \
    && python -m pip check \
    && chown 65534:65534 /app
COPY ingest.py test_ingest.py ./
COPY fixtures/manifest.json ./fixtures/
USER 65534:65534
CMD ["python", "-B", "-m", "ingest"]
