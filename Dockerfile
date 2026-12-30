FROM ghcr.io/astral-sh/uv:0.13-python3.11-trixie-slim
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH"

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY src src
COPY migrations migrations
COPY scripts scripts
COPY data data
RUN uv sync --locked --no-dev

EXPOSE 8080
CMD ["uvicorn", "zethus.app:app", "--host", "0.0.0.0", "--port", "8080"]
