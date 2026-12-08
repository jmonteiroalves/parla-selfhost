.PHONY: install test lint run deploy

install:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt

test:
	.venv/bin/pytest -q

lint:
	.venv/bin/ruff check .
	.venv/bin/ruff format --check .

run:
	.venv/bin/uvicorn app.main:app --reload

deploy:
	./infra/deploy.sh $(PROJECT_ID)
