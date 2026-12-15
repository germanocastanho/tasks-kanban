.PHONY: install migrate upgrade seed test lint format run

install:
	uv venv .venv
	uv pip install --python .venv/bin/python -r requirements.txt

migrate:
	FLASK_APP=main.py uv run flask db migrate -m "Update database"

upgrade:
	FLASK_APP=main.py uv run flask db upgrade

seed:
	FLASK_APP=main.py uv run flask seed

test:
	uv run pytest -v

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff format .

run:
	uv run python main.py
