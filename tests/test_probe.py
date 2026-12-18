from __future__ import annotations

import unittest

from scp3960.probe import EXPECTED_PARAMETERS, OSCProbe


class OSCProbeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.output: list[str] = []
        self.probe = OSCProbe(
            allowed_senders=frozenset({"127.0.0.1"}),
            clock=lambda: 10.0,
            output=self.output.append,
        )

    def test_accepts_all_expected_parameter_types(self) -> None:
        values = {
            "FollowFront": 0.1,
            "FollowLeft": 0.2,
            "FollowRight": 0.3,
            "HeadPat": False,
            "ChestHatchOpen": True,
            "ControllerHeartbeat": True,
        }
        for name, value in values.items():
            self.probe.handle_packet(
                "127.0.0.1",
                "/avatar/parameters/" + name,
                (value,),
            )

        snapshot = self.probe.snapshot()
        self.assertEqual(set(snapshot["latest"]), set(EXPECTED_PARAMETERS))
        self.assertEqual(sum(snapshot["counts"].values()), len(EXPECTED_PARAMETERS))
        self.assertEqual(snapshot["invalid_count"], 0)

    def test_detects_alternating_heartbeat(self) -> None:
        address = "/avatar/parameters/ControllerHeartbeat"
        self.probe.handle_packet("127.0.0.1", address, (False,), now=10.0)
        self.probe.handle_packet("127.0.0.1", address, (True,), now=10.5)
        self.probe.handle_packet("127.0.0.1", address, (False,), now=11.0)
        self.assertEqual(self.probe.snapshot()["heartbeat_transitions"], 2)

    def test_rejects_non_allowlisted_sender(self) -> None:
        self.probe.handle_packet(
            "127.0.0.2",
            "/avatar/parameters/ControllerHeartbeat",
            (True,),
            now=10.0,
        )
        snapshot = self.probe.snapshot()
        self.assertEqual(snapshot["ignored_count"], 1)
        self.assertEqual(snapshot["counts"]["ControllerHeartbeat"], 0)

    def test_rejects_wrong_types_and_non_finite_values(self) -> None:
        self.probe.handle_packet(
            "127.0.0.1", "/avatar/parameters/HeadPat", (1,), now=10.0
        )
        self.probe.handle_packet(
            "127.0.0.1", "/avatar/parameters/FollowFront", (float("nan"),), now=10.0
        )
        self.probe.handle_packet(
            "127.0.0.1", "/avatar/parameters/FollowLeft", (2.0,), now=10.0
        )
        self.probe.handle_packet(
            "127.0.0.1", "/avatar/parameters/FollowRight", (0.2, 0.3), now=10.0
        )
        self.probe.handle_packet(
            "127.0.0.1", "/avatar/parameters/FollowRight", (1,), now=10.0
        )
        self.assertEqual(self.probe.snapshot()["invalid_count"], 5)

    def test_ignores_unrelated_osc_addresses(self) -> None:
        self.probe.handle_packet("127.0.0.1", "/avatar/change", ("avatar-id",))
        self.assertEqual(sum(self.probe.snapshot()["counts"].values()), 0)


if __name__ == "__main__":
    unittest.main()
