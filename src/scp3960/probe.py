"""Read-only OSC verifier for the SCP-3960 avatar/controller contract."""

from __future__ import annotations

import argparse
import ipaddress
import math
import sys
import threading
import time
from dataclasses import dataclass, field
from typing import Any

EXPECTED_PARAMETERS: dict[str, str] = {
    "FollowFront": "float",
    "FollowLeft": "float",
    "FollowRight": "float",
    "HeadPat": "bool",
    "ChestHatchOpen": "bool",
    "ControllerHeartbeat": "bool",
}


@dataclass(slots=True)
class OSCProbe:
    allowed_senders: frozenset[str]
    clock: Any = time.monotonic
    output: Any = print
    counts: dict[str, int] = field(default_factory=lambda: {name: 0 for name in EXPECTED_PARAMETERS})
    latest: dict[str, object] = field(default_factory=dict)
    invalid_count: int = 0
    ignored_count: int = 0
    heartbeat_transitions: int = 0
    last_heartbeat_at: float | None = None
    _last_heartbeat_value: bool | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def handle_packet(
        self,
        sender_ip: str,
        address: str,
        values: tuple[object, ...],
        *,
        now: float | None = None,
    ) -> None:
        prefix = "/avatar/parameters/"
        if not address.startswith(prefix):
            return
        name = address[len(prefix):]
        expected_type = EXPECTED_PARAMETERS.get(name)
        if expected_type is None:
            return

        if sender_ip not in self.allowed_senders:
            with self._lock:
                self.ignored_count += 1
            return

        if len(values) != 1:
            with self._lock:
                self.invalid_count += 1
            return

        value = values[0]
        if expected_type == "bool":
            valid = isinstance(value, bool)
        else:
            # Contact Proximity is an OSC Float; reject Int and Bool payloads.
            valid = isinstance(value, float) and math.isfinite(value) and 0.0 <= value <= 1.0

        if not valid:
            with self._lock:
                self.invalid_count += 1
            return

        timestamp = float(self.clock() if now is None else now)
        if not math.isfinite(timestamp):
            with self._lock:
                self.invalid_count += 1
            return

        with self._lock:
            self.counts[name] += 1
            self.latest[name] = value
            if name == "ControllerHeartbeat":
                heartbeat = bool(value)
                if (
                    self._last_heartbeat_value is not None
                    and heartbeat != self._last_heartbeat_value
                ):
                    self.heartbeat_transitions += 1
                self._last_heartbeat_value = heartbeat
                self.last_heartbeat_at = timestamp

        self.output(f"{name}={value!r} source={sender_ip}")

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            return {
                "counts": dict(self.counts),
                "latest": dict(self.latest),
                "invalid_count": self.invalid_count,
                "ignored_count": self.ignored_count,
                "heartbeat_transitions": self.heartbeat_transitions,
                "last_heartbeat_at": self.last_heartbeat_at,
            }


def make_dispatcher(probe: OSCProbe):
    """Build a python-osc dispatcher that records only the configured avatar parameters."""
    try:
        from pythonosc.dispatcher import Dispatcher
    except ImportError as exc:  # pragma: no cover - runtime dependency is installed in CI
        raise RuntimeError("python-osc is required; install the project with pip install -e .") from exc

    dispatcher = Dispatcher(strict_timing=False)

    for parameter_name in EXPECTED_PARAMETERS:
        def on_message(client_address, address: str, *values: object) -> None:
            probe.handle_packet(client_address[0], address, values)

        dispatcher.map(
            "/avatar/parameters/" + parameter_name,
            on_message,
            needs_reply_address=True,
        )
    return dispatcher


