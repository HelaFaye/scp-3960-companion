"""python-osc adapters and an IP-allowlisted listener per VRChat client."""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from typing import Callable

from .config import BotConfig
from .controller import SCP3960Bot

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class RunningListener:
    server: object
    thread: threading.Thread
    _closed: bool = False
    _close_lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def close(self) -> None:
        """Stop the listener once and wait for its worker thread to exit."""
        with self._close_lock:
            if self._closed:
                return
            if self.thread.is_alive():
                self.server.shutdown()  # type: ignore[attr-defined]
            self.server.server_close()  # type: ignore[attr-defined]
            self.thread.join(timeout=2.0)
            self._closed = True
            if self.thread.is_alive():
                raise RuntimeError("OSC listener thread did not stop within two seconds")


def make_sender(config: BotConfig):
    try:
        from pythonosc.udp_client import SimpleUDPClient
    except ImportError as exc:  # pragma: no cover - runtime dependency is installed in CI
        raise RuntimeError("python-osc is required; install the project with pip install -e .") from exc
    return SimpleUDPClient(config.target_host, config.vrc_in_port)


def start_listener(config: BotConfig, bot: SCP3960Bot) -> RunningListener:
    try:
        from pythonosc.dispatcher import Dispatcher
        from pythonosc.osc_server import ThreadingOSCUDPServer
    except ImportError as exc:  # pragma: no cover - runtime dependency is installed in CI
        raise RuntimeError("python-osc is required; install the project with pip install -e .") from exc

    allowed_senders = frozenset(config.allowed_senders)
    dispatcher = Dispatcher(strict_timing=False)

    def authorized(handler: Callable[[object], None]):
        def on_message(client_address, address: str, *values: object) -> None:
            sender_ip = client_address[0]
            if sender_ip not in allowed_senders:
                logger.debug("Ignored OSC packet from non-allowlisted sender %s", sender_ip)
                return
            if len(values) != 1:
                logger.debug("Ignored malformed OSC packet for %s from %s", address, sender_ip)
                return
            try:
                handler(values[0])
            except (TypeError, ValueError):
                logger.debug("Ignored invalid OSC value for %s from %s", address, sender_ip)

        return on_message

    mappings: tuple[tuple[str, Callable[[object], None]], ...] = (
        ("/avatar/parameters/ControllerHeartbeat", bot.handle_heartbeat),
        ("/avatar/parameters/FollowFront", lambda value: bot.handle_proximity("front", value)),
        ("/avatar/parameters/FollowLeft", lambda value: bot.handle_proximity("left", value)),
        ("/avatar/parameters/FollowRight", lambda value: bot.handle_proximity("right", value)),
        ("/avatar/parameters/HeadPat", bot.handle_head_pat),
        ("/avatar/parameters/ChestHatchOpen", bot.handle_chest_hatch),
    )
    for address, handler in mappings:
        dispatcher.map(address, authorized(handler), needs_reply_address=True)

    server = ThreadingOSCUDPServer((config.listen_host, config.vrc_out_port), dispatcher)
    thread = threading.Thread(
        target=server.serve_forever,
        name=f"osc-listener-{config.unit_id}",
        daemon=True,
    )
    try:
        thread.start()
    except Exception:
        server.server_close()
        raise
    return RunningListener(server=server, thread=thread)
