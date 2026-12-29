.PHONY: install migrate backup upgrade seed test lint check format run

install:
	uv venv .venv
	uv pip install --python .venv/bin/python -r requirements.txt

migrate:
	FLASK_APP=main.py uv run flask db migrate -m "Update database"

backup:
	FLASK_APP=main.py uv run flask backup

upgrade: backup
	FLASK_APP=main.py uv run flask db upgrade

seed: upgrade
	FLASK_APP=main.py uv run flask seed

test:
	uv run pytest -v

lint:
	uv run ruff check .
	uv run ruff format --check .

check: lint test

format:
	uv run ruff format .

run:
	uv run python main.py
