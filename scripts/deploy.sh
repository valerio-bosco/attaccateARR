#!/usr/bin/env bash
# Copia il progetto sull'host e avvia la suite.
# Uso: scripts/deploy.sh [setup|provision]
#   setup     = prepara anche utente, cartelle e firewall
#   provision = dopo l'avvio collega i servizi tra loro (scripts/provision.py)
# Variabili: ARR_HOST (default easy@easy-server), ARR_SSH_OPTS, SUDO_PASS (se sudo chiede la password)
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
host="${ARR_HOST:-easy@easy-server}"
dest="/opt/attaccateARR"
ssh_opts=(${ARR_SSH_OPTS:-})

[ -f "$root/.env" ] || { echo "manca .env: copia .env.example e adattalo"; exit 1; }
[ -f "$root/secrets.env" ] || { echo "manca secrets.env (ADMIN_USER, ADMIN_PASSWORD)"; exit 1; }

sudo_cmd='sudo'
[ -n "${SUDO_PASS:-}" ] && sudo_cmd="echo '$SUDO_PASS' | sudo -S"

tar -C "$root" -czf - compose.yaml .env secrets.env host scripts samba homepage |
	ssh "${ssh_opts[@]}" "$host" "rm -rf /tmp/arr-deploy && mkdir -p /tmp/arr-deploy && tar -xzf - -C /tmp/arr-deploy &&
		$sudo_cmd sh -c 'mkdir -p $dest && cp -r /tmp/arr-deploy/. $dest/ &&
		chmod 600 $dest/secrets.env && cd $dest && { [ \"${1:-}\" != setup ] || sh host/setup.sh; } &&
		docker compose pull -q && docker compose up -d --remove-orphans &&
		{ [ \"${1:-}\" != provision ] || python3 scripts/provision.py; }' && rm -rf /tmp/arr-deploy"
