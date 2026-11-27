.PHONY: setup check test dev seed css migrate
TAILWIND_VERSION := 4.1.11
CSS_IN := src/postloop/web/static/src.css
CSS_OUT := src/postloop/web/static/app.css

setup:
	uv sync
	scripts/setup_db.sh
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

dev: css
	FAKE_MODE=1 DRY_RUN=1 uv run uvicorn postloop.main:app --reload --port 8000

seed:
	@echo "seed: nothing yet (M0-06)"

migrate:
	@echo "migrate: nothing yet (M0-02)"
