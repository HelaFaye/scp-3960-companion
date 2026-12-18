#!/usr/bin/env bash
set -euo pipefail

root="$(cd -- "$(dirname -- "\${BASH_SOURCE[0]}")/.." && pwd)"
bash -n "$root/scripts/check-vexrock-platform.sh"
bash -n "$root/scripts/install-vexrock-user-service.sh"
log_path="\${TMPDIR:-/tmp}/scp3960-platform-check.$$.log"
trap 'rm -f -- "$log_path"' EXIT
bash "$root/scripts/check-vexrock-platform.sh" >"$log_path"

unit="$root/deploy/vexrock/scp3960.service"
installer="$root/scripts/install-vexrock-user-service.sh"
grep -q '^ExecStart=%h/\.local/share/scp3960/venv/bin/scp3960' "$unit"
grep -q '^NoNewPrivileges=yes$' "$unit"
grep -q '^ProtectSystem=strict$' "$unit"
grep -q '^ProtectHome=read-only$' "$unit"
grep -q '^RestrictAddressFamilies=AF_INET AF_UNIX$' "$unit"
grep -q 'allowed_senders' "$root/config/vexrock.example.json"
grep -q 'systemctl --user daemon-reload' "$installer"
grep -q 'service has NOT been enabled or started' "$installer"
! grep -Eq '^[[:space:]]*systemctl --user (enable|start|restart)' "$installer"
! grep -Eq '^[[:space:]]*sudo[[:space:]]' "$installer"

printf '%s\n' "PASS: VexRock read-only preflight and per-user deployment fixture checks."
