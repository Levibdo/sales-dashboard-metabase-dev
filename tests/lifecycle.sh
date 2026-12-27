#!/usr/bin/env bash
# Executa os testes reais e verifica o estado do Docker após o EXIT.
set -euo pipefail
cd "$(dirname "$0")/.."
case "${1:-}" in loading|smoke) script="tests/$1.sh" ;; *) exit 2 ;; esac

verify_exit() {
    local expected=$1 status=0 project label containers networks volumes
    shift
    # Encaminha a saída ao terminal e captura apenas o nome anunciado.
    project=$(bash "$script" "$@" |
        awk '{print > "/dev/stderr"} /^Projeto isolado / {print $3}') || status=$?
    if [[ $status != "$expected" ]]; then
        echo "Saída $status, esperada $expected" >&2
        if (( status == 0 )); then exit 1; fi
        exit "$status"
    fi
    [[ $project =~ ^(loading|dashboard-test)-[0-9a-f]{20}$ ]]
    label="label=com.docker.compose.project=$project"
    containers=$(docker ps -aq --filter "$label")
    networks=$(docker network ls -q --filter "$label")
    volumes=$(docker volume ls -q --filter "$label")
    [[ -z "$containers" && -z "$networks" && "$volumes" == *"${project}_sales_data"* ]]
    if [[ "$script" == tests/smoke.sh && $expected == 0 ]]; then
        [[ "$volumes" == *"${project}_metadata_data"* ]]
    fi
    echo "$project • saída $status, volumes preservados, sem redes ou contêineres."
}

verify_exit 47 --test-failure
verify_exit 0
