#!/usr/bin/env bash
# Copia il progetto sull'host e avvia la suite.
# Uso: scripts/deploy.sh [setup]   (setup = prepara anche utente, cartelle e firewall)
# Variabili: ARR_HOST (default easy@easy-server), ARR_SSH_OPTS, SUDO_PASS (se sudo chiede la password)
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
host="${ARR_HOST:-easy@easy-server}"
dest="/opt/attaccateARR"
ssh_opts=(${ARR_SSH_OPTS:-})

[ -f "$root/.env" ] || { echo "manca .env: copia .env.example e adattalo"; exit 1; }

sudo_cmd='sudo'
[ -n "${SUDO_PASS:-}" ] && sudo_cmd="echo '$SUDO_PASS' | sudo -S"

tar -C "$root" -czf - compose.yaml .env host |
	ssh "${ssh_opts[@]}" "$host" "rm -rf /tmp/arr-deploy && mkdir -p /tmp/arr-deploy && tar -xzf - -C /tmp/arr-deploy &&
		$sudo_cmd sh -c 'mkdir -p $dest && cp -r /tmp/arr-deploy/. $dest/ &&
		cd $dest && { [ \"${1:-}\" != setup ] || sh host/setup.sh; } &&
		docker compose pull -q && docker compose up -d --remove-orphans'"
