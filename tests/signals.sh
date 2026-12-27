#!/usr/bin/env bash
# Simula falha do daemon e sinais sem criar nenhum recurso Docker.
set -euo pipefail
cd "$(dirname "$0")/.."
for pair in HUP:129 INT:130 TERM:143; do
    status=0
    result=$(bash -eu -c '
        source tests/project.sh
        docker() {
            case "$1" in
                ps) return 0 ;;
                compose)
                    if [[ "$*" == *" down "* ]]; then
                        echo "$*"
                        return 91
                    fi ;;
                *) exit 92 ;;
            esac
        }
        start_project loading
        kill -s "$1" "$$"
    ' bash "${pair%:*}") || status=$?
    [[ $status == "${pair#*:}" ]]
    project=$(awk 'NR == 1 {print $3}' <<<"$result")
    [[ $project =~ ^loading-[0-9a-f]{20}$ ]]
    [[ "$result" == *" -p $project -f compose.yaml --profile manual down --remove-orphans" ]]
    echo "$pair preservado na simulação."
done
