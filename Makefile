.PHONY: up down logs check test-int test-spark test-dags

-include .env

.env:
	cp .env.example .env
	echo "AIRFLOW_UID=$$(id -u)" >> .env

up: .env
	mkdir -p dags src dq sql data logs
	docker compose up -d --build --wait

down:
	docker compose down

logs:
	docker compose logs -f --tail=100

check:
	uv run ruff check .
	uv run pytest tests/unit -q

test-int:
	TEST_ADMIN_DSN=postgresql://postgres:$(POSTGRES_PASSWORD)@localhost:5433/postgres uv run pytest tests/integration -q

test-spark:
	docker compose exec -T airflow-scheduler python -m pytest /opt/airflow/tests/spark -q

test-dags:
	docker compose exec -T airflow-scheduler python -m pytest /opt/airflow/tests/dags -q
