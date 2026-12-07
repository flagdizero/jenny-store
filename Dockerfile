# Immagine della bottega: Python slim, dipendenze bloccate da uv.lock, utente non root,
# filesystem in sola lettura a runtime (vedi docker-compose.yml). Stesso schema di jenny-gateway.
#
# Le immagini sono fissate per digest (gli stessi del gateway, letti il 16/10/2026). Per aggiornarle:
#   docker buildx imagetools inspect python:3.12-slim   (riga «Digest:»)
ARG PYTHON_IMAGE=python:3.12-slim@sha256:a6e34c598f2467ed0e9a8d349809fcd8b5c603269512df273a0bb1784edc11b1
FROM ghcr.io/astral-sh/uv:0.11.33@sha256:77280f2f771df71f90786c314fe1bbc1e023feac652969bbf139c280babf2eb7 AS uv
FROM ${PYTHON_IMAGE} AS build
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra server

FROM ${PYTHON_IMAGE}
RUN groupadd --system --gid 10001 store && useradd --system --uid 10001 --gid store --no-create-home store \
 && mkdir -p /data && chown store:store /data
COPY --from=build /opt/venv /opt/venv
WORKDIR /app
# Solo le chiavi pubbliche: la privata di prova resta nel repo, quelle vere sul Mac.
COPY keys/*.pub.pem /app/keys/
COPY server/store_server /app/store_server
ENV PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    STORE_DATA_DIR=/data STORE_KEYS_DIR=/app/keys STORE_SECRETS_DIR=/run/secrets
USER store
EXPOSE 8000 8001
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4).status == 200 else 1)"]
CMD ["python", "-m", "store_server"]
