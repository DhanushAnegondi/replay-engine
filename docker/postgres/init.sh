#!/bin/bash
# Runs once on a fresh volume: one role and database per consumer, passwords from the environment.
set -euo pipefail
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" \
  -v airflow_pw="$AIRFLOW_DB_PASSWORD" -v warehouse_pw="$WAREHOUSE_PASSWORD" <<'SQL'
create role airflow login password :'airflow_pw';
create database airflow owner airflow;
create role warehouse login password :'warehouse_pw';
create database warehouse owner warehouse;
SQL
