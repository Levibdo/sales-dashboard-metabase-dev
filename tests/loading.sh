#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source tests/project.sh
ANALYTICS_PASSWORD=$(random_hex)
READER_PASSWORD=$(random_hex)
export READER_PASSWORD
export ANALYTICS_PASSWORD
# Compose resolve o arquivo inteiro. Os serviços de metadados não são iniciados.
export METADATA_ADMIN_PASSWORD=unused METABASE_PASSWORD=unused
export MB_ENCRYPTION_SECRET_KEY=unused MB_SESSION_SECRET_KEY=unused
start_project loading "${1:-}"
args=()
if [[ -n "${CA_BUNDLE:-}" ]]; then
    args+=(--secret "id=ca_bundle,src=$CA_BUNDLE")
fi
docker build "${args[@]}" --target test -t "$project-check" .
"${compose[@]}" up -d --wait --wait-timeout 120 analytics
docker run --rm --label "com.docker.compose.project=$project" --label com.docker.compose.oneoff=True --network "${project}_analytics" -e ANALYTICS_PASSWORD \
    -e READER_PASSWORD -e DASHBOARD_TEST=isolated "$project-check"

# Executar o serviço real com a amostra, sem montar a pasta privada do projeto.
docker build "${args[@]}" --target loader -t "$project-loader" .
export LOCAL_UID="$(id -u)" LOCAL_GID="$(id -g)"
export SALES_INPUT="$PWD/examples/sales.csv" SALES_OUTPUT="$PWD/output/$project"
mkdir -p "$SALES_OUTPUT"
before=$(sha256sum "$SALES_INPUT")
for attempt in 1 2; do
    "${compose[@]}" run --no-deps --rm -T loader
    python3 - "$attempt" <<'PY'
import json
import os
import sys
from pathlib import Path

folders = list(Path(os.environ["SALES_OUTPUT"]).iterdir())
assert len(folders) == int(sys.argv[1])
insertions = []
for folder in folders:
    summary = json.loads((folder / "summary.json").read_text())
    assert summary == dict(run_id=folder.name, read=11, accepted=11, rejected=0,
                           duplicates=0, inserted=summary["inserted"],
                           unchanged=11-summary["inserted"])
    assert (folder / "rejected.csv").read_text() == "record_number,field,reason\n"
    insertions.append(summary["inserted"])
assert sorted(insertions) == ([11] if len(folders) == 1 else [0, 11])
PY
done
[[ "$(sha256sum "$SALES_INPUT")" == "$before" ]]
for query in sql/monthly.sql sql/categories.sql; do
    "${compose[@]}" exec -T analytics psql -X -v ON_ERROR_STOP=1 -U sales_admin -d sales < "$query"
done
