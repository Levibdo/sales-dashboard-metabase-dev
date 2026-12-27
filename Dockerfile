FROM postgres:16.16-alpine AS metadata
COPY --chmod=644 metadata.sql /docker-entrypoint-initdb.d/01-metadata.sql

FROM python:3.12.14-slim AS generator
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN --mount=type=secret,id=ca_bundle,target=/etc/ssl/certs/ca-certificates.crt \
    python -m pip install --no-cache-dir -r requirements.txt && python -m pip check
COPY --chmod=644 generate.py .
USER 10001:10001
CMD ["python", "generate.py"]

FROM generator AS loader
USER root
COPY requirements-loader.txt .
RUN --mount=type=secret,id=ca_bundle,target=/etc/ssl/certs/ca-certificates.crt \
    python -m pip install --no-cache-dir -r requirements-loader.txt && python -m pip check
COPY src/ src/
COPY sql/ sql/
RUN chmod 755 src sql && chmod 644 src/*.py sql/*.sql
USER 10001:10001
CMD ["python", "-m", "src.load", "/input/sales.csv", "--output", "/output"]

FROM loader AS test
COPY --chown=10001:10001 examples/sales.csv examples/
COPY --chown=10001:10001 tests/test_*.py tests/
CMD ["python", "-m", "unittest", "discover", "-s", "tests", "-v"]
