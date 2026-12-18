"""Strict configuration loading for isolated VRChat OSC clients."""

from __future__ import annotations

import ipaddress
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_TRAITS = ("Loyal", "Curious", "Focused", "Tenacious", "Calm")
DEFAULT_ALLOWED_SENDERS = ("127.0.0.1",)


@dataclass(frozen=True, slots=True)
class BotConfig:
    unit_id: str
    target_host: str = "127.0.0.1"
    vrc_in_port: int = 9000
    vrc_out_port: int = 9001
    listen_host: str = "127.0.0.1"
    allowed_senders: tuple[str, ...] = DEFAULT_ALLOWED_SENDERS
    stop_threshold: float = 0.72
    heartbeat_timeout_s: float = 2.0
    chat_cooldown_s: float = 4.5
    idle_scan_look: float = 0.18
    max_forward: float = 0.85
    traits: tuple[str, ...] = DEFAULT_TRAITS

    @classmethod
    def from_mapping(cls, item: dict[str, Any]) -> "BotConfig":
        allowed = {
            "unit_id",
            "target_host",
            "vrc_in_port",
            "vrc_out_port",
            "listen_host",
            "allowed_senders",
            "stop_threshold",
            "heartbeat_timeout_s",
            "chat_cooldown_s",
            "idle_scan_look",
            "max_forward",
            "traits",
        }
        unknown = set(item) - allowed
        if unknown:
            raise ValueError(f"unknown bot config keys: {', '.join(sorted(unknown))}")

        unit_id = item.get("unit_id")
        if not isinstance(unit_id, str) or not unit_id.strip():
            raise ValueError("unit_id must be a non-empty string")

        target_host = item.get("target_host", "127.0.0.1")
        if not isinstance(target_host, str) or not target_host.strip():
            raise ValueError("target_host must be a non-empty host or IP string")

        listen_host = item.get("listen_host", "127.0.0.1")
        if not isinstance(listen_host, str) or not listen_host.strip():
            raise ValueError("listen_host must be a non-empty IPv4 address")
        try:
            listen_address = ipaddress.ip_address(listen_host.strip())
        except ValueError as exc:
            raise ValueError("listen_host must be an IPv4 address literal") from exc
        if listen_address.version != 4 or listen_address.is_unspecified or listen_address.is_multicast:
            raise ValueError("listen_host must be a specific, unicast IPv4 interface address")

        raw_senders = item.get("allowed_senders", list(DEFAULT_ALLOWED_SENDERS))
        if not isinstance(raw_senders, (list, tuple)) or not raw_senders:
            raise ValueError("allowed_senders must be a non-empty array of exact IPv4 addresses")

        allowed_senders: list[str] = []
        sender_addresses: list[ipaddress.IPv4Address] = []
        for sender in raw_senders:
            if not isinstance(sender, str) or not sender.strip():
                raise ValueError("allowed_senders entries must be non-empty IPv4 address strings")
            try:
                address = ipaddress.ip_address(sender.strip())
            except ValueError as exc:
                raise ValueError(f"invalid allowed_senders address: {sender!r}") from exc
            if address.version != 4 or address.is_unspecified or address.is_multicast:
                raise ValueError(f"allowed_senders entry must be a unicast IPv4 address: {sender!r}")
            sender_addresses.append(address)
            allowed_senders.append(str(address))

        if len(set(allowed_senders)) != len(allowed_senders):
            raise ValueError("allowed_senders entries must be unique")
        if listen_address.is_loopback and any(not address.is_loopback for address in sender_addresses):
            raise ValueError("a loopback listener may only allow loopback sender addresses")
        if not listen_address.is_loopback and any(address.is_loopback for address in sender_addresses):
            raise ValueError("a non-loopback listener may not allow loopback sender addresses")

        port_defaults = {"vrc_in_port": 9000, "vrc_out_port": 9001}
        ports: dict[str, int] = {}
        for key, default in port_defaults.items():
            port = item.get(key, default)
            if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
                raise ValueError(f"{key} must be an integer in the range 1–65535")
            ports[key] = port

        numeric_ranges = {
            "stop_threshold": (0.0, 1.0),
            "heartbeat_timeout_s": (0.5, 15.0),
            "chat_cooldown_s": (0.0, 120.0),
            "idle_scan_look": (-1.0, 1.0),
            "max_forward": (0.0, 1.0),
        }
        numeric_defaults = {
            "stop_threshold": 0.72,
            "heartbeat_timeout_s": 2.0,
            "chat_cooldown_s": 4.5,
            "idle_scan_look": 0.18,
            "max_forward": 0.85,
        }
        numeric: dict[str, float] = {}
        for key, (lower, upper) in numeric_ranges.items():
            value = item.get(key, numeric_defaults[key])
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{key} must be numeric")
            value = float(value)
            if not math.isfinite(value) or not lower <= value <= upper:
                raise ValueError(f"{key} must be finite and in the range {lower}–{upper}")
            numeric[key] = value

        traits_value = item.get("traits", DEFAULT_TRAITS)
        if not isinstance(traits_value, (list, tuple)) or len(traits_value) != 5:
            raise ValueError("traits must contain exactly five strings")
        if any(not isinstance(trait, str) for trait in traits_value):
            raise ValueError("traits must contain exactly five non-empty strings")
        traits = tuple(trait.strip() for trait in traits_value)
        if any(not trait for trait in traits):
            raise ValueError("traits must contain exactly five non-empty strings")
        if len({trait.casefold() for trait in traits}) != 5:
            raise ValueError("traits must be unique")

        return cls(
            unit_id=unit_id.strip(),
            target_host=target_host.strip(),
            listen_host=str(listen_address),
            allowed_senders=tuple(allowed_senders),
            traits=traits,
            **ports,
            **numeric,
        )


def load_config(path: str | Path) -> list[BotConfig]:
    """Load and validate JSON config, including unique IDs and UDP socket assignments."""
    config_path = Path(path)
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"cannot read config {config_path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON in {config_path}: {exc}") from exc

    if not isinstance(raw, dict) or set(raw) != {"bots"}:
        raise ValueError('config root must be an object containing only the "bots" key')
    entries = raw["bots"]
    if not isinstance(entries, list) or not entries:
        raise ValueError('"bots" must be a non-empty array')

    bots: list[BotConfig] = []
    for index, item in enumerate(entries):
        if not isinstance(item, dict):
            raise ValueError(f"bots[{index}] must be an object")
        try:
            bots.append(BotConfig.from_mapping(item))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"invalid bots[{index}]: {exc}") from exc

    unit_ids = [bot.unit_id.casefold() for bot in bots]
    if len(set(unit_ids)) != len(unit_ids):
        raise ValueError("unit_id values must be unique")

    listener_sockets = [(bot.listen_host, bot.vrc_out_port) for bot in bots]
    if len(set(listener_sockets)) != len(listener_sockets):
        raise ValueError("each bot must use a unique (listen_host, vrc_out_port) listener")

    target_sockets = [(bot.target_host, bot.vrc_in_port) for bot in bots]
    if len(set(target_sockets)) != len(target_sockets):
        raise ValueError("each bot must use a unique (target_host, vrc_in_port) target")

    return bots
