from __future__ import annotations

import socket
import threading
import time
import unittest

from pythonosc.osc_message_builder import OscMessageBuilder

from scp3960.probe import OSCProbe, create_server


def available_udp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def osc_packet(address: str, value: object) -> bytes:
    builder = OscMessageBuilder(address=address)
    builder.add_arg(value)
    return builder.build().dgram


def wait_until(predicate, timeout_s: float = 2.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return bool(predicate())


class OSCProbeRuntimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.port = available_udp_port()
        self.probe = OSCProbe(
            allowed_senders=frozenset({"127.0.0.1"}),
            output=lambda _message: None,
        )
        self.server = create_server(self.probe, "127.0.0.1", self.port)
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            name="osc-probe-test",
            daemon=True,
        )
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2.0)

    def test_localhost_osc_packets_are_parsed_and_counted(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind(("127.0.0.1", 0))
            sock.sendto(
                osc_packet("/avatar/parameters/ControllerHeartbeat", False),
                ("127.0.0.1", self.port),
            )
            sock.sendto(
                osc_packet("/avatar/parameters/ControllerHeartbeat", True),
                ("127.0.0.1", self.port),
            )
            sock.sendto(
                osc_packet("/avatar/parameters/FollowFront", 0.25),
                ("127.0.0.1", self.port),
            )

        self.assertTrue(
            wait_until(
                lambda: (
                    self.probe.snapshot()["counts"]["ControllerHeartbeat"] == 2
                    and self.probe.snapshot()["counts"]["FollowFront"] == 1
                )
            )
        )
        snapshot = self.probe.snapshot()
        self.assertEqual(snapshot["heartbeat_transitions"], 1)
        self.assertEqual(snapshot["latest"]["FollowFront"], 0.25)
        self.assertEqual(snapshot["invalid_count"], 0)

    def test_non_allowlisted_loopback_source_is_ignored(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind(("127.0.0.2", 0))
            sock.sendto(
                osc_packet("/avatar/parameters/ControllerHeartbeat", True),
                ("127.0.0.1", self.port),
            )

        self.assertTrue(wait_until(lambda: self.probe.snapshot()["ignored_count"] == 1))
        snapshot = self.probe.snapshot()
        self.assertEqual(snapshot["counts"]["ControllerHeartbeat"], 0)

    def test_integer_payload_is_rejected_for_float_proximity_parameter(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind(("127.0.0.1", 0))
            sock.sendto(
                osc_packet("/avatar/parameters/FollowFront", 1),
                ("127.0.0.1", self.port),
            )

        self.assertTrue(wait_until(lambda: self.probe.snapshot()["invalid_count"] == 1))
        self.assertEqual(self.probe.snapshot()["counts"]["FollowFront"], 0)


if __name__ == "__main__":
    unittest.main()
