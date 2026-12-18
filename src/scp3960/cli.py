"""Command-line entry point for the SCP-3960 OSC companion controller."""

from __future__ import annotations

import argparse
import json
import signal
import sys
import threading
import time

from .config import load_config
from .controller import SCP3960Bot
from .osc_runtime import make_sender, start_listener


class _PrintSender:
    def send_message(self, address: str, value: object) -> None:
        print(json.dumps({"address": address, "value": value}, ensure_ascii=False))


def _dry_run(configs) -> int:
    print(f"[SCP-3960] Dry run: {len(configs)} bot configuration(s); no UDP traffic will be sent.")
    for config in configs:
        bot = SCP3960Bot(config, _PrintSender())
        bot.handle_heartbeat(True, now=100.0)
        bot.handle_proximity("front", 0.20, now=100.0)
        bot.handle_proximity("left", 0.10, now=100.0)
        bot.handle_proximity("right", 0.35, now=100.0)
        decision = bot.tick(now=100.1)
        print(
            f"[{config.unit_id}] decision={decision.mode} "
            f"speed={decision.vertical:.3f} turn={decision.look_horizontal:.3f}"
        )
        bot.stop()
    return 0


def run_live(configs) -> int:
    bots: list[SCP3960Bot] = []
    listeners = []
    stop_event = threading.Event()
    previous_handlers = {}
    exit_code = 0

    def request_stop(_signum=None, _frame=None) -> None:
        stop_event.set()

    try:
        for signum in (signal.SIGINT, signal.SIGTERM):
            previous_handlers[signum] = signal.signal(signum, request_stop)

        for config in configs:
            bot = SCP3960Bot(config, make_sender(config))
            bots.append(bot)
            listener = start_listener(config, bot)
            listeners.append(listener)
            bot.say("INITIALIZED. AWAITING AVATAR HEARTBEAT.", play_sound=True)
            print(
                f"[{config.unit_id}] sending to {config.target_host}:{config.vrc_in_port}; "
                f"listening on {config.listen_host}:{config.vrc_out_port}; "
                f"allowed senders={','.join(config.allowed_senders)}"
            )

        print(f"[SCP-3960] Controlling {len(bots)} bot(s). Ctrl+C to exit.")
        while not stop_event.is_set():
            now = time.monotonic()
            for bot in bots:
                try:
                    decision = bot.tick(now=now)
                except Exception as exc:
                    print(f"[{bot.unit_id}] controller send failed; stopping: {exc}", file=sys.stderr)
                    exit_code = 1
                    request_stop()
                    break
                if decision.mode == "stale":
                    # The controller emits neutral axes until the avatar heartbeat returns.
                    continue
            stop_event.wait(0.05)
    except KeyboardInterrupt:
        request_stop()
    except Exception as exc:
        print(f"[SCP-3960] startup/runtime failure: {exc}", file=sys.stderr)
        exit_code = 1
    finally:
        for bot in reversed(bots):
            try:
                bot.stop()
            except Exception as exc:
                print(f"[{bot.unit_id}] failed to send shutdown neutral values: {exc}", file=sys.stderr)
                exit_code = 1
            try:
                bot.say("ENTERING SLEEP MODE.")
            except Exception as exc:
                print(f"[{bot.unit_id}] failed to send shutdown chatbox message: {exc}", file=sys.stderr)
        for listener in reversed(listeners):
            try:
                listener.close()
            except Exception as exc:
                print(f"[SCP-3960] failed to close OSC listener: {exc}", file=sys.stderr)
                exit_code = 1
        for signum, handler in previous_handlers.items():
            signal.signal(signum, handler)
    return exit_code


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="SCP-3960 VRChat OSC companion controller")
    parser.add_argument(
        "--config",
        default="config/example.json",
        help="JSON config path (default: config/example.json)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="exercise a synthetic follow decision without opening UDP sockets",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        configs = load_config(args.config)
    except ValueError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return 2
    return _dry_run(configs) if args.dry_run else run_live(configs)
