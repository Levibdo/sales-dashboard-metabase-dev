# Compartilhado apenas pelos scripts de teste executados na raiz.
random_hex() { python3 -c 'import secrets; print(secrets.token_hex(24))'; }

cleanup_project() {
    local status=$?
    trap - EXIT
    trap '' HUP INT TERM
    # Inclui eventuais contêineres avulsos interrompidos antes do --rm.
    local ids
    if ids=$(docker ps -aq --filter "label=com.docker.compose.project=$project" \
                         --filter "label=com.docker.compose.oneoff=True") && [[ -n "$ids" ]]; then
        docker rm -f $ids >/dev/null || echo "Confira os avulsos de $project" >&2
    fi
    "${compose[@]}" --profile manual down --remove-orphans ||
        echo "Limpeza incompleta. Inspecione $project." >&2
    exit "$status"
}

start_project() {
    case "$1" in loading|dashboard-test) ;; *) return 2 ;; esac
    local token
    token=$(random_hex)
    [[ $token =~ ^[0-9a-f]{48}$ ]] || return 2
    project="$1-${token:0:20}"
    readonly project
    compose=(docker compose --env-file /dev/null -p "$project" -f compose.yaml)
    readonly -a compose
    echo "Projeto isolado $project"
    trap cleanup_project EXIT
    trap 'exit 129' HUP
    trap 'exit 130' INT
    trap 'exit 143' TERM
    "${compose[@]}" --profile manual config -q
    if [[ ${2:-} == --test-failure ]]; then
        "${compose[@]}" up -d --wait --wait-timeout 120 analytics
        exit 47
    fi
}
