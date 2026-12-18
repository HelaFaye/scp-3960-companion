from __future__ import annotations

import socket
import time
import unittest

from pythonosc.osc_message_builder import OscMessageBuilder

from scp3960.config import BotConfig
from scp3960.controller import SCP3960Bot
from scp3960.osc_runtime import start_listener


def available_udp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def osc_packet(address: str, value: object) -> bytes:
    builder = OscMessageBuilder(address=address)
    builder.add_arg(value)
    return builder.build().dgram


def wait_for_mode(bot: SCP3960Bot, mode: str, timeout_s: float = 2.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if bot.decide(now=100.1).mode == mode:
            return True
        time.sleep(0.01)
    return bot.decide(now=100.1).mode == mode


class OscRuntimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.port = available_udp_port()
        self.config = BotConfig.from_mapping(
            {
                "unit_id": "SCP-3960-UDP-TEST",
                "vrc_out_port": self.port,
                "allowed_senders": ["127.0.0.1"],
            }
        )
        self.bot = SCP3960Bot(self.config, _NoopSender(), clock=lambda: 100.0)
        self.listener = start_listener(self.config, self.bot)

    def tearDown(self) -> None:
        self.listener.close()

    def test_allowlisted_local_sender_can_update_heartbeat_and_contact(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind(("127.0.0.1", 0))
            sock.sendto(
                osc_packet("/avatar/parameters/ControllerHeartbeat", True),
                ("127.0.0.1", self.port),
            )
            sock.sendto(
                osc_packet("/avatar/parameters/FollowFront", 0.1),
                ("127.0.0.1", self.port),
            )
        self.assertTrue(wait_for_mode(self.bot, "follow"))

    def test_non_allowlisted_loopback_sender_is_ignored(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind(("127.0.0.2", 0))
            sock.sendto(
                osc_packet("/avatar/parameters/ControllerHeartbeat", True),
                ("127.0.0.1", self.port),
            )
            sock.sendto(
                osc_packet("/avatar/parameters/FollowFront", 0.1),
                ("127.0.0.1", self.port),
            )
        time.sleep(0.1)
        self.assertEqual(self.bot.decide(now=100.1).mode, "stale")


class _NoopSender:
    def send_message(self, address: str, value: object) -> None:
        pass


if __name__ == "__main__":
    unittest.main()
