#!/usr/bin/env bash
# Read-only preflight for the SCP-3960 controller on a VexRock/Armbian host.
set -u

printf '%s\n' "SCP-3960 VexRock host preflight"
printf '%s\n' "=============================="
printf 'Kernel: '; uname -sr 2>/dev/null || printf '%s\n' unknown
printf 'Architecture: '; uname -m 2>/dev/null || printf '%s\n' unknown
printf 'Python: '
if command -v python3 >/dev/null 2>&1; then
  python3 --version
else
  printf '%s\n' "not installed"
fi

arch="$(uname -m 2>/dev/null || true)"
if [[ "$arch" != "aarch64" && "$arch" != "arm64" ]]; then
  printf '%s\n' "WARNING: this is not an AArch64 host; the target deployment expects the Orange Pi 5 Plus."
fi

if command -v systemctl >/dev/null 2>&1 && systemctl --user show-environment >/dev/null 2>&1; then
  printf '%s\n' "systemd user manager: available"
else
  printf '%s\n' "WARNING: systemd user manager is not available in this shell/session."
fi

if [[ -d /dev/dri ]]; then
  printf '%s\n' "DRM nodes:"
  find /dev/dri -maxdepth 1 -type c -printf '  %f\n' 2>/dev/null | sort
else
  printf '%s\n' "DRM nodes: /dev/dri is absent (not required by the OSC controller)."
fi

if command -v waydroid >/dev/null 2>&1; then
  printf '%s\n' "Waydroid:"
  waydroid status 2>&1 || true
else
  printf '%s\n' "Waydroid: not installed (not required for desktop OSC control)."
fi

if command -v ip >/dev/null 2>&1; then
  printf '%s\n' "IPv4 interfaces (review addresses before sharing this output):"
  ip -brief -4 address show 2>/dev/null || true
fi

printf '\n%s\n' "This check made no system changes and did not test GPU, OSC, or VRChat operation."
