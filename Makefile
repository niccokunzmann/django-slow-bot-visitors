.PHONY: dev test lint format messages waf-tests

# the packages, the hooks of pre-commit and the recording of the prompts of AI agents
dev:
	uv sync
	uv run pre-commit install
	uv run pre-commit run --hook-stage manual prepare-ai-repository || true

# the tests of this package and of django-waf, also with the middleware of this package
test:
	uv run python -m django_slow_bot_visitors.testsuite

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff check --fix .
	uv run ruff format .

# compile the translations of src/django_slow_bot_visitors/locale (written by hand: few texts)
messages:
	for language in de es; do uv run pybabel compile -d src/django_slow_bot_visitors/locale -D django -l $$language; done

# copy the tests of the installed django-waf into waf/ after its pin changes
waf-tests:
	uv run python scripts/vendor_waf_tests.py
