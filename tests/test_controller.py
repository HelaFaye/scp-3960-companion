from __future__ import annotations

import unittest

from scp3960.config import BotConfig
from scp3960.controller import SCP3960Bot


class FakeSender:
    def __init__(self) -> None:
        self.messages: list[tuple[str, object]] = []

    def send_message(self, address: str, value: object) -> None:
        self.messages.append((address, value))


class ControllerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.clock_value = 100.0
        self.sender = FakeSender()
        self.config = BotConfig.from_mapping({"unit_id": "SCP-3960-01", "chat_cooldown_s": 0.0})
        self.bot = SCP3960Bot(self.config, self.sender, clock=lambda: self.clock_value, chooser=lambda items: items[0])

    def test_missing_or_stale_sensor_data_stops_every_axis(self) -> None:
        decision = self.bot.tick(now=100.0)
        self.assertEqual(decision.mode, "stale")
        self.assertEqual(
            self.sender.messages[-3:],
            [
                ("/input/Vertical", 0.0),
                ("/input/Horizontal", 0.0),
                ("/input/LookHorizontal", 0.0),
            ],
        )
        self.bot.handle_proximity("front", 0.1, now=100.0)
        self.bot.tick(now=102.0)
        self.assertEqual(self.sender.messages[-3:], [
            ("/input/Vertical", 0.0),
            ("/input/Horizontal", 0.0),
            ("/input/LookHorizontal", 0.0),
        ])

    def test_follow_speed_and_steering_are_bounded(self) -> None:
        self.bot.handle_proximity("front", 0.1, now=100.0)
        self.bot.handle_proximity("left", 0.0, now=100.0)
        self.bot.handle_proximity("right", 1.0, now=100.0)
        decision = self.bot.tick(now=100.1)
        self.assertEqual(decision.mode, "follow")
        self.assertEqual(decision.vertical, self.config.max_forward)
        self.assertEqual(decision.horizontal, 0.0)
        self.assertEqual(decision.look_horizontal, 1.0)

    def test_close_companion_causes_hold(self) -> None:
        self.bot.handle_proximity("front", 0.9, now=100.0)
        self.bot.handle_proximity("left", 0.4, now=100.0)
        self.bot.handle_proximity("right", 0.4, now=100.0)
        decision = self.bot.tick(now=100.1)
        self.assertEqual(decision.mode, "hold")
        self.assertEqual(decision.vertical, 0.0)
        self.assertEqual(decision.look_horizontal, 0.0)

    def test_idle_state_does_not_translate(self) -> None:
        self.bot.handle_proximity("front", 0.0, now=100.0)
        self.bot.handle_proximity("left", 0.0, now=100.0)
        self.bot.handle_proximity("right", 0.0, now=100.0)
        decision = self.bot.tick(now=100.1)
        self.assertEqual(decision.mode, "idle")
        self.assertEqual(decision.vertical, 0.0)
        self.assertEqual(decision.look_horizontal, self.config.idle_scan_look)

    def test_disabling_following_stops_axes(self) -> None:
        self.bot.set_following(False)
        decision = self.bot.tick(now=100.1)
        self.assertEqual(decision.mode, "disabled")
        self.assertEqual(self.sender.messages[-3:], [
            ("/input/Vertical", 0.0),
            ("/input/Horizontal", 0.0),
            ("/input/LookHorizontal", 0.0),
        ])

    def test_head_pat_is_edge_triggered_and_released(self) -> None:
        self.bot.handle_head_pat(True)
        self.bot.handle_head_pat(True)
        self.bot.handle_head_pat(False)
        hood_values = [value for address, value in self.sender.messages if address == "/avatar/parameters/HoodWiggle"]
        self.assertEqual(hood_values, [True, False])

    def test_chatbox_messages_are_prefixed_and_capped(self) -> None:
        self.assertTrue(self.bot.say("A" * 200))
        address, payload = self.sender.messages[-1]
        self.assertEqual(address, "/chatbox/input")
        self.assertEqual(len(payload[0]), 144)
        self.assertEqual(payload[1:], [True, False])

    def test_non_finite_sensor_value_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "finite"):
            self.bot.handle_proximity("front", float("nan"), now=100.0)


if __name__ == "__main__":
    unittest.main()