def create_server(probe: OSCProbe, host: str, port: int):
    """Create, but do not start, a listen-only OSC UDP server."""
    try:
        from pythonosc.osc_server import ThreadingOSCUDPServer
    except ImportError as exc:  # pragma: no cover - runtime dependency is installed in CI
        raise RuntimeError("python-osc is required; install the project with pip install -e .") from exc

    return ThreadingOSCUDPServer((host, port), make_dispatcher(probe))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Listen-only verification of SCP-3960 avatar OSC output."
    )
    parser.add_argument("--listen-host", default="127.0.0.1",
                        help="Specific IPv4 address to bind (default: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=9001,
                        help="VRChat OSC output port (default: 9001).")
    parser.add_argument("--allowed-sender", action="append", default=None,
                        help="Exact permitted sender IPv4 address; may be repeated.")
    parser.add_argument("--duration", type=float, default=10.0,
                        help="Listen duration in seconds (default: 10).")
    parser.add_argument("--heartbeat-timeout", type=float, default=2.0,
                        help="Maximum time between heartbeat packets (default: 2).")
    parser.add_argument("--quiet", action="store_true",
                        help="Print only the final verification summary.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        bind_ip = ipaddress.ip_address(args.listen_host)
        senders = args.allowed_sender or ["127.0.0.1"]
        parsed_senders = [ipaddress.ip_address(value) for value in senders]
    except ValueError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return 2

    if bind_ip.version != 4 or bind_ip.is_unspecified or bind_ip.is_multicast:
        print("configuration error: listen-host must be a specific unicast IPv4 address",
              file=sys.stderr)
        return 2
    if any(value.version != 4 or value.is_unspecified or value.is_multicast
           for value in parsed_senders):
        print("configuration error: allowed senders must be unicast IPv4 addresses",
              file=sys.stderr)
        return 2
    if not 1 <= args.port <= 65535:
        print("configuration error: port must be in the range 1–65535", file=sys.stderr)
        return 2
    if not math.isfinite(args.duration) or not 1.0 <= args.duration <= 300.0:
        print("configuration error: duration must be between 1 and 300 seconds",
              file=sys.stderr)
        return 2
    if not math.isfinite(args.heartbeat_timeout) or not 0.5 <= args.heartbeat_timeout <= 15.0:
        print("configuration error: heartbeat-timeout must be between 0.5 and 15 seconds",
              file=sys.stderr)
        return 2

    allowed_senders = frozenset(str(value) for value in parsed_senders)
    output = (lambda message: None) if args.quiet else print
    probe = OSCProbe(allowed_senders=allowed_senders, output=output)

    try:
        server = create_server(probe, str(bind_ip), args.port)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"could not bind OSC listener: {exc}", file=sys.stderr)
        return 2

    thread = threading.Thread(
        target=server.serve_forever,
        name="scp3960-osc-probe",
        daemon=True,
    )
    thread.start()
    print(
        f"Listening on {bind_ip}:{args.port}; allowed sender(s): "
        f"{', '.join(sorted(allowed_senders))}; duration={args.duration:.1f}s"
    )

    try:
        deadline = time.monotonic() + args.duration
        while time.monotonic() < deadline:
            time.sleep(min(0.1, max(0.0, deadline - time.monotonic())))
    except KeyboardInterrupt:
        print("Interrupted; summarizing received OSC parameters.")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2.0)

    snapshot = probe.snapshot()
    print("\nSCP-3960 OSC output verification")
    print("================================")
    for name in EXPECTED_PARAMETERS:
        count = snapshot["counts"][name]
        latest = snapshot["latest"].get(name, "<not seen>")
        print(f"{name:22} count={count:<5} last={latest}")
    print(f"Heartbeat transitions: {snapshot['heartbeat_transitions']}")
    print(f"Invalid packets:       {snapshot['invalid_count']}")
    print(f"Ignored senders:       {snapshot['ignored_count']}")

    missing = [
        name for name, count in snapshot["counts"].items()
        if count == 0
    ]
    last_heartbeat = snapshot["last_heartbeat_at"]
    heartbeat_fresh = (
        last_heartbeat is not None
        and time.monotonic() - float(last_heartbeat) <= args.heartbeat_timeout
    )
    healthy = (
        not missing
        and snapshot["heartbeat_transitions"] >= 1
        and heartbeat_fresh
        and snapshot["invalid_count"] == 0
    )

    if missing:
        print("Missing parameters: " + ", ".join(missing))
    if snapshot["heartbeat_transitions"] < 1:
        print("Heartbeat did not alternate; inspect the avatar FX Animator.")
    if not heartbeat_fresh:
        print("Heartbeat is absent or stale at the end of the probe.")
    if snapshot["invalid_count"]:
        print("One or more OSC packets had incorrect types, arity, or values.")

    print("RESULT: " + ("PASS" if healthy else "INCOMPLETE / FAIL"))
    return 0 if healthy else 1


if __name__ == "__main__":
    raise SystemExit(main())
