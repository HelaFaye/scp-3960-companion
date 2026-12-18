"""python-osc adapters and one isolated listener per VRChat client."""

from __future__ import annotations

import threading
from dataclasses import dataclass

from .config import BotConfig
from .controller import SCP3960Bot


@dataclass(slots=True)
class RunningListener:
    server: object
    thread: threading.Thread

    def close(self) -> None:
        self.server.shutdown()  # type: ignore[attr-defined]
        self.server.server_close()  # type: ignore[attr-defined]
        self.thread.join(timeout=2.0)


def make_sender(config: BotConfig):
    try:
        from pythonosc.udp_client import SimpleUDPClient
    except ImportError as exc:  # pragma: no cover - exercised only without the runtime extra
        raise RuntimeError("python-osc is required; install the project with pip install -e .") from exc
    return SimpleUDPClient(config.target_host, config.vrc_in_port)


def start_listener(config: BotConfig, bot: SCP3960Bot) -> RunningListener:
    try:
        from pythonosc.dispatcher import Dispatcher
        from pythonosc.osc_server import ThreadingOSCUDPServer
    except ImportError as exc:  # pragma: no cover - exercised only without the runtime extra
        raise RuntimeError("python-osc is required; install the project with pip install -e .") from exc

    dispatcher = Dispatcher()
    dispatcher.map(
        "/avatar/parameters/FollowFront",
        lambda _address, value: bot.handle_proximity("front", value),
    )
    dispatcher.map(
        "/avatar/parameters/FollowLeft",
        lambda _address, value: bot.handle_proximity("left", value),
    )
    dispatcher.map(
        "/avatar/parameters/FollowRight",
        lambda _address, value: bot.handle_proximity("right", value),
    )
    dispatcher.map("/avatar/parameters/HeadPat", lambda _address, value: bot.handle_head_pat(value))
    dispatcher.map(
        "/avatar/parameters/ChestHatchOpen",
        lambda _address, value: bot.handle_chest_hatch(value),
    )

    server = ThreadingOSCUDPServer((config.listen_host, config.vrc_out_port), dispatcher)
    thread = threading.Thread(
        target=server.serve_forever,
        name=f"osc-listener-{config.unit_id}",
        daemon=True,
    )
    thread.start()
    return RunningListener(server=server, thread=thread)
