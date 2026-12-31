FROM node:24-alpine AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /bin/uv
WORKDIR /srv
ENV UV_LINK_MODE=copy PYTHONUNBUFFERED=1 PATH="/srv/.venv/bin:$PATH"
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-cache
# Where the voice model finds the CUDA library installed by uv.
ENV LD_LIBRARY_PATH=/srv/.venv/lib/python3.12/site-packages/nvidia/cublas/lib
COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app
COPY --from=frontend /frontend/dist ./frontend/dist
# The named volume starts with the owner of this folder.
RUN useradd --system pigbot && install -d -o pigbot /models
USER pigbot
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
