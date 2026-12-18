#!/usr/bin/env bash
# Install the Python controller and a systemd *user* service; never runs as root.
set -euo pipefail

repo_root="$(cd -- "$(dirname -- "\${BASH_SOURCE[0]}")/.." && pwd)"
architecture="$(uname -m)"
if [[ "$architecture" != "aarch64" && "$architecture" != "arm64" ]]; then
  printf 'ERROR: expected an AArch64 host, found %s.\n' "$architecture" >&2
  exit 1
fi

if [[ "$(id -u)" == "0" ]]; then
  printf '%s\n' "ERROR: do not run this installer as root. It installs a per-user service." >&2
  exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
  printf '%s\n' "ERROR: python3 is required (Python 3.10 or newer)." >&2
  exit 1
fi

python_version="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' || {
  printf 'ERROR: Python 3.10+ required; found %s.\n' "$python_version" >&2
  exit 1
}

if ! python3 -c 'import ensurepip' >/dev/null 2>&1; then
  printf '%s\n' "ERROR: Python venv/ensurepip support is missing. Install the distro's python3-venv package, then retry." >&2
  exit 1
fi

if ! command -v systemctl >/dev/null 2>&1 || ! systemctl --user show-environment >/dev/null 2>&1; then
  printf '%s\n' "ERROR: systemd --user is unavailable. Log into a normal systemd user session and retry." >&2
  exit 1
fi

# These paths match the %h paths in the installed unit file.
data_home="$HOME/.local/share"
config_home="$HOME/.config"
install_dir="$data_home/scp3960"
config_dir="$config_home/scp3960"
unit_dir="$config_home/systemd/user"
venv="$install_dir/venv"
config_file="$config_dir/config.json"
unit_file="$unit_dir/scp3960.service"

mkdir -p "$install_dir" "$config_dir" "$unit_dir"
python3 -m venv "$venv"
"$venv/bin/python" -m pip install --disable-pip-version-check "$repo_root"

if [[ ! -e "$config_file" ]]; then
  install -m 0600 "$repo_root/config/vexrock.example.json" "$config_file"
else
  printf 'Preserving existing configuration: %s\n' "$config_file"
fi

"$venv/bin/scp3960" --config "$config_file" --dry-run
install -m 0644 "$repo_root/deploy/vexrock/scp3960.service" "$unit_file"
systemctl --user daemon-reload

printf '\nInstallation complete. The service has NOT been enabled or started.\n'
printf '1. Review/edit: %s\n' "$config_file"
printf '2. Dry run: %s --config %s --dry-run\n' "$venv/bin/scp3960" "$config_file"
printf '3. Start only after avatar OSC parameters and networking are configured:\n'
printf '   systemctl --user enable --now scp3960.service\n'
printf '4. Logs: journalctl --user -u scp3960.service -f\n'
