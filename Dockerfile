# --- CSS: Tailwind standalone CLI, no Node project ---
FROM debian:bookworm-slim AS css
ARG TAILWIND_VERSION=4.1.11
ARG TARGETARCH
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && curl -fsSL -o /usr/local/bin/tailwindcss \
       https://github.com/tailwindlabs/tailwindcss/releases/download/v${TAILWIND_VERSION}/tailwindcss-linux-$([ "$TARGETARCH" = arm64 ] && echo arm64 || echo x64) \
    && chmod +x /usr/local/bin/tailwindcss
WORKDIR /build
COPY src/postloop/web/static/src.css static/src.css
COPY src/postloop/web/templates templates
RUN tailwindcss -i static/src.css -o static/app.css --minify

# --- app ---
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.8 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 PATH="/app/.venv/bin:$PATH"
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
COPY migrations ./migrations
COPY alembic.ini ./
RUN uv sync --frozen --no-dev
COPY --from=css /build/static/app.css src/postloop/web/static/app.css
# the directory exists in the image so the shared volume starts out owned by the app user
RUN useradd --create-home app && mkdir -p /app/.fake-storage && chown -R app /app
USER app
EXPOSE 8000
# Caddy is the only client of port 8000, so its X-Forwarded-For is trusted (login limits per address).
CMD ["uvicorn", "postloop.main:app", "--host", "0.0.0.0", "--port", "8000", "--forwarded-allow-ips", "*"]
