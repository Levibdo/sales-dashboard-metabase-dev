#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

source tests/project.sh
ANALYTICS_PASSWORD=$(random_hex)
READER_PASSWORD=$(random_hex)
export READER_PASSWORD
METADATA_ADMIN_PASSWORD=$(random_hex)
METABASE_PASSWORD=$(random_hex)
MB_ENCRYPTION_SECRET_KEY=$(random_hex)
MB_SESSION_SECRET_KEY=$(random_hex)
export MB_ENCRYPTION_SECRET_KEY MB_SESSION_SECRET_KEY
export ANALYTICS_PASSWORD METADATA_ADMIN_PASSWORD METABASE_PASSWORD
start_project dashboard-test "${1:-}"
"${compose[@]}" up --build -d --wait --wait-timeout 420

query() {
    "${compose[@]}" exec -T "$1" sh -c \
        'psql -X -v ON_ERROR_STOP=1 -At -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<<"$2"
}

check_services() {
    for service in analytics metadata; do
        id=$("${compose[@]}" ps -q "$service")
        [[ -n "$id" && -z "$(docker port "$id")" ]]
        [[ "$(docker network inspect --format '{{.Internal}}' "${project}_$service")" == true ]]
        [[ "$(query "$service" 'SHOW server_version_num')" == 160016 ]]
    done
    [[ "$("${compose[@]}" port metabase 3000)" == 127.0.0.1:3000 ]]
    curl --noproxy '*' -fsS http://127.0.0.1:3000/api/health |
        python3 -c 'import json,sys; assert json.load(sys.stdin)["status"] == "ok"'
    [[ "$(query metadata "SELECT NOT (rolsuper OR rolcreatedb OR rolcreaterole) FROM pg_roles WHERE rolname='metabase_app'")" == t ]]
    [[ "$(query metadata "SELECT to_regclass('public.databasechangelog') IS NOT NULL")" == t ]]
    [[ "$(query metadata "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname='citext')")" == t ]]
    echo "PostgreSQL, permissões, portas e API do Metabase conferidos."
}

check_services
# Só no projeto e no volume novos deste teste. A API deve estar sem administrador.
export LOCAL_UID="$(id -u)" LOCAL_GID="$(id -g)"
export SALES_INPUT="$PWD/examples/sales.csv" SALES_OUTPUT="$PWD/output/$project"
mkdir -p "$SALES_OUTPUT"
"${compose[@]}" build loader model
"${compose[@]}" run --rm --no-deps -T loader
"${compose[@]}" run --rm --no-deps -T model sample
[[ "$(docker port "$("${compose[@]}" ps -q metabase)" 3000/tcp)" == 127.0.0.1:3000 ]]
query analytics "CREATE DATABASE sales_annual"
"${compose[@]}" run --rm --no-deps -T --entrypoint python model - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
from generate import generate
from src.load import load
from src.source import classify, extract
from src.model import refresh

with TemporaryDirectory() as tmp:
    load(classify(extract(generate(Path(tmp)))), "sales_annual")
    print(refresh("annual", "sales_annual"))
PY
query analytics "$(cat tests/control.sql)" | PYTHONPATH=. python3 tests/verify_metabase.py

check_logs() {
    "${compose[@]}" logs --no-color | python3 -c '
import os, sys
keys = ("ANALYTICS_PASSWORD", "READER_PASSWORD", "METADATA_ADMIN_PASSWORD",
        "METABASE_PASSWORD", "MB_ENCRYPTION_SECRET_KEY", "MB_SESSION_SECRET_KEY")
secrets = [os.environ[key] for key in keys]
if any(secret in line for line in sys.stdin for secret in secrets):
    sys.exit("Segredo encontrado nos logs de serviço.")'
}
check_logs
for service in analytics metadata; do
    query "$service" "CREATE TABLE smoke_marker (label text PRIMARY KEY); INSERT INTO smoke_marker VALUES ('$service');"
done
"${compose[@]}" up -d --force-recreate --wait --wait-timeout 420
check_services
for service in analytics metadata; do
    [[ "$(query "$service" 'SELECT label FROM smoke_marker')" == "$service" ]]
done
check_logs
[[ "$(query analytics 'SELECT count(*) FROM analytics.v_items')" == 11 ]]
[[ "$(query metadata "SELECT count(*) FROM report_dashboard WHERE name='Vendas · Desempenho comercial' AND NOT archived")" == 1 ]]
echo "Persistência dos dois volumes confirmada."
