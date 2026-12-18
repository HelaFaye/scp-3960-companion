from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scp3960.config import BotConfig, load_config


class BotConfigTests(unittest.TestCase):
    def test_defaults_match_five_trait_profile(self) -> None:
        config = BotConfig.from_mapping({"unit_id": "SCP-3960-01"})
        self.assertEqual(config.traits, ("Loyal", "Curious", "Focused", "Tenacious", "Calm"))
        self.assertEqual(config.listen_host, "127.0.0.1")
        self.assertEqual(config.sensor_timeout_s, 1.0)

    def test_rejects_invalid_port(self) -> None:
        with self.assertRaisesRegex(ValueError, "vrc_in_port"):
            BotConfig.from_mapping({"unit_id": "test", "vrc_in_port": 70000})

    def test_rejects_duplicate_or_missing_traits(self) -> None:
        with self.assertRaisesRegex(ValueError, "exactly five"):
            BotConfig.from_mapping({"unit_id": "test", "traits": ["Loyal"]})
        with self.assertRaisesRegex(ValueError, "unique"):
            BotConfig.from_mapping(
                {"unit_id": "test", "traits": ["Loyal", "loyal", "Focused", "Tenacious", "Calm"]}
            )

    def test_rejects_unknown_config_keys(self) -> None:
        with self.assertRaisesRegex(ValueError, "unknown bot config keys"):
            BotConfig.from_mapping({"unit_id": "test", "unsafe_option": True})

    def test_loader_rejects_duplicate_listener_sockets(self) -> None:
        data = {
            "bots": [
                {"unit_id": "one", "vrc_out_port": 9101},
                {"unit_id": "two", "vrc_out_port": 9101},
            ]
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "config.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unique"):
                load_config(path)


if __name__ == "__main__":
    unittest.main()
