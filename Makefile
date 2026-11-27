.PHONY: setup check test dev seed css migrate
TAILWIND_VERSION := 4.1.11
CSS_IN := src/postloop/web/static/src.css
CSS_OUT := src/postloop/web/static/app.css

setup:
	uv sync
	scripts/setup_db.sh
	@# own keys for this checkout; never a built-in default (see .env.example)
	[ -f .env ] || uv run python -c "import secrets; from cryptography.fernet import Fernet; print('SECRET_KEY=' + secrets.token_urlsafe(32)); print('MASTER_KEY=' + Fernet.generate_key().decode())" > .env
	$(MAKE) css

check: css
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy
	uv run pytest

test:
	uv run pytest $(ARGS)

css: .bin/tailwindcss
	.bin/tailwindcss -i $(CSS_IN) -o $(CSS_OUT) --minify

.bin/tailwindcss:
	mkdir -p .bin
	curl -fsSL -o $@ https://github.com/tailwindlabs/tailwindcss/releases/download/v$(TAILWIND_VERSION)/tailwindcss-linux-x64
	chmod +x $@

dev: css migrate seed
	@echo "web, worker and CSS watcher; Ctrl+C stops all three"
	trap 'kill 0' EXIT; \
	.bin/tailwindcss -i $(CSS_IN) -o $(CSS_OUT) --watch & \
	FAKE_MODE=1 DRY_RUN=1 uv run python -m postloop.worker & \
	FAKE_MODE=1 DRY_RUN=1 uv run uvicorn postloop.main:app --reload --port 8000 & \
	wait

seed:
	FAKE_MODE=1 uv run python -m postloop.seed

migrate:
	uv run alembic upgrade head
