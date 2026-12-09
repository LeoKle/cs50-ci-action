FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

RUN apt-get update && apt-get install -y git clang valgrind && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY src/ ./src
COPY pyproject.toml .
COPY uv.lock .

RUN uv sync --frozen --no-cache
ENV PATH="/app/.venv/bin:$PATH"

ENTRYPOINT ["python", "/app/src/main.py"]