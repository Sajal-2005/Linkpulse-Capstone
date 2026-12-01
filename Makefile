# LinkPulse — developer shortcuts.
SHELL := /bin/bash
PY := .venv/bin/python
PIP := .venv/bin/pip

.PHONY: help install test lint fmt up down logs seed smoke obs report clean

help:
	@echo "install  create .venv and install application + report dependencies"
	@echo "test     run the full pytest suite (needs PostgreSQL)"
	@echo "lint     ruff + bandit"
	@echo "up       start the Compose stack (app + db)"
	@echo "obs      start app + Prometheus + Grafana + ELK"
	@echo "seed     load demonstration data"
	@echo "smoke    end-to-end HTTP checks"
	@echo "report   regenerate docs/report/LinkPulse_Capstone_Report.pdf"

install:
	python3 -m venv .venv
	$(PIP) install -q -r requirements.txt -r requirements-dev.txt

test:
	$(PY) -m pytest -q

lint:
	.venv/bin/ruff check app tests scripts
	.venv/bin/bandit -q -r app

fmt:
	.venv/bin/ruff check --fix app tests

up:
	docker compose up -d --build

down:
	docker compose down --remove-orphans

logs:
	docker compose logs -f app

seed:
	DATABASE_URL=postgresql://linkpulse:$${POSTGRES_PASSWORD:-linkpulse-local}@127.0.0.1:5432/linkpulse scripts/seed.sh

smoke:
	scripts/smoke.sh

obs:
	docker compose --profile observability up -d

report:
	$(PY) docs/report/build_report.py

clean:
	rm -rf .pytest_cache reports logs .coverage
