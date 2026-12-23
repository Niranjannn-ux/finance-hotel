#!/usr/bin/env bash
set -euo pipefail

# Setup PostgreSQL database and user for Hotel Financial Management System
DB_NAME="${DB_NAME:-hotel_finance_db}"
DB_USER="${DB_USER:-hotel_finance_user}"
DB_PASSWORD="${DB_PASSWORD:-hotel_finance_pass}"

PSQL_BIN="${PSQL_BIN:-psql}"
if ! command -v "$PSQL_BIN" >/dev/null 2>&1; then
  if [ -x "/opt/homebrew/opt/postgresql@16/bin/psql" ]; then
    PSQL_BIN="/opt/homebrew/opt/postgresql@16/bin/psql"
  elif [ -x "/opt/homebrew/opt/postgresql@17/bin/psql" ]; then
    PSQL_BIN="/opt/homebrew/opt/postgresql@17/bin/psql"
  fi
fi

"$PSQL_BIN" -d postgres -v ON_ERROR_STOP=1 <<SQL
DO \$\$
BEGIN
   IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '${DB_USER}') THEN
      CREATE ROLE ${DB_USER} WITH LOGIN PASSWORD '${DB_PASSWORD}';
   ELSE
      ALTER ROLE ${DB_USER} WITH PASSWORD '${DB_PASSWORD}';
   END IF;
END
\$\$;
ALTER ROLE ${DB_USER} CREATEDB;
SQL

if ! "$PSQL_BIN" -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='${DB_NAME}'" | grep -q 1; then
  "$PSQL_BIN" -d postgres -c "CREATE DATABASE ${DB_NAME} OWNER ${DB_USER};"
fi

"$PSQL_BIN" -d "${DB_NAME}" -c "GRANT ALL PRIVILEGES ON DATABASE ${DB_NAME} TO ${DB_USER};"
"$PSQL_BIN" -d "${DB_NAME}" -c "GRANT ALL ON SCHEMA public TO ${DB_USER};"
echo "PostgreSQL database '${DB_NAME}' and role '${DB_USER}' are ready."
