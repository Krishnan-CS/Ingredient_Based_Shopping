# Backend image: the exact toolchain from conda-lock.yml (generated from environment.yml).
#   dev  - source bind-mounted at /app by compose; uvicorn --reload
#   prod - source copied in; runs as the image's non-root user
FROM mambaorg/micromamba:2 AS base
COPY --chown=$MAMBA_USER:$MAMBA_USER conda-lock.yml /tmp/conda-lock.yml
RUN micromamba install -y -n base -f /tmp/conda-lock.yml && micromamba clean --all --yes
ARG MAMBA_DOCKERFILE_ACTIVATE=1
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend
WORKDIR /app/backend
EXPOSE 8000

FROM base AS dev
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload", "--reload-dir", "/app/backend/app"]

FROM base AS prod
COPY --chown=$MAMBA_USER:$MAMBA_USER backend /app/backend
COPY --chown=$MAMBA_USER:$MAMBA_USER src/data /app/src/data
USER $MAMBA_USER
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
